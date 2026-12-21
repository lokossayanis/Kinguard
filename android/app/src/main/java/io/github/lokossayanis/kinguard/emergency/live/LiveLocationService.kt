package io.github.lokossayanis.kinguard.emergency.live

import android.annotation.SuppressLint
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.IBinder
import androidx.core.app.NotificationChannelCompat
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.ServiceCompat
import io.github.lokossayanis.kinguard.KinGuardApp
import io.github.lokossayanis.kinguard.R
import io.github.lokossayanis.kinguard.ui.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.mapNotNull
import kotlinx.coroutines.launch

/**
 * Keeps [PositionUpdates] alive while the phone is locked (#71): the person in need is being
 * carried to hospital, the ambulance still has to find them. Runs only during their own open
 * incident, started while the app is on screen (no ACCESS_BACKGROUND_LOCATION), with a
 * notification that says so and a button to stop it.
 *
 * Everything below runs on the main thread, so a start and an end never cross.
 */
class LiveLocationService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var updates: Job? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val container = (application as KinGuardApp).container
        if (intent?.action == ACTION_STOP) container.tracker.share(false)
        if (updates?.isActive == true) return START_NOT_STICKY
        val active = container.tracker.active
        if (active.value?.isSharing != true || !promote(active.value?.delivered == true)) {
            stopSelf()
            return START_NOT_STICKY
        }
        updates = scope.launch {
            // The notification must not say "sent" while the alert still waits for the network.
            val wording = launch {
                active.mapNotNull { it?.delivered }.distinctUntilChanged().drop(1).collect { promote(it) }
            }
            // Shared again before this one had ended: go on instead of leaving it to nobody.
            while (active.value?.isSharing == true) container.positionUpdates().run()
            wording.cancel()
            updates = null
            ServiceCompat.stopForeground(this@LiveLocationService, ServiceCompat.STOP_FOREGROUND_REMOVE)
            stopSelf()
        }
        // Killed by the system: the app starts it again when it is opened, never by itself.
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    /** False when Android refuses: permission removed, or the app has just left the screen. */
    @SuppressLint("InlinedApi") // ServiceCompat ignores the type before Android 10
    private fun promote(delivered: Boolean): Boolean = try {
        NotificationManagerCompat.from(this).createNotificationChannel(
            NotificationChannelCompat.Builder(CHANNEL, NotificationManagerCompat.IMPORTANCE_LOW)
                .setName(getString(R.string.live_channel))
                .build(),
        )
        ServiceCompat.startForeground(this, NOTIFICATION_ID, notification(delivered), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        true
    } catch (e: SecurityException) {
        false
    } catch (e: IllegalStateException) {
        false
    }

    private fun notification(delivered: Boolean) = NotificationCompat.Builder(this, CHANNEL)
        .setSmallIcon(R.drawable.ic_place)
        .setContentTitle(getString(R.string.live_title))
        .setContentText(getString(if (delivered) R.string.live_body else R.string.live_waiting))
        .setOnlyAlertOnce(true)
        .setCategory(NotificationCompat.CATEGORY_SERVICE)
        .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
        .setOngoing(true)
        .setContentIntent(
            PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE),
        )
        .addAction(
            0,
            getString(R.string.live_stop),
            PendingIntent.getService(
                this,
                0,
                Intent(this, LiveLocationService::class.java).setAction(ACTION_STOP),
                PendingIntent.FLAG_IMMUTABLE,
            ),
        )
        .build()

    companion object {
        private const val CHANNEL = "emergency"
        private const val NOTIFICATION_ID = 1
        private const val ACTION_STOP = "io.github.lokossayanis.kinguard.STOP_SHARING"

        /** Call from a visible screen only: Android refuses a location service otherwise. */
        fun start(context: Context) {
            try {
                context.startService(Intent(context, LiveLocationService::class.java))
            } catch (e: IllegalStateException) {
                // The app left the screen in between: started again when it comes back.
            }
        }
    }
}
