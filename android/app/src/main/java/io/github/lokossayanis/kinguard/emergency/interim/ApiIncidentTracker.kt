package io.github.lokossayanis.kinguard.emergency.interim

import io.github.lokossayanis.kinguard.data.api.ApiClient
import io.github.lokossayanis.kinguard.data.api.ApiResult
import io.github.lokossayanis.kinguard.data.auth.DeviceSession
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.emergency.IncidentState
import io.github.lokossayanis.kinguard.emergency.IncidentTracker
import io.github.lokossayanis.kinguard.emergency.isIncidentId
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import java.time.Instant

/**
 * INTERIM until #71 (Raoul) keeps the active incident across process death and sends
 * position updates from a foreground service. Holds the incident in memory and refreshes
 * it with `GET /devices/me/incidents/{id}` (proposed in docs/api/incidents-api.md); until
 * the backend serves it, the screen keeps the state returned when the report was sent.
 */
class ApiIncidentTracker(
    private val api: ApiClient,
    private val session: DeviceSession,
) : IncidentTracker {
    private val _active = MutableStateFlow<ActiveIncident?>(null)
    override val active: StateFlow<ActiveIncident?> = _active.asStateFlow()

    override fun start(incident: ActiveIncident) {
        _active.value = incident
    }

    override suspend fun refresh() {
        val current = _active.value ?: return
        val id = current.incidentId?.takeIf(::isIncidentId) ?: return
        val token = session.pairing()?.token ?: return
        val r = api.myIncident(token, id) as? ApiResult.Ok ?: return
        val eta = r.value.etaAt?.let { runCatching { Instant.parse(it).toEpochMilli() }.getOrNull() }
        _active.update { now ->
            // The person may have closed the screen meanwhile: never resurrect it.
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
}
