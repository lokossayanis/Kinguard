package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.api.ReportPayload
import io.github.lokossayanis.kinguard.data.api.ReportResponse
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

/** A report as it waits on disk: the body to send, unchanged from one try to the next. */
data class QueuedReport(val payload: ReportPayload, val queuedAtMs: Long) {
    val id: String get() = payload.clientReportId
}

/**
 * Sends reports, and keeps those the network refused (#71). A report is written to disk
 * before the first try, so neither a dead zone nor a killed process loses it; every try
 * carries the same `client_report_id`, so the server never counts one twice.
 *
 * Who retries: [retryIn] (WorkManager, as soon as the phone is online), plus the incident
 * screen and the position service while they run. The SMS fallback is #76.
 */
class ReportOutbox(
    private val api: ApiClient,
    private val session: DeviceSession,
    private val queue: ReportQueue,
    private val tracker: IncidentTracker,
    private val scope: CoroutineScope,
    private val retryIn: (seconds: Long) -> Unit,
    private val now: () -> Long = System::currentTimeMillis,
) : ReportSender {

    enum class FlushOutcome { EMPTY, RETRY_LATER }

    private val sending: MutableSet<String> = ConcurrentHashMap.newKeySet()

    /** The server said "not before": no use asking every 15 s. */
    @Volatile private var holdUntilMs = 0L

    // In the app scope: leaving the screen must not cancel an alert half way.
    override suspend fun send(draft: ReportDraft, fix: Fix?): SendOutcome = scope.async { sendNow(draft, fix) }.await()

    private suspend fun sendNow(draft: ReportDraft, fix: Fix?): SendOutcome {
        val position = draft.savedPlace?.asFix(now()) ?: fix ?: return SendOutcome.NoPosition
        if (session.pairing() == null) return SendOutcome.Rejected("not_paired")
        val report = QueuedReport(buildReportPayload(draft, position, UUID.randomUUID().toString()), now())
        val waiting = ActiveIncident(
            incidentId = null,
            type = draft.type,
            role = draft.role,
            state = IncidentState.REPORTED,
            confirmations = 1,
            unitName = null,
            etaMs = null,
            sentAtMs = report.queuedAtMs,
            delivered = false,
            reportId = report.id,
            position = position,
            sharingSinceMs = report.queuedAtMs.takeIf { draft.role == ReporterRole.VICTIM },
        )
        sending.add(report.id)
        try {
            val stored = storage { queue.put(report) } != null
            // If the process dies during this try, the queue is still looked at later.
            if (stored) retryIn(SAFETY_NET_S)
            return when (val r = post(report)) {
                is Try.Delivered -> SendOutcome.Sent(waiting.deliveredAs(r.response).also(tracker::start))
                is Try.Refused -> SendOutcome.Rejected(r.code)
                is Try.Later -> {
                    if (!stored) return SendOutcome.Rejected("storage")
                    retryIn(r.afterSeconds ?: 0)
                    SendOutcome.Queued(waiting.also(tracker::start))
                }
            }
        } finally {
            sending.remove(report.id)
        }
    }

    /** Tries every waiting report once. Safe to call from several places at a time. */
    suspend fun flush(): FlushOutcome {
        val waiting = storage { queue.all() }.orEmpty()
        var left = false
        for (report in waiting) {
            if (now() - report.queuedAtMs > MAX_AGE_MS) {
                storage { queue.remove(report.id) }
                tracker.update(report.id) { it.copy(failed = true) }
                continue
            }
            if (now() < holdUntilMs || !sending.add(report.id)) {
                left = true
                continue
            }
            try {
                when (val r = post(report)) {
                    is Try.Delivered -> tracker.update(report.id) { it.deliveredAs(r.response) }
                    is Try.Refused -> tracker.update(report.id) { it.copy(failed = true) }
                    is Try.Later -> {
                        left = true
                        // Still offline: the next ones would only wait for their own timeout.
                        if (r.offline) break
                    }
                }
            } finally {
                sending.remove(report.id)
            }
        }
        return if (left) FlushOutcome.RETRY_LATER else FlushOutcome.EMPTY
    }

    /** The person gave up on an alert that was still waiting. */
    suspend fun cancel(reportId: String) {
        storage { queue.remove(reportId) }
    }

    /** The phone is no longer paired: these reports have no sender any more. */
    suspend fun clear() {
        storage { queue.clear() }
    }

    private sealed interface Try {
        data class Delivered(val response: ReportResponse) : Try
        data class Refused(val code: String?) : Try
        data class Later(val afterSeconds: Long?, val offline: Boolean) : Try
    }

    private suspend fun post(report: QueuedReport): Try {
        val token = session.pairing()?.token ?: return Try.Refused("not_paired")
        val result = when (val r = api.report(token, report.payload)) {
            is ApiResult.Ok -> Try.Delivered(r.value)
            is ApiResult.Failure -> when {
                r.kind == ApiResult.Kind.AUTH -> {
                    session.onTokenRejected()
                    Try.Refused("auth")
                }
                r.isRetryable -> {
                    r.retryAfterSeconds?.let { holdUntilMs = now() + it * 1000 }
                    Try.Later(r.retryAfterSeconds, offline = r.kind == ApiResult.Kind.NETWORK)
                }
                else -> Try.Refused(r.errorCode)
            }
        }
        if (result !is Try.Later) storage { queue.remove(report.id) }
        return result
    }

    private fun ActiveIncident.deliveredAs(r: ReportResponse) = copy(
        incidentId = r.incidentId,
        state = IncidentState.fromWire(r.incidentState),
        confirmations = r.confirmations,
        delivered = true,
        failed = false,
    )

    companion object {
        /** Longer than one HTTP call (25 s): this only matters if the process died. */
        const val SAFETY_NET_S = 30L

        /** After this, a report says nothing about now: the screen asks to call or send again. */
        const val MAX_AGE_MS = 6 * 60 * 60_000L
    }
}
