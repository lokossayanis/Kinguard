package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.FakeSession
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.emergency.interim.ApiIncidentTracker
import io.github.lokossayanis.kinguard.emergency.interim.DirectReportSender
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ReportSenderTest {
    private val server = MockWebServer()
    private val gps = Fix(6.3703, 2.4186, 12f, FixSource.GPS, 1_796_000_000_000)
    private val draft = ReportDraft(IncidentType.ROAD_CRASH, ReporterRole.WITNESS, "", null)

    @Before fun setUp() = server.start()

    @After fun tearDown() = server.close()

    private fun api() = ApiClient(baseUrl = { server.url("/api/").toString() })

    private fun TestScope.sender(session: FakeSession = FakeSession()): Pair<DirectReportSender, ApiIncidentTracker> {
        val tracker = ApiIncidentTracker(api(), session)
        return DirectReportSender(api(), session, backgroundScope, tracker, now = { 1_796_000_000_000 }) to tracker
    }

    private val created = """{"report_id":"rep_1","incident_id":"inc_23f7ced80000000c","incident_state":"confirmed","confirmations":2}"""

    @Test fun `a sent report comes back with its incident and the device token`() = runTest {
        server.enqueue(MockResponse.Builder().code(201).body(created).build())
        val (s, _) = sender()
        val out = s.send(draft, gps) as SendOutcome.Sent
        assertEquals("inc_23f7ced80000000c", out.incident.incidentId)
        assertEquals(IncidentState.CONFIRMED, out.incident.state)
        assertEquals(2, out.incident.confirmations)
        assertTrue(out.incident.delivered)
        val r = server.takeRequest()
        assertEquals("/api/reports", r.url.encodedPath)
        assertEquals("Bearer tok-1", r.headers["Authorization"])
        assertTrue(r.body!!.utf8().contains("\"client_report_id\""))
    }

    @Test fun `no fix and no saved place sends nothing`() = runTest {
        val (s, _) = sender()
        assertEquals(SendOutcome.NoPosition, s.send(draft, null))
        assertEquals(0, server.requestCount)
    }

    @Test fun `offline it is queued, then retried with the same client id`() = runTest {
        server.enqueue(MockResponse.Builder().code(503).build())
        server.enqueue(MockResponse.Builder().code(201).body(created).build())
        val (s, tracker) = sender()
        val out = s.send(draft, gps)
        assertTrue(out is SendOutcome.Queued)
        tracker.start((out as SendOutcome.Queued).incident)
        assertFalse(tracker.active.value!!.delivered)

        advanceTimeBy(15_001)
        runCurrent()
        // MockWebServer answers on its own thread: wait for the retry to land.
        val first = server.takeRequest().body!!.utf8()
        val second = server.takeRequest().body!!.utf8()
        val id = Regex("\"client_report_id\":\"([^\"]+)\"")
        assertEquals(id.find(first)!!.groupValues[1], id.find(second)!!.groupValues[1])
    }

    @Test fun `a refused token unpairs the phone`() = runTest {
        server.enqueue(MockResponse.Builder().code(401).build())
        val session = FakeSession()
        val (s, _) = sender(session)
        val out = s.send(draft, gps) as SendOutcome.Rejected
        assertEquals("auth", out.code)
        assertTrue(session.rejected)
    }

    @Test fun `the tracker takes state, unit and ETA from the server`() = runTest {
        server.enqueue(MockResponse.Builder().code(200).body("""{"state":"en_route","confirmations":3,"unit_name":"SAMU Cotonou 2","eta_at":"2026-12-07T19:42:00Z"}""").build())
        val session = FakeSession()
        val tracker = ApiIncidentTracker(api(), session)
        tracker.start(ActiveIncident("inc_23f7ced80000000c", IncidentType.FIRE, ReporterRole.VICTIM, IncidentState.CONFIRMED, 2, null, null, 0, true))
        tracker.refresh()
        val now = tracker.active.value!!
        assertEquals(IncidentState.EN_ROUTE, now.state)
        assertEquals("SAMU Cotonou 2", now.unitName)
        assertEquals(java.time.Instant.parse("2026-12-07T19:42:00Z").toEpochMilli(), now.etaMs)
        assertEquals("/api/devices/me/incidents/inc_23f7ced80000000c", server.takeRequest().url.encodedPath)
    }

    @Test fun `a failed refresh keeps the last known state`() = runTest {
        server.enqueue(MockResponse.Builder().code(404).build())
        val tracker = ApiIncidentTracker(api(), FakeSession())
        val start = ActiveIncident("inc_23f7ced80000000c", IncidentType.FIRE, ReporterRole.VICTIM, IncidentState.CONFIRMED, 2, null, null, 0, true)
        tracker.start(start)
        tracker.refresh()
        assertEquals(start, tracker.active.value)
    }
}
