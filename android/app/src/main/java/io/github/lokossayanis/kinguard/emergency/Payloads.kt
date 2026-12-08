package io.github.lokossayanis.kinguard.emergency

import io.github.lokossayanis.kinguard.data.api.PositionPayload
import io.github.lokossayanis.kinguard.data.api.ReportPayload
import java.time.Instant

/** Server limits (backend/app/incidents/schemas.py). */
const val LANDMARK_MAX = 200
const val SAVED_PLACE_LABEL_MAX = 40

/**
 * The `POST /reports` body for a draft. At a saved place, its position replaces the GPS and
 * its note stands in for an empty landmark: "blue gate behind the church" is what a
 * dispatcher asks for. Pure: unit-tested.
 */
fun buildReportPayload(draft: ReportDraft, fix: Fix, clientReportId: String): ReportPayload {
    val place = draft.savedPlace
    val position = place?.asFix(fix.fixedAtMs) ?: fix
    val landmark = draft.landmark.trim().ifEmpty { place?.note?.trim().orEmpty() }
    return ReportPayload(
        type = draft.type.wire,
        position = PositionPayload(
            lat = position.lat,
            lon = position.lon,
            accuracyM = position.accuracyM.coerceIn(1f, 100_000f),
            source = position.source.wire,
            fixedAt = Instant.ofEpochMilli(position.fixedAtMs).toString(),
        ),
        landmark = landmark.take(LANDMARK_MAX).ifEmpty { null },
        savedPlace = place?.label?.trim()?.take(SAVED_PLACE_LABEL_MAX)?.ifEmpty { null },
        role = draft.role.wire,
        clientReportId = clientReportId,
    )
}

private val INCIDENT_ID = Regex("^inc_[0-9a-f]{16}$")

/** Ids from the server go into a URL path: only the expected shape is used. */
fun isIncidentId(value: String?): Boolean = value != null && INCIDENT_ID.matches(value)
