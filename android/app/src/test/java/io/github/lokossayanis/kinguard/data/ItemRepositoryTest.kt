package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.capture.MonitoredApp
import io.github.lokossayanis.kinguard.capture.NOW
import io.github.lokossayanis.kinguard.capture.captured
import io.github.lokossayanis.kinguard.data.ItemRepository.FlushOutcome
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.queue.ItemStatus
import io.github.lokossayanis.kinguard.data.settings.TrustedPerson
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ItemRepositoryTest {
    private val server = MockWebServer()
    private val dao = FakeItemDao()
    private val session = FakeSession()
    private val settings = FakeSettings()
    private var ids = 0
    private lateinit var repo: ItemRepository

    @Before fun setUp() {
        server.start()
        val api = ApiClient(baseUrl = { server.url("/").toString() })
        repo = ItemRepository(dao, api, session, settings, clock = { NOW }, newId = { "id-${++ids}" })
    }

    @After fun tearDown() = server.close()

    private fun ok() = MockResponse.Builder().code(202).body("""{"item_id":"srv-$ids"}""").build()
    private fun status(code: Int, body: String = "") = MockResponse.Builder().code(code).body(body).build()

    @Test fun `the same message is queued only once`() = runTest {
        val m = captured("Bonjour", MonitoredApp.WHATSAPP)
        assertTrue(repo.enqueue(m))
        assertFalse(repo.enqueue(m.copy()))
        assertEquals(1, dao.rows.value.size)
        assertEquals(NOW, settings.value.lastCapturedAt)
    }

    @Test fun `flush sends in order, with token and idempotency key, then wipes the content`() = runTest {
        repo.enqueue(captured("premier", MonitoredApp.WHATSAPP))
        repo.enqueue(captured("second", MonitoredApp.WHATSAPP).copy(occurredAt = NOW + 1))
        server.enqueue(ok())
        server.enqueue(ok())

        assertEquals(FlushOutcome.DONE, repo.flush())

        val first = server.takeRequest()
        assertEquals("POST", first.method)
        assertEquals("/items", first.url.encodedPath)
        assertEquals("Bearer tok-1", first.headers["Authorization"])
        assertEquals("id-1", first.headers["Idempotency-Key"])
        val body = Json.parseToJsonElement(first.body!!.utf8()).jsonObject
        assertEquals("premier", body["text"]!!.jsonPrimitive.content)
        assertEquals("whatsapp_notification", body["channel"]!!.jsonPrimitive.content)
        assertEquals("BJ", body["country"]!!.jsonPrimitive.content)
        assertEquals("fr", body["language"]!!.jsonPrimitive.content)
        assertEquals("2025-12-01T12:00:00Z", body["occurred_at"]!!.jsonPrimitive.content)
        assertEquals(64, body["conversation"]!!.jsonObject["key"]!!.jsonPrimitive.content.length)
        assertEquals("second", Json.parseToJsonElement(server.takeRequest().body!!.utf8()).jsonObject["text"]!!.jsonPrimitive.content)

        dao.rows.value.values.forEach {
            assertEquals(ItemStatus.SENT, it.status)
            assertNull(it.text)
            assertNull(it.senderName)
        }
        assertEquals(NOW, settings.value.lastSentAt)
    }

    @Test fun `server errors keep the item for a retry`() = runTest {
        repo.enqueue(captured("x", MonitoredApp.WHATSAPP))
        server.enqueue(status(503))
        assertEquals(FlushOutcome.RETRY_LATER, repo.flush())
        val row = dao.rows.value.values.single()
        assertEquals(ItemStatus.PENDING, row.status)
        assertEquals("x", row.text)
        assertEquals(1, row.attempts)

        server.enqueue(ok())
        assertEquals(FlushOutcome.DONE, repo.flush())
        assertEquals(ItemStatus.SENT, dao.rows.value.values.single().status)
    }

    @Test fun `a refused item is dropped and does not block the queue`() = runTest {
        repo.enqueue(captured("bad", MonitoredApp.WHATSAPP))
        repo.enqueue(captured("good", MonitoredApp.WHATSAPP).copy(occurredAt = NOW + 1))
        server.enqueue(status(422, """{"error":{"code":"invalid_payload","message":"nope"}}"""))
        server.enqueue(ok())

        assertEquals(FlushOutcome.DONE, repo.flush())
        val byText = dao.rows.value.values.associateBy { it.clientItemId }
        assertEquals(ItemStatus.REJECTED, byText["id-1"]!!.status)
        assertEquals("invalid_payload", byText["id-1"]!!.lastError)
        assertNull(byText["id-1"]!!.text)
        assertEquals(ItemStatus.SENT, byText["id-2"]!!.status)
    }

    @Test fun `a revoked token stops everything and forgets the pairing`() = runTest {
        repo.enqueue(captured("x", MonitoredApp.WHATSAPP))
        server.enqueue(status(401))
        assertEquals(FlushOutcome.AUTH_LOST, repo.flush())
        assertTrue(session.rejected)
        assertEquals(ItemStatus.PENDING, dao.rows.value.values.single().status)
        assertEquals(FlushOutcome.NOT_PAIRED, repo.flush())
    }

    @Test fun `changed settings are pushed before the items`() = runTest {
        settings.value = settings.value.copy(settingsDirty = true, trustedPerson = TrustedPerson("Awa", "+2290196000000"), paused = false)
        server.enqueue(status(200, "{}"))
        assertEquals(FlushOutcome.DONE, repo.flush())

        val req = server.takeRequest()
        assertEquals("PUT", req.method)
        assertEquals("/devices/me/settings", req.url.encodedPath)
        val body = Json.parseToJsonElement(req.body!!.utf8()).jsonObject
        assertEquals("+2290196000000", body["trusted_person"]!!.jsonObject["phone"]!!.jsonPrimitive.content)
        assertFalse(settings.value.settingsDirty)
    }

    @Test fun `unsent items older than the retention are dropped`() = runTest {
        val old = ItemRepository(dao, ApiClient({ server.url("/").toString() }), session, settings, clock = { NOW - ItemRepository.RETENTION_MS - 1 }, newId = { "old" })
        old.enqueue(captured("ancien", MonitoredApp.WHATSAPP))
        assertEquals(FlushOutcome.DONE, repo.flush())
        assertTrue(dao.rows.value.isEmpty())
        assertEquals(0, server.requestCount)
    }

    @Test fun `manual shares are queued with the manual channel`() = runTest {
        assertTrue(repo.enqueueManual("  Envoyez 25 000 F au 0166000000  ", "sms"))
        val row = dao.rows.value.values.single()
        assertEquals(MonitoredApp.MANUAL_CHANNEL, row.channel)
        assertEquals("sms", row.sourceApp)
        assertEquals("Envoyez 25 000 F au 0166000000", row.text)
    }

    @Test fun `nothing is sent when the phone is not paired`() = runTest {
        session.current = null
        repo.enqueue(captured("x", MonitoredApp.WHATSAPP))
        assertEquals(FlushOutcome.NOT_PAIRED, repo.flush())
        assertEquals(0, server.requestCount)
    }
}
