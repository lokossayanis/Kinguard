package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Instant

/**
 * The incident in progress, kept in [memory] so that a killed process or a restarted phone
 * still shows it (#71). `GET /devices/me/incidents/{id}` refreshes it.
 */
class PersistentIncidentTracker(
    private val api: ApiClient,
    private val session: DeviceSession,
    private val memory: IncidentMemory,
    scope: CoroutineScope,
    private val now: () -> Long = System::currentTimeMillis,
) : IncidentTracker {
    private val _active = MutableStateFlow<ActiveIncident?>(null)
    override val active: StateFlow<ActiveIncident?> = _active.asStateFlow()

    private val restored = scope.launch {
        val saved = storage { memory.load() } ?: return@launch
        // Past half a day it would only stand in the way of a new SOS.
        if (saved.isRunning && now() - saved.sentAtMs < RESTORE_MAX_AGE_MS) _active.compareAndSet(null, saved)
    }

    init {
        // One writer, after the restore: what is on disk always ends up being the last value.
        scope.launch {
            restored.join()
            _active.collect { storage { memory.save(it) } }
        }
    }

    override fun start(incident: ActiveIncident) {
        _active.value = incident
    }

    override suspend fun update(reportId: String, change: (ActiveIncident) -> ActiveIncident) {
        restored.join()
        // The person may have closed the screen meanwhile: never resurrect it.
        _active.update { if (it?.reportId == reportId) change(it) else it }
    }

    override fun share(on: Boolean) = _active.update { it?.copy(sharingSinceMs = if (on) now() else null) }

    override suspend fun refresh() {
        val current = _active.value ?: return
        val id = current.incidentId?.takeIf(::isIncidentId) ?: return
        val token = session.pairing()?.token ?: return
        val r = api.myIncident(token, id) as? ApiResult.Ok ?: return
        val eta = r.value.etaAt?.let { runCatching { Instant.parse(it).toEpochMilli() }.getOrNull() }
        _active.update { now ->
            if (now?.incidentId != id) {
                now
            } else {
                now.copy(
                    state = IncidentState.fromWire(r.value.state),
                    confirmations = r.value.confirmations,
                    unitName = r.value.unitName,
                    etaMs = eta,
                )
            }
        }
    }

    override fun end() {
        _active.value = null
    }

    override suspend fun forget() {
        restored.join()
        _active.value = null
    }

    private companion object {
        const val RESTORE_MAX_AGE_MS = 12 * 60 * 60_000L
    }
}
