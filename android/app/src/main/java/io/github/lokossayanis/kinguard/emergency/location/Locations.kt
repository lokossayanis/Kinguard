package io.github.lokossayanis.kinguard.emergency.location

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import androidx.core.content.ContextCompat
import io.github.lokossayanis.kinguard.emergency.Fix
import io.github.lokossayanis.kinguard.emergency.FixSource

internal fun Context.canReadPosition(): Boolean =
    granted(Manifest.permission.ACCESS_FINE_LOCATION) || granted(Manifest.permission.ACCESS_COARSE_LOCATION)

internal fun Context.canReadPrecisePosition(): Boolean = granted(Manifest.permission.ACCESS_FINE_LOCATION)

private fun Context.granted(permission: String) =
    ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED

internal val Location.accuracyOrCoarse: Float
    get() = if (hasAccuracy()) accuracy.coerceAtLeast(1f) else UNKNOWN_ACCURACY_M

internal fun Location.toFix(source: FixSource): Fix = Fix(latitude, longitude, accuracyOrCoarse, source, fixedAtMs = time)

/**
 * The fused provider does not say what a position comes from. Within 50 m it is as good as
 * GPS for the crew that goes there; beyond, it comes from cell towers or a far Wi-Fi.
 */
internal fun fusedSource(accuracyM: Float): FixSource = if (accuracyM <= GOOD_ENOUGH_M) FixSource.GPS else FixSource.NETWORK

/** A fix this precise ends the search at once. */
internal const val GOOD_ENOUGH_M = 50f

/** A fix without accuracy is treated as coarse, never as precise. */
private const val UNKNOWN_ACCURACY_M = 1000f
