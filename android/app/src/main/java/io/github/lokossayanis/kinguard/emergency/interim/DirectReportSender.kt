package io.github.lokossayanis.kinguard.emergency.interim

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.ReportPayload
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.emergency.Fix
import io.github.lokossayanis.kinguard.emergency.IncidentState
import io.github.lokossayanis.kinguard.emergency.IncidentTracker
import io.github.lokossayanis.kinguard.emergency.ReportDraft
import io.github.lokossayanis.kinguard.emergency.ReportSender
import io.github.lokossayanis.kinguard.emergency.SendOutcome
import io.github.lokossayanis.kinguard.emergency.buildReportPayload
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.util.UUID

/**
 * INTERIM until #71 (Raoul) brings the persistent offline queue (Room + WorkManager) and the
 * SMS fallback (#76). Sends at once; when the network fails, retries every 15 s for an hour
 * while the app process lives. Retries reuse the same `client_report_id`.
 */
class DirectReportSender(
    private val api: ApiClient,
    private val session: DeviceSession,
    private val scope: CoroutineScope,
    private val tracker: IncidentTracker,
    private val now: () -> Long = System::currentTimeMillis,
) : ReportSender {

    override suspend fun send(draft: ReportDraft, fix: Fix?): SendOutcome {
        val position = draft.savedPlace?.asFix(now()) ?: fix ?: return SendOutcome.NoPosition
        val pairing = session.pairing() ?: return SendOutcome.Rejected("not_paired")
        val payload = buildReportPayload(draft, position, UUID.randomUUID().toString())
        val pending = ActiveIncident(
            incidentId = null,
            type = draft.type,
            role = draft.role,
            state = IncidentState.REPORTED,
            confirmations = 1,
            unitName = null,
            etaMs = null,
            sentAtMs = now(),
            delivered = false,
        )
        return when (val r = api.report(pairing.token, payload)) {
            is ApiResult.Ok -> SendOutcome.Sent(pending.delivered(r.value.incidentId, r.value.incidentState, r.value.confirmations))
            is ApiResult.Failure -> when {
                r.kind == ApiResult.Kind.AUTH -> {
                    session.onTokenRejected()
                    SendOutcome.Rejected("auth")
                }
                r.isRetryable -> {
                    scope.launch { retry(payload, pending) }
                    SendOutcome.Queued(pending)
                }
                else -> SendOutcome.Rejected(r.errorCode)
            }
        }
    }

    private suspend fun retry(payload: ReportPayload, pending: ActiveIncident) {
        repeat(MAX_RETRIES) {
            delay(RETRY_EVERY_MS)
            val token = session.pairing()?.token ?: return
            val r = api.report(token, payload)
            if (r is ApiResult.Ok) {
                // Update the screen only if it still shows this report.
                if (tracker.active.value?.sentAtMs == pending.sentAtMs) {
                    tracker.start(pending.delivered(r.value.incidentId, r.value.incidentState, r.value.confirmations))
                }
                return
            }
            if (r is ApiResult.Failure && !r.isRetryable) return
        }
    }

    private fun ActiveIncident.delivered(id: String, state: String, confirmations: Int) =
        copy(incidentId = id, state = IncidentState.fromWire(state), confirmations = confirmations, delivered = true)

    private companion object {
        const val RETRY_EVERY_MS = 15_000L
        const val MAX_RETRIES = 240 // one hour
    }
}
