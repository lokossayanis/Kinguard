package io.github.lokossayanis.kinguard.emergency

/**
 * What the emergency screens (#69) work with. Wire names match docs/api/incidents-api.md.
 * Position capture, saved-place storage and the offline queue are #71 (Raoul): the screens
 * only see the interfaces in Contracts.kt.
 */
enum class IncidentType(val wire: String) {
    ROAD_CRASH("road_crash"),
    CHILDBIRTH("childbirth"),
    INJURY("injury"),
    FIRE("fire"),
    FLOOD("flood"),
    OTHER("other"),
}

enum class ReporterRole(val wire: String) {
    /** "I'm a witness": someone else needs help. */
    WITNESS("witness"),

    /** SOS: the person holding the phone needs help. */
    VICTIM("victim"),
}

enum class FixSource(val wire: String) { GPS("gps"), NETWORK("network"), SAVED_PLACE("saved_place"), MANUAL("manual") }

/** One position, modelled on AML: where, how precise, from what, and when. */
data class Fix(
    val lat: Double,
    val lon: Double,
    val accuracyM: Float,
    val source: FixSource,
    /** Epoch milliseconds of the fix itself, not of when it was read. */
    val fixedAtMs: Long,
)

/**
 * A place the person chose and named ("Home", "Work", "Chosen maternity"). Stays on the
 * phone; leaves it only inside a report, as a label and its coordinates.
 */
data class SavedPlace(
    val id: String,
    val label: String,
    val lat: Double,
    val lon: Double,
    val accuracyM: Float,
    /** Directions a responder needs: "blue gate behind the church". Sent as the landmark. */
    val note: String = "",
) {
    fun asFix(nowMs: Long): Fix = Fix(lat, lon, accuracyM, FixSource.SAVED_PLACE, nowMs)
}

/** What the person filled in before sending. */
data class ReportDraft(
    val type: IncidentType,
    val role: ReporterRole,
    val landmark: String,
    /** Set when the person tapped "I'm at a saved place": its position replaces the GPS. */
    val savedPlace: SavedPlace?,
)

enum class IncidentState(val wire: String) {
    REPORTED("reported"),
    CONFIRMED("confirmed"),
    ASSIGNED("assigned"),
    EN_ROUTE("en_route"),
    ARRIVED("arrived"),
    CLOSED("closed"),
    DISMISSED("dismissed"),
    ;

    val isOpen: Boolean get() = this != CLOSED && this != DISMISSED

    companion object {
        /** A state this app does not know yet reads as "reported", never as a crash. */
        fun fromWire(value: String?): IncidentState = entries.firstOrNull { it.wire == value } ?: REPORTED
    }
}

/** The incident this phone reported, as the active incident screen shows it. */
data class ActiveIncident(
    val incidentId: String?,
    val type: IncidentType,
    val role: ReporterRole,
    val state: IncidentState,
    val confirmations: Int,
    val unitName: String?,
    /** Estimated arrival of responders, epoch ms; null when unknown. */
    val etaMs: Long?,
    val sentAtMs: Long,
    /** False while the report waits in the offline queue. */
    val delivered: Boolean,
)

sealed interface SendOutcome {
    data class Sent(val incident: ActiveIncident) : SendOutcome

    /** No network: kept and retried by the queue; the screen says so. */
    data class Queued(val incident: ActiveIncident) : SendOutcome

    /** No position at all (no fix, no saved place): nothing was sent. */
    data object NoPosition : SendOutcome

    /** The server refused it (bad payload, revoked phone). Not retried. */
    data class Rejected(val code: String?) : SendOutcome
}
