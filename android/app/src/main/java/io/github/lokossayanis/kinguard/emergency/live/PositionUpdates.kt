package io.github.lokossayanis.kinguard.emergency.live

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.emergency.IncidentTracker
import io.github.lokossayanis.kinguard.emergency.Locator
import io.github.lokossayanis.kinguard.emergency.isIncidentId
import io.github.lokossayanis.kinguard.emergency.tellsMore
import io.github.lokossayanis.kinguard.emergency.toPayload
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch

/**
 * Sends the victim's position while the incident is open (#71), so that an ambulance finds
 * someone who is being moved. Runs inside [LiveLocationService] only. Ends by itself as soon
 * as the incident is over, closed on the phone, or the person stops sharing.
 */
class PositionUpdates(
    private val api: ApiClient,
    private val session: DeviceSession,
    private val locator: Locator,
    private val tracker: IncidentTracker,
    /** Tries the reports still waiting: no position is sent before the report itself. */
    private val flushReports: suspend () -> Unit,
    private val now: () -> Long = System::currentTimeMillis,
) {
    /** Returns when there is nothing to share any more. */
    suspend fun run() = coroutineScope {
        val loop = launch {
            while (true) {
                tick()
                delay(EVERY_MS)
            }
        }
        // Also stops a position search under way, not only the next one.
        tracker.active.first { it?.isSharing != true }
        loop.cancel()
    }

    private suspend fun tick() {
        val incident = tracker.active.value ?: return
        val since = incident.sharingSinceMs ?: return
        if (now() - since > MAX_MS) return stop(incident)
        if (!incident.delivered) return flushReports()
        // Asks first: an incident the dispatcher closed must not cost one more position.
        tracker.refresh()
        if (tracker.active.value?.isSharing == true) sendPosition(incident)
    }

    private suspend fun sendPosition(incident: ActiveIncident) {
        val id = incident.incidentId?.takeIf(::isIncidentId) ?: return stop(incident)
        val token = session.pairing()?.token ?: return stop(incident)
        val fix = locator.currentFix(FIX_TIMEOUT_MS) ?: return
        if (!tellsMore(incident.position, fix)) return
        when (val r = api.sendPosition(token, id, fix.toPayload())) {
            is ApiResult.Ok -> tracker.update(incident.reportId) { it.copy(position = fix) }
            is ApiResult.Failure -> when (r.kind) {
                ApiResult.Kind.AUTH -> {
                    session.onTokenRejected()
                    stop(incident)
                }
                ApiResult.Kind.REJECTED -> if (r.httpStatus == 404) stop(incident)
                ApiResult.Kind.RATE_LIMITED -> delay((r.retryAfterSeconds ?: 0) * 1000)
                else -> Unit // no network: the next position replaces this one
            }
        }
    }

    private suspend fun stop(incident: ActiveIncident) = tracker.update(incident.reportId) { it.copy(sharingSinceMs = null) }

    companion object {
        /** The server accepts 60 in 10 minutes (backend/app/incidents/dispatch.py). */
        const val EVERY_MS = 30_000L
        private const val FIX_TIMEOUT_MS = 15_000L

        /** An incident nobody closed must not follow someone all day. "Share again" restarts it. */
        const val MAX_MS = 3 * 60 * 60_000L
    }
}
