package io.github.lokossayanis.kinguard.data

import io.github.lokossayanis.kinguard.data.SettingsSync.FlushOutcome
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.settings.AppSettings
import io.github.lokossayanis.kinguard.data.settings.TrustedPerson
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class SettingsSyncTest {
    private val server = MockWebServer()
    private val session = FakeSession()
    private val settings = FakeSettings(
        AppSettings(language = "fr", trustedPerson = TrustedPerson("Awa", "+2290197000001"), settingsDirty = true),
    )

    @Before fun setUp() = server.start()

    @After fun tearDown() = server.close()

    private fun sync() = SettingsSync(ApiClient(baseUrl = { server.url("/").toString() }), session, settings)

    @Test fun `dirty settings are sent once, with the relative`() = runTest {
        server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true}""").build())
        assertEquals(FlushOutcome.DONE, sync().flush())
        val recorded = server.takeRequest()
        assertEquals("PUT", recorded.method)
        assertEquals("Bearer tok-1", recorded.headers["Authorization"])
        assertTrue(recorded.body!!.utf8().contains("\"phone\":\"+2290197000001\""))
        assertFalse(settings.value.settingsDirty)
        assertEquals(FlushOutcome.DONE, sync().flush())
        assertEquals(1, server.requestCount)
    }

    @Test fun `a server error is retried later and keeps the settings dirty`() = runTest {
        server.enqueue(MockResponse.Builder().code(503).build())
        assertEquals(FlushOutcome.RETRY_LATER, sync().flush())
        assertTrue(settings.value.settingsDirty)
    }

    @Test fun `a revoked token forgets the pairing`() = runTest {
        server.enqueue(MockResponse.Builder().code(401).body("""{"error":{"code":"unauthorized"}}""").build())
        assertEquals(FlushOutcome.AUTH_LOST, sync().flush())
        assertTrue(session.rejected)
    }

    @Test fun `nothing is sent before pairing`() = runTest {
        session.current = null
        assertEquals(FlushOutcome.NOT_PAIRED, sync().flush())
        assertEquals(0, server.requestCount)
    }
}
