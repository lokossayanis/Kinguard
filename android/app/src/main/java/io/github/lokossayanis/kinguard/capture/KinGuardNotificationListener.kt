package io.github.lokossayanis.kinguard.capture

import android.provider.Telephony
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log
import io.github.lokossayanis.kinguard.BuildConfig
import io.github.lokossayanis.kinguard.KinGuardApp
import io.github.lokossayanis.kinguard.data.ItemRepository.FlushOutcome
import io.github.lokossayanis.kinguard.sync.UploadWorker
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

/**
 * Reads notifications of allow-listed messaging apps only (#35). Non-allow-listed packages are
 * rejected on the package name, before any content is read. Media, contacts and the user's
 * own messages are never read.
 */
class KinGuardNotificationListener : NotificationListenerService() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var defaultSmsPackage: String? = null

    override fun onListenerConnected() {
        super.onListenerConnected()
        defaultSmsPackage = Telephony.Sms.getDefaultSmsPackage(this)
        connected = true
    }

    override fun onListenerDisconnected() {
        connected = false
        super.onListenerDisconnected()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val app = MonitoredApp.resolve(sbn.packageName, defaultSmsPackage, packageName) ?: return
        // Read the notification on the binder thread (it can be recycled afterwards), work elsewhere.
        val snapshot = try {
            NotificationReader.snapshot(sbn)
        } catch (e: RuntimeException) {
            Log.w(TAG, "Unreadable notification from ${sbn.packageName}", e)
            return
        }
        val container = (application as KinGuardApp).container
        scope.launch {
            val settings = container.settings.current()
            if (settings.paused || !settings.isEnabled(app) || !container.credentials.isPaired()) return@launch

            var queued = 0
            for (message in MessageParser.parse(snapshot, app)) {
                val result = MessageFilter.apply(message)
                val kept = result.message ?: continue
                if (container.items.enqueue(kept)) queued++
            }
            if (BuildConfig.DEBUG) Log.d(TAG, "${app.id}: $queued new message(s) queued")
            if (queued == 0) return@launch

            // Fast path: send now. On failure, WorkManager retries when the network is back.
            if (container.items.flush() == FlushOutcome.RETRY_LATER) UploadWorker.schedule(this@KinGuardNotificationListener)
        }
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    companion object {
        private const val TAG = "KinGuardListener"

        /** True while Android has the listener bound (permission granted and service running). */
        @Volatile
        var connected: Boolean = false
            private set
    }
}
