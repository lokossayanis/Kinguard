package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.FakeSession
import io.github.lokossayanis.kinguard.data.api.ApiClient
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class IncidentTrackerTest {
    private val server = MockWebServer()
    private val now = 1_796_000_000_000
    private val hour = 60 * 60_000L
    private val incident = ActiveIncident(
        "inc_23f7ced80000000c", IncidentType.FIRE, ReporterRole.VICTIM, IncidentState.CONFIRMED, 2, null, null, now, true,
        reportId = "r1", position = Fix(6.37, 2.41, 12f, FixSource.GPS, now), sharingSinceMs = now,
    )

    @Before fun setUp() = server.start()

    @After fun tearDown() = server.close()

    private fun TestScope.tracker(memory: IncidentMemory = FakeMemory(), at: Long = now) =
        PersistentIncidentTracker(ApiClient(baseUrl = { server.url("/api/").toString() }), FakeSession(), memory, backgroundScope, now = { at })

    @Test fun `takes state, unit and ETA from the server`() = runTest {
        server.enqueue(MockResponse.Builder().code(200).body("""{"state":"en_route","confirmations":3,"unit_name":"SAMU Cotonou 2","eta_at":"2026-12-07T19:42:00Z"}""").build())
        val tracker = tracker()
        tracker.start(incident)
        tracker.refresh()
        val seen = tracker.active.value!!
        assertEquals(IncidentState.EN_ROUTE, seen.state)
        assertEquals("SAMU Cotonou 2", seen.unitName)
        assertEquals(java.time.Instant.parse("2026-12-07T19:42:00Z").toEpochMilli(), seen.etaMs)
        assertEquals("/api/devices/me/incidents/inc_23f7ced80000000c", server.takeRequest().url.encodedPath)
    }

    @Test fun `a failed refresh keeps the last known state`() = runTest {
        server.enqueue(MockResponse.Builder().code(404).build())
        val tracker = tracker()
        tracker.start(incident)
        tracker.refresh()
        assertEquals(incident, tracker.active.value)
    }

    @Test fun `the emergency in progress survives the end of the process`() = runTest {
        val memory = FakeMemory()
        tracker(memory).start(incident)
        runCurrent()
        val reopened = tracker(memory, at = now + hour)
        runCurrent()
        assertEquals(incident, reopened.active.value)
    }

    @Test fun `what is over, failed or from yesterday does not come back`() = runTest {
        val gone = listOf(
            incident.copy(state = IncidentState.CLOSED) to now,
            incident.copy(failed = true) to now,
            incident to now + 13 * hour,
        )
        for ((saved, at) in gone) {
            val memory = FakeMemory(saved)
            val tracker = tracker(memory, at)
            runCurrent()
            assertNull(tracker.active.value)
            assertNull(memory.saved)
        }
    }

    @Test fun `closing it clears the disk and nothing brings it back`() = runTest {
        val memory = FakeMemory(incident)
        val tracker = tracker(memory)
        runCurrent()
        tracker.end()
        tracker.update("r1") { it.copy(state = IncidentState.EN_ROUTE) }
        runCurrent()
        assertNull(tracker.active.value)
        assertNull(memory.saved)
    }

    @Test fun `only the person in need shares, and only until the end`() {
        assertTrue(incident.isSharing)
        assertFalse(incident.copy(role = ReporterRole.WITNESS).isSharing)
        assertFalse(incident.copy(state = IncidentState.CLOSED).isSharing)
        assertFalse(incident.copy(state = IncidentState.DISMISSED).isSharing)
        assertFalse(incident.copy(failed = true).isSharing)
        assertFalse(incident.copy(sharingSinceMs = null).isSharing)
    }

    @Test fun `what is written on disk reads back the same`() {
        val text = Json.encodeToString(ActiveIncident.serializer(), incident)
        assertEquals(incident, Json.decodeFromString(ActiveIncident.serializer(), text))
    }
}
