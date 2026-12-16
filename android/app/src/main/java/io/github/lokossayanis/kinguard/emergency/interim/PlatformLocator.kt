package io.github.lokossayanis.kinguard.emergency.interim

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.os.CancellationSignal
import android.os.SystemClock
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import io.github.lokossayanis.kinguard.emergency.Fix
import io.github.lokossayanis.kinguard.emergency.FixSource
import io.github.lokossayanis.kinguard.emergency.Locator
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.cancelChildren
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.joinAll
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import java.util.concurrent.ConcurrentLinkedQueue
import kotlin.coroutines.resume

/**
 * INTERIM until #71 (Raoul) brings the Fused Location Provider. One-shot fix from the
 * platform LocationManager, GPS and network asked in parallel, the most precise kept.
 * Read only when the person sends an alert: never in the background.
 */
class PlatformLocator(context: Context) : Locator {
    private val appContext = context.applicationContext
    private val manager = appContext.getSystemService(LocationManager::class.java)

    override fun hasPermission(): Boolean =
        granted(Manifest.permission.ACCESS_FINE_LOCATION) || granted(Manifest.permission.ACCESS_COARSE_LOCATION)

    private fun granted(permission: String) =
        ContextCompat.checkSelfPermission(appContext, permission) == PackageManager.PERMISSION_GRANTED

    @SuppressLint("MissingPermission") // checked by hasPermission() just above every read
    override suspend fun currentFix(timeoutMs: Long): Fix? {
        if (!hasPermission() || manager == null) return null
        val providers = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .filter { runCatching { manager.isProviderEnabled(it) }.getOrDefault(false) }
        // Each fix is kept as it arrives: a provider that never answers (no network location
        // on many phones) must not throw away the GPS fix already received.
        val fresh = ConcurrentLinkedQueue<Location>()
        coroutineScope {
            val enough = CompletableDeferred<Unit>()
            val asks = providers.map { p ->
                launch {
                    oneShot(p)?.let {
                        fresh.add(it)
                        if (it.hasAccuracy() && it.accuracy <= GOOD_ENOUGH_M) enough.complete(Unit)
                    }
                }
            }
            launch {
                asks.joinAll()
                enough.complete(Unit)
            }
            withTimeoutOrNull(timeoutMs) { enough.await() }
            coroutineContext.cancelChildren()
        }
        // Nothing fresh in time: a recent last-known fix (under 2 min) beats no position.
        val candidates = fresh.toList().ifEmpty {
            providers.mapNotNull { runCatching { manager.getLastKnownLocation(it) }.getOrNull() }
                .filter { ageMs(it) < LAST_KNOWN_MAX_AGE_MS }
        }
        return candidates.minByOrNull { if (it.hasAccuracy()) it.accuracy else Float.MAX_VALUE }?.toFix()
    }

    @SuppressLint("MissingPermission")
    private suspend fun oneShot(provider: String): Location? = suspendCancellableCoroutine { cont ->
        val signal = CancellationSignal()
        cont.invokeOnCancellation { signal.cancel() }
        LocationManagerCompat.getCurrentLocation(manager!!, provider, signal, ContextCompat.getMainExecutor(appContext)) { location ->
            if (cont.isActive) cont.resume(location)
        }
    }

    private fun ageMs(location: Location): Long =
        (SystemClock.elapsedRealtimeNanos() - location.elapsedRealtimeNanos) / 1_000_000

    private fun Location.toFix(): Fix = Fix(
        lat = latitude,
        lon = longitude,
        accuracyM = if (hasAccuracy()) accuracy.coerceAtLeast(1f) else UNKNOWN_ACCURACY_M,
        source = if (provider == LocationManager.GPS_PROVIDER) FixSource.GPS else FixSource.NETWORK,
        fixedAtMs = time,
    )

    private companion object {
        const val LAST_KNOWN_MAX_AGE_MS = 120_000L
        /** A fix this precise ends the search at once: no need to wait for the other provider. */
        const val GOOD_ENOUGH_M = 50f
        /** A fix without accuracy is treated as coarse, never as precise. */
        const val UNKNOWN_ACCURACY_M = 1000f
    }
}
