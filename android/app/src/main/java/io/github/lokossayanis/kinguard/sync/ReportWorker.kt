package io.github.lokossayanis.kinguard.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import io.github.lokossayanis.kinguard.KinGuardApp
import io.github.lokossayanis.kinguard.emergency.ReportOutbox.FlushOutcome
import java.util.concurrent.TimeUnit

/**
 * Sends the waiting reports as soon as the phone is online, app closed or not (#71). Ends
 * when the queue is empty; a report older than 6 h leaves it, so this never runs for ever.
 */
class ReportWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result =
        when ((applicationContext as KinGuardApp).container.outbox.flush()) {
            FlushOutcome.EMPTY -> Result.success()
            FlushOutcome.RETRY_LATER -> Result.retry()
        }

    companion object {
        private const val UNIQUE_NAME = "kinguard-reports"

        fun schedule(context: Context, delaySeconds: Long) {
            val request = OneTimeWorkRequestBuilder<ReportWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setInitialDelay(delaySeconds, TimeUnit.SECONDS)
                // Linear: 15 s, 30 s, 45 s… Exponential would wait hours after a long outage.
                .setBackoffCriteria(BackoffPolicy.LINEAR, 15, TimeUnit.SECONDS)
                .build()
            // REPLACE: a new alert must not inherit the long wait of an older one. Cutting a
            // try short is harmless, the server knows the report by its client_report_id.
            WorkManager.getInstance(context).enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.REPLACE, request)
        }
    }
}
