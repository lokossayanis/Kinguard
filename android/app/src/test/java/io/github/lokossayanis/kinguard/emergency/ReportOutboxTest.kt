package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.FakeSession
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.emergency.ReportOutbox.FlushOutcome
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.util.concurrent.TimeUnit

class ReportOutboxTest {
    private val server = MockWebServer()
    private var clock = 1_796_000_000_000
    private val gps = Fix(6.3703, 2.4186, 12f, FixSource.GPS, clock)
    private val witness = ReportDraft(IncidentType.ROAD_CRASH, ReporterRole.WITNESS, "", null)
    private val sos = witness.copy(role = ReporterRole.VICTIM)
    private val queue = FakeQueue()
    private val retries = mutableListOf<Long>()

    @Before fun setUp() = server.start()

    @After fun tearDown() = server.close()

    private fun api() = ApiClient(baseUrl = { server.url("/api/").toString() })

    private fun TestScope.tracker(memory: FakeMemory = FakeMemory()) =
        PersistentIncidentTracker(api(), FakeSession(), memory, backgroundScope, now = { clock })

    private fun TestScope.outbox(tracker: IncidentTracker, session: FakeSession = FakeSession(), queue: ReportQueue = this@ReportOutboxTest.queue) =
        ReportOutbox(api(), session, queue, tracker, backgroundScope, retryIn = { retries += it }, now = { clock })

    private fun answer(code: Int, body: String = "", retryAfter: Int? = null) = server.enqueue(
        MockResponse.Builder().code(code).body(body).apply { retryAfter?.let { addHeader("Retry-After", it) } }.build(),
    )

    private val created = """{"report_id":"rep_1","incident_id":"inc_23f7ced80000000c","incident_state":"confirmed","confirmations":2}"""

    private fun sentId(): String = Regex("\"client_report_id\":\"([^\"]+)\"").find(server.takeRequest().body!!.utf8())!!.groupValues[1]

    @Test fun `a sent report comes back with its incident and the device token`() = runTest {
        answer(201, created)
        val tracker = tracker()
        val out = outbox(tracker).send(witness, gps) as SendOutcome.Sent
        assertEquals("inc_23f7ced80000000c", out.incident.incidentId)
        assertEquals(IncidentState.CONFIRMED, out.incident.state)
        assertEquals(2, out.incident.confirmations)
        assertTrue(out.incident.delivered)
        assertEquals(out.incident, tracker.active.value)
        assertTrue(queue.reports.isEmpty())
        val r = server.takeRequest()
        assertEquals("/api/reports", r.url.encodedPath)
        assertEquals("Bearer tok-1", r.headers["Authorization"])
    }

    @Test fun `no fix and no saved place sends nothing and keeps nothing`() = runTest {
        assertEquals(SendOutcome.NoPosition, outbox(tracker()).send(witness, null))
        assertEquals(0, server.requestCount)
        assertTrue(queue.reports.isEmpty())
    }

    @Test fun `only an SOS shares the position afterwards`() = runTest {
        answer(201, created)
        answer(201, created)
        val tracker = tracker()
        val outbox = outbox(tracker)
        outbox.send(witness, gps)
        assertFalse(tracker.active.value!!.isSharing)
        outbox.send(sos, gps)
        assertTrue(tracker.active.value!!.isSharing)
        assertEquals(gps, tracker.active.value!!.position)
    }

    @Test fun `a report the network refused leaves from a new process with the same id`() = runTest {
        answer(503)
        answer(201, created)
        val memory = FakeMemory()
        val first = tracker(memory)
        assertTrue(outbox(first).send(sos, gps) is SendOutcome.Queued)
        assertFalse(first.active.value!!.delivered)
        assertEquals(listOf(ReportOutbox.SAFETY_NET_S, 0L), retries)
        assertEquals(1, queue.reports.size)
        memory.saved = first.active.value

        // The process died. Same disk, everything else new.
        val second = tracker(memory)
        assertEquals(FlushOutcome.EMPTY, outbox(second).flush())
        val now = second.active.value!!
        assertTrue(now.delivered)
        assertTrue(now.isSharing)
        assertEquals("inc_23f7ced80000000c", now.incidentId)
        assertTrue(queue.reports.isEmpty())
        assertEquals(sentId(), sentId())
    }

    @Test fun `leaving the screen does not cancel the alert`() = runTest {
        server.enqueue(MockResponse.Builder().code(201).body(created).headersDelay(300, TimeUnit.MILLISECONDS).build())
        val tracker = tracker()
        val outbox = outbox(tracker)
        val screen = launch { outbox.send(sos, gps) }
        testScheduler.runCurrent()
        server.takeRequest() // on its way
        screen.cancel()
        while (tracker.active.value == null) {
            Thread.sleep(20) // the HTTP call runs on a real thread
            testScheduler.runCurrent()
        }
        assertTrue(tracker.active.value!!.delivered)
        assertTrue(queue.reports.isEmpty())
    }

    @Test fun `a report refused later says so instead of trying for ever`() = runTest {
        answer(503)
        answer(422, """{"error":{"code":"invalid_payload"}}""")
        val tracker = tracker()
        val outbox = outbox(tracker)
        outbox.send(witness, gps)
        assertEquals(FlushOutcome.EMPTY, outbox.flush())
        assertTrue(tracker.active.value!!.failed)
        assertFalse(tracker.active.value!!.isRunning)
        assertTrue(queue.reports.isEmpty())
    }

    @Test fun `a report too old to help is dropped and the screen says so`() = runTest {
        answer(503)
        val tracker = tracker()
        val outbox = outbox(tracker)
        outbox.send(sos, gps)
        clock += ReportOutbox.MAX_AGE_MS + 1
        assertEquals(FlushOutcome.EMPTY, outbox.flush())
        assertEquals(1, server.requestCount)
        assertTrue(tracker.active.value!!.failed)
        assertFalse(tracker.active.value!!.isSharing)
    }

    @Test fun `the wait asked by the server is respected`() = runTest {
        answer(429, retryAfter = 120)
        answer(201, created)
        val outbox = outbox(tracker())
        assertTrue(outbox.send(witness, gps) is SendOutcome.Queued)
        assertEquals(120L, retries.last())
        assertEquals(FlushOutcome.RETRY_LATER, outbox.flush())
        assertEquals(1, server.requestCount)
        clock += 121_000
        assertEquals(FlushOutcome.EMPTY, outbox.flush())
        assertEquals(2, server.requestCount)
    }

    @Test fun `a cancelled alert is not sent later`() = runTest {
        answer(503)
        val tracker = tracker()
        val outbox = outbox(tracker)
        outbox.send(sos, gps)
        outbox.cancel(tracker.active.value!!.reportId)
        assertEquals(FlushOutcome.EMPTY, outbox.flush())
        assertEquals(1, server.requestCount)
    }

    @Test fun `a refused token unpairs the phone`() = runTest {
        answer(401)
        val session = FakeSession()
        val out = outbox(tracker(), session).send(witness, gps) as SendOutcome.Rejected
        assertEquals("auth", out.code)
        assertTrue(session.rejected)
        assertTrue(queue.reports.isEmpty())
    }

    @Test fun `a full disk does not stop an alert, and is not mistaken for a queue`() = runTest {
        answer(201, created)
        answer(503)
        val tracker = tracker()
        val outbox = outbox(tracker, queue = FakeQueue(broken = true))
        assertTrue(outbox.send(sos, gps) is SendOutcome.Sent)
        tracker.end()
        assertTrue(outbox.send(sos, gps) is SendOutcome.Rejected)
        assertNull(tracker.active.value)
    }
}
