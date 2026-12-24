package io.github.lokossayanis.kinguard.emergency.location

import android.annotation.SuppressLint
import android.content.Context
import android.os.SystemClock
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailabilityLight
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.Granularity
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import io.github.lokossayanis.kinguard.emergency.Fix
import io.github.lokossayanis.kinguard.emergency.Locator
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume

/**
 * One position from the Fused Location Provider (#71): GPS, Wi-Fi and cell towers together,
 * quicker than GPS alone between buildings. [platform] takes over on phones without Google
 * Play services, when the provider fails, or when it only knows the district.
 */
class FusedLocator(context: Context, private val platform: Locator) : Locator {
    private val appContext = context.applicationContext
    private val client by lazy { LocationServices.getFusedLocationProviderClient(appContext) }

    override fun hasPermission(): Boolean = appContext.canReadPosition()

    override suspend fun currentFix(timeoutMs: Long): Fix? {
        if (!hasPermission()) return null
        val startedAt = SystemClock.elapsedRealtime()
        val fused = if (hasPlayServices()) withTimeoutOrNull(timeoutMs) { ask(timeoutMs) } else null
        if (fused != null && (fused.accuracyM <= VAGUE_M || !appContext.canReadPrecisePosition())) return fused
        val left = (timeoutMs - (SystemClock.elapsedRealtime() - startedAt)).coerceAtLeast(0)
        // With no time left this still reads the last known position, if it is recent.
        return listOfNotNull(fused, platform.currentFix(left)).minByOrNull { it.accuracyM }
    }

    private fun hasPlayServices() =
        GoogleApiAvailabilityLight.getInstance().isGooglePlayServicesAvailable(appContext) == ConnectionResult.SUCCESS

    @SuppressLint("MissingPermission") // checked by currentFix() just above
    private suspend fun ask(timeoutMs: Long): Fix? = suspendCancellableCoroutine { cont ->
        val cancel = CancellationTokenSource()
        cont.invokeOnCancellation { cancel.cancel() }
        val request = CurrentLocationRequest.Builder()
            .setPriority(Priority.PRIORITY_HIGH_ACCURACY)
            .setGranularity(Granularity.GRANULARITY_PERMISSION_LEVEL)
            .setMaxUpdateAgeMillis(MAX_AGE_MS)
            .setDurationMillis(timeoutMs)
            .build()
        // Completes with null when location is off, with an error when Play services fail.
        client.getCurrentLocation(request, cancel.token).addOnCompleteListener { task ->
            val location = if (task.isSuccessful) task.result else null
            if (cont.isActive) cont.resume(location?.let { it.toFix(fusedSource(it.accuracyOrCoarse)) })
        }
    }

    private companion object {
        /** A position this recent is "now": no need to wake the GPS again. */
        const val MAX_AGE_MS = 10_000L

        /** Beyond this the screen asks for a landmark anyway (IMPRECISE_M): worth a GPS try. */
        const val VAGUE_M = 300f
    }
}
