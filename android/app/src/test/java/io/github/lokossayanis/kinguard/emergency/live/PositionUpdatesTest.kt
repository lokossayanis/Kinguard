package io.github.lokossayanis.kinguard.emergency.live

import io.github.lokossayanis.kinguard.data.FakeSession
import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.emergency.FakeLocator
import io.github.lokossayanis.kinguard.emergency.FakeMemory
import io.github.lokossayanis.kinguard.emergency.Fix
import io.github.lokossayanis.kinguard.emergency.FixSource
import io.github.lokossayanis.kinguard.emergency.IncidentState
import io.github.lokossayanis.kinguard.emergency.IncidentType
import io.github.lokossayanis.kinguard.emergency.Locator
import io.github.lokossayanis.kinguard.emergency.PersistentIncidentTracker
import io.github.lokossayanis.kinguard.emergency.ReporterRole
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.util.concurrent.CopyOnWriteArrayList

@OptIn(ExperimentalCoroutinesApi::class)
class PositionUpdatesTest {
    private val id = "inc_23f7ced80000000c"
    private val start = Fix(6.3703, 2.4186, 12f, FixSource.GPS, 1_000)
    private val positions = CopyOnWriteArrayList<String>()
    private var states = ArrayDeque<String>()
    private var positionCode = 204

    private val server = MockWebServer().apply {
        dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                if (request.url.encodedPath == "/api/incidents/$id/positions") {
                    positions += request.body!!.utf8()
                    return MockResponse.Builder().code(positionCode).build()
                }
                val state = if (states.size > 1) states.removeFirst() else states.first()
                return MockResponse.Builder().code(200).body("""{"state":"$state","confirmations":2}""").build()
            }
        }
    }

    @Before fun setUp() = server.start()

    @After fun tearDown() = server.close()

    private fun api() = ApiClient(baseUrl = { server.url("/api/").toString() })

    private fun TestScope.tracker() = PersistentIncidentTracker(api(), FakeSession(), FakeMemory(), backgroundScope, now = { 0 })

    private val victim = ActiveIncident(
        id, IncidentType.ROAD_CRASH, ReporterRole.VICTIM, IncidentState.CONFIRMED, 2, null, null, 0, true,
        reportId = "r1", position = start, sharingSinceMs = 0,
    )

    private fun moved(n: Int) = start.copy(lat = start.lat + n * 0.002, fixedAtMs = 1_000L + n * 30_000)

    private fun updates(tracker: PersistentIncidentTracker, locator: Locator, session: FakeSession = FakeSession(), now: () -> Long = { 0 }, flush: suspend () -> Unit = {}) =
        PositionUpdates(api(), session, locator, tracker, flush, now)

    @Test fun `follows a victim who moves and stops when the incident closes`() = runTest {
        states = ArrayDeque(listOf("assigned", "en_route", "arrived", "closed"))
        val tracker = tracker()
        tracker.start(victim)
        val locator = FakeLocator(moved(1), moved(2), moved(3), moved(4))
        updates(tracker, locator).run()
        assertEquals(3, positions.size)
        assertTrue(positions[0].contains("\"source\":\"gps\"") && positions[0].contains("\"fixed_at\""))
        assertEquals("no position is read once closed", 3, locator.asked)
        assertEquals(IncidentState.CLOSED, tracker.active.value!!.state)
        assertEquals(moved(3), tracker.active.value!!.position)
    }

    @Test fun `a victim who does not move sends nothing more`() = runTest {
        states = ArrayDeque(listOf("assigned", "en_route", "closed"))
        val tracker = tracker()
        tracker.start(victim)
        updates(tracker, FakeLocator(start.copy(fixedAtMs = 31_000), start.copy(accuracyM = 40f, fixedAtMs = 61_000))).run()
        assertTrue(positions.isEmpty())
    }

    @Test fun `a witness is never followed`() = runTest {
        val tracker = tracker()
        tracker.start(victim.copy(role = ReporterRole.WITNESS))
        val locator = FakeLocator(moved(1))
        updates(tracker, locator).run()
        assertEquals(0, locator.asked)
        assertEquals(0, server.requestCount)
    }

    @Test fun `stopping ends at once, even in the middle of a search`() = runTest {
        states = ArrayDeque(listOf("confirmed"))
        val tracker = tracker()
        tracker.start(victim)
        val searching = CompletableDeferred<Unit>()
        val locator = object : Locator {
            override fun hasPermission() = true
            override suspend fun currentFix(timeoutMs: Long): Fix? {
                searching.complete(Unit)
                awaitCancellation()
            }
        }
        val job = launch { updates(tracker, locator).run() }
        searching.await()
        tracker.share(false)
        job.join()
        assertTrue(positions.isEmpty())
        assertEquals("the emergency itself goes on", true, tracker.active.value!!.isRunning)
    }

    @Test fun `waits for the report itself before any position`() = runTest {
        states = ArrayDeque(listOf("reported", "closed"))
        val tracker = tracker()
        tracker.start(victim.copy(incidentId = null, delivered = false))
        var tries = 0
        val locator = FakeLocator(moved(1))
        updates(tracker, locator, flush = {
            assertEquals(0, locator.asked)
            if (++tries == 3) tracker.update("r1") { it.copy(incidentId = id, delivered = true) }
        }).run()
        assertEquals(3, tries)
        assertEquals(1, positions.size)
    }

    @Test fun `an incident the server no longer knows ends the updates`() = runTest {
        states = ArrayDeque(listOf("confirmed"))
        positionCode = 404
        val tracker = tracker()
        tracker.start(victim)
        updates(tracker, FakeLocator(moved(1))).run()
        assertEquals(1, positions.size)
        assertNull(tracker.active.value!!.sharingSinceMs)
    }

    @Test fun `a revoked phone stops and asks to pair again`() = runTest {
        states = ArrayDeque(listOf("confirmed"))
        positionCode = 401
        val session = FakeSession()
        val tracker = tracker()
        tracker.start(victim)
        updates(tracker, FakeLocator(moved(1)), session).run()
        assertTrue(session.rejected)
    }

    @Test fun `an incident nobody closes does not follow someone all day`() = runTest {
        states = ArrayDeque(listOf("confirmed"))
        val tracker = tracker()
        tracker.start(victim)
        updates(tracker, FakeLocator(moved(1)), now = { PositionUpdates.MAX_MS + 1 }).run()
        runCurrent()
        assertEquals(0, server.requestCount)
        assertTrue(tracker.active.value!!.isRunning)
    }
}
