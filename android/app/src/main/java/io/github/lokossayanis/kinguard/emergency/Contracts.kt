package io.github.lokossayanis.kinguard.emergency

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow

/*
 * The seam between the emergency screens (#69) and the logic (#71). AppContainer wires one
 * implementation of each.
 */

/** Reads one position when asked. Never continuous tracking. */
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

/** The incident this phone reported, while it is open. Survives the end of the process. */
interface IncidentTracker {
    val active: StateFlow<ActiveIncident?>

    fun start(incident: ActiveIncident)

    /** Changes the incident of this report; nothing if the person closed it meanwhile. */
    suspend fun update(reportId: String, change: (ActiveIncident) -> ActiveIncident)

    /** Whether the position is sent to responders while the incident is open. */
    fun share(on: Boolean)

    /** Asks the server for the latest state and ETA; keeps the last known on failure. */
    suspend fun refresh()

    /** The person closes the screen ("I'm safe") or the incident is over. */
    fun end()

    /** The phone is no longer paired: what was kept on disk goes too. */
    suspend fun forget()
}

/** Reports waiting for the network, on disk. */
interface ReportQueue {
    suspend fun put(report: QueuedReport)

    /** Most recent first. */
    suspend fun all(): List<QueuedReport>

    suspend fun remove(id: String)

    suspend fun clear()
}

/** One slot on disk for the incident in progress. */
interface IncidentMemory {
    suspend fun load(): ActiveIncident?

    suspend fun save(incident: ActiveIncident?)
}

/**
 * Storage must never stand between a person and help: a full disk or a broken file reads as
 * "nothing stored" (null) and the alert goes on.
 */
internal inline fun <T> storage(block: () -> T): T? = try {
    block()
} catch (e: CancellationException) {
    throw e
} catch (e: Exception) {
    null
}
