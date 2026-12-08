package io.github.lokossayanis.kinguard.ui.screens

import androidx.annotation.DrawableRes
import androidx.annotation.StringRes
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.emergency.FixSource
import io.github.lokossayanis.kinguard.emergency.IncidentState
import io.github.lokossayanis.kinguard.emergency.IncidentType
import java.util.Locale
import kotlin.math.roundToInt

@StringRes
fun IncidentType.labelRes(): Int = when (this) {
    IncidentType.ROAD_CRASH -> R.string.type_road_crash
    IncidentType.CHILDBIRTH -> R.string.type_childbirth
    IncidentType.INJURY -> R.string.type_injury
    IncidentType.FIRE -> R.string.type_fire
    IncidentType.FLOOD -> R.string.type_flood
    IncidentType.OTHER -> R.string.type_other
}

@DrawableRes
fun IncidentType.iconRes(): Int = when (this) {
    IncidentType.ROAD_CRASH -> R.drawable.ic_type_road_crash
    IncidentType.CHILDBIRTH -> R.drawable.ic_type_childbirth
    IncidentType.INJURY -> R.drawable.ic_type_injury
    IncidentType.FIRE -> R.drawable.ic_type_fire
    IncidentType.FLOOD -> R.drawable.ic_type_flood
    IncidentType.OTHER -> R.drawable.ic_type_other
}

@StringRes
fun FixSource.labelRes(): Int = when (this) {
    FixSource.GPS -> R.string.source_gps
    FixSource.NETWORK -> R.string.source_network
    FixSource.SAVED_PLACE -> R.string.source_saved_place
    FixSource.MANUAL -> R.string.source_manual
}

@StringRes
fun IncidentState.messageRes(): Int = when (this) {
    IncidentState.REPORTED -> R.string.active_state_reported
    IncidentState.CONFIRMED -> R.string.active_state_confirmed
    IncidentState.ASSIGNED -> R.string.active_state_assigned
    IncidentState.EN_ROUTE -> R.string.active_state_en_route
    IncidentState.ARRIVED -> R.string.active_state_arrived
    IncidentState.CLOSED -> R.string.active_state_closed
    IncidentState.DISMISSED -> R.string.active_state_dismissed
}

/** Above this, the position is shown with a warning and a saved place is suggested. */
const val IMPRECISE_M = 300f

/** "10 m", "850 m", "1.4 km" (or "1,4 km" in French): what a person can act on. */
fun formatDistance(metres: Float, locale: Locale = Locale.getDefault()): String =
    if (metres < 1000) {
        "${((metres / 5).roundToInt() * 5).coerceAtLeast(1)} m"
    } else {
        String.format(locale, "%.1f km", metres / 1000)
    }

/** "9 min", "1 h 05": a rounded wait, never seconds. */
fun formatWait(seconds: Long): String {
    val m = ((seconds + 30) / 60).coerceAtLeast(1)
    return if (m < 60) "$m min" else "${m / 60} h ${(m % 60).toString().padStart(2, '0')}"
}
