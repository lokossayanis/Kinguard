package io.github.lokossayanis.kinguard.emergency

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow

/*
 * The seam between the emergency screens (#69, Victor) and the logic (#71, Raoul).
 * AppContainer wires one implementation of each. The ones in emergency/interim/ are simple
 * stand-ins so the app can be demoed today; #71 replaces them (Fused Location Provider,
 * Room, WorkManager queue, foreground service) without touching the screens.
 */

/** Reads the position when an alert is sent. Never continuous tracking. */
interface Locator {
    /** Whether ACCESS_FINE_LOCATION or ACCESS_COARSE_LOCATION is granted. */
    fun hasPermission(): Boolean

    /** Best fix within [timeoutMs], or null (no permission, location off, no fix in time). */
    suspend fun currentFix(timeoutMs: Long): Fix?
}

/** The person's saved places, on the phone only. */
interface SavedPlacesStore {
    val places: Flow<List<SavedPlace>>

    /** Creates or replaces the place with the same id. */
    suspend fun save(place: SavedPlace)

    suspend fun delete(id: String)
}

/** Sends a report; queues it when offline (`client_report_id` keeps retries idempotent). */
interface ReportSender {
    suspend fun send(draft: ReportDraft, fix: Fix?): SendOutcome
}

/** The incident this phone reported, while it is open. */
interface IncidentTracker {
    val active: StateFlow<ActiveIncident?>

    fun start(incident: ActiveIncident)

    /** Asks the server for the latest state and ETA; keeps the last known on failure. */
    suspend fun refresh()

    /** The person closes the screen ("I'm safe") or the incident is over. */
    fun end()
}
