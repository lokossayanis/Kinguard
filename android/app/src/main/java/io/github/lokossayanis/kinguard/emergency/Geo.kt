package io.github.lokossayanis.kinguard.emergency

import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** Great-circle distance in metres. */
fun distanceM(a: Fix, b: Fix): Double {
    val dLat = Math.toRadians(b.lat - a.lat)
    val dLon = Math.toRadians(b.lon - a.lon)
    val h = sin(dLat / 2).let { it * it } +
        cos(Math.toRadians(a.lat)) * cos(Math.toRadians(b.lat)) * sin(dLon / 2).let { it * it }
    return 2 * EARTH_RADIUS_M * asin(sqrt(h.coerceIn(0.0, 1.0)))
}

/**
 * Whether [next] tells responders something [known] did not: the person moved out of the
 * circle of doubt, or the position is clearly more precise. Someone who lies still indoors
 * must not see a good position replaced by a vague one, nor the battery spent on repeats.
 */
fun tellsMore(known: Fix?, next: Fix): Boolean = when {
    known == null -> true
    next.fixedAtMs <= known.fixedAtMs -> false
    next.accuracyM <= known.accuracyM * CLEARLY_BETTER -> true
    else -> distanceM(known, next) > maxOf(next.accuracyM, MIN_MOVE_M)
}

private const val EARTH_RADIUS_M = 6_371_000.0
private const val CLEARLY_BETTER = 0.7f
private const val MIN_MOVE_M = 15f
