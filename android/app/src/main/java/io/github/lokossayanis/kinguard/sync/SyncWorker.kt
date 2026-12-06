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
import io.github.lokossayanis.kinguard.data.SettingsSync.FlushOutcome
import java.util.concurrent.TimeUnit

/**
 * Retry path when the phone could not reach the backend right away: runs once the phone is
 * online, with exponential backoff.
 */
class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val container = (applicationContext as KinGuardApp).container
        return when (container.sync.flush()) {
            FlushOutcome.DONE, FlushOutcome.NOT_PAIRED, FlushOutcome.AUTH_LOST -> Result.success()
            FlushOutcome.RETRY_LATER -> if (runAttemptCount < MAX_ATTEMPTS) Result.retry() else Result.failure()
        }
    }

    companion object {
        private const val UNIQUE_NAME = "kinguard-sync"
        private const val MAX_ATTEMPTS = 20

        fun schedule(context: Context) {
            val request = OneTimeWorkRequestBuilder<SyncWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .build()
            // KEEP: a worker already waiting sends the latest settings anyway.
            WorkManager.getInstance(context).enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.KEEP, request)
        }
    }
}
