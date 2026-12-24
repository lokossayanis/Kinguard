package io.github.lokossayanis.kinguard.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.lokossayanis.kinguard.KinGuardApp
import io.github.lokossayanis.kinguard.emergency.ActiveIncident
import io.github.lokossayanis.kinguard.emergency.Fix
import io.github.lokossayanis.kinguard.emergency.IncidentType
import io.github.lokossayanis.kinguard.emergency.ReportDraft
import io.github.lokossayanis.kinguard.emergency.ReporterRole
import io.github.lokossayanis.kinguard.emergency.SavedPlace
import io.github.lokossayanis.kinguard.emergency.SendOutcome
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID

/** Where the position of the form stands. */
sealed interface FixState {
    data object Idle : FixState
    data object Locating : FixState
    data class Found(val fix: Fix) : FixState
    /** Location off or no fix in time: a saved place is the way out. */
    data object Unavailable : FixState
    data object NoPermission : FixState
}

data class ReportForm(
    val role: ReporterRole = ReporterRole.WITNESS,
    val type: IncidentType? = null,
    val fix: FixState = FixState.Idle,
    val placeId: String? = null,
    val landmark: String = "",
    val sending: Boolean = false,
    val error: ReportError? = null,
)

enum class ReportError { NO_POSITION, REJECTED, NOT_PAIRED }

/** What the place editor is doing with the position. */
data class PlaceForm(
    val id: String? = null,
    val label: String = "",
    val note: String = "",
    val fix: FixState = FixState.Idle,
    val saving: Boolean = false,
)

/**
 * State of the emergency screens (#69): the report form, the saved places, the active
 * incident. All logic below the screens goes through the interfaces of emergency/Contracts.kt.
 */
class EmergencyViewModel(application: Application) : AndroidViewModel(application) {
    private val c = (application as KinGuardApp).container

    val places: StateFlow<List<SavedPlace>> =
        c.places.places.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val active: StateFlow<ActiveIncident?> = c.tracker.active

    private val _form = MutableStateFlow(ReportForm())
    val form: StateFlow<ReportForm> = _form.asStateFlow()

    private val _place = MutableStateFlow(PlaceForm())
    val place: StateFlow<PlaceForm> = _place.asStateFlow()

    private var locating: Job? = null

    fun hasLocationPermission(): Boolean = c.locator.hasPermission()

    // report ------------------------------------------------------------------------------
    fun startReport(role: ReporterRole) {
        _form.value = ReportForm(role = role)
        locateForReport()
    }

    /** Also called again after the permission dialog, and by "Try again". */
    fun locateForReport() {
        if (!c.locator.hasPermission()) {
            _form.update { it.copy(fix = FixState.NoPermission) }
            return
        }
        locating?.cancel()
        _form.update { it.copy(fix = FixState.Locating) }
        locating = viewModelScope.launch {
            val fix = c.locator.currentFix(FIX_TIMEOUT_MS)
            _form.update { it.copy(fix = if (fix != null) FixState.Found(fix) else FixState.Unavailable) }
        }
    }

    fun chooseType(type: IncidentType) = _form.update { it.copy(type = type, error = null) }

    /** "I'm at a saved place": tap again to go back to the live position. */
    fun choosePlace(id: String?) = _form.update { it.copy(placeId = if (it.placeId == id) null else id, error = null) }

    fun setLandmark(text: String) = _form.update { it.copy(landmark = text.take(200)) }

    /** Sends the report; [onSent] opens the active incident screen. */
    fun send(onSent: () -> Unit) {
        val f = _form.value
        val type = f.type ?: return
        if (f.sending) return
        val place = places.value.firstOrNull { it.id == f.placeId }
        val fix = (f.fix as? FixState.Found)?.fix
        _form.update { it.copy(sending = true, error = null) }
        viewModelScope.launch {
            val outcome = c.outbox.send(ReportDraft(type, f.role, f.landmark, place), fix)
            val error = when (outcome) {
                is SendOutcome.Sent, is SendOutcome.Queued -> null
                SendOutcome.NoPosition -> ReportError.NO_POSITION
                is SendOutcome.Rejected -> if (outcome.code == "not_paired" || outcome.code == "auth") ReportError.NOT_PAIRED else ReportError.REJECTED
            }
            _form.update { it.copy(sending = false, error = error) }
            if (error == null) onSent()
        }
    }

    // active incident ----------------------------------------------------------------------
    /** Every 15 s while the screen shows: a waiting alert is tried again, then its state read. */
    fun refreshIncident() {
        viewModelScope.launch {
            if (active.value?.delivered == false) c.outbox.flush()
            c.tracker.refresh()
        }
    }

    /** "I'm safe": responders keep a sent alert; one still waiting is not sent any more. */
    fun endIncident() {
        active.value?.let { incident ->
            if (!incident.delivered) c.appScope.launch { c.outbox.cancel(incident.reportId) }
        }
        c.tracker.end()
    }

    fun sharePosition(on: Boolean) = c.tracker.share(on)

    // saved places ------------------------------------------------------------------------
    fun editPlace(existing: SavedPlace?) {
        _place.value = if (existing == null) {
            PlaceForm()
        } else {
            PlaceForm(existing.id, existing.label, existing.note, FixState.Found(existing.asFix(System.currentTimeMillis())))
        }
        if (existing == null) locateForPlace()
    }

    /** "I'm there now": the place takes the current position. */
    fun locateForPlace() {
        if (!c.locator.hasPermission()) {
            _place.update { it.copy(fix = FixState.NoPermission) }
            return
        }
        locating?.cancel()
        _place.update { it.copy(fix = FixState.Locating) }
        locating = viewModelScope.launch {
            val fix = c.locator.currentFix(FIX_TIMEOUT_MS)
            _place.update { it.copy(fix = if (fix != null) FixState.Found(fix) else FixState.Unavailable) }
        }
    }

    fun setPlaceLabel(text: String) = _place.update { it.copy(label = text.take(40)) }

    fun setPlaceNote(text: String) = _place.update { it.copy(note = text.take(200)) }

    fun savePlace(onSaved: () -> Unit) {
        val p = _place.value
        val fix = (p.fix as? FixState.Found)?.fix ?: return
        if (p.label.isBlank() || p.saving) return
        _place.update { it.copy(saving = true) }
        viewModelScope.launch {
            c.places.save(
                SavedPlace(
                    id = p.id ?: UUID.randomUUID().toString(),
                    label = p.label.trim(),
                    lat = fix.lat,
                    lon = fix.lon,
                    accuracyM = fix.accuracyM,
                    note = p.note.trim(),
                ),
            )
            _place.update { it.copy(saving = false) }
            onSaved()
        }
    }

    fun deletePlace(id: String) {
        viewModelScope.launch { c.places.delete(id) }
        _form.update { if (it.placeId == id) it.copy(placeId = null) else it }
    }

    private companion object {
        const val FIX_TIMEOUT_MS = 20_000L
    }
}
