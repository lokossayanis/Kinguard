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
import io.github.lokossayanis.kinguard.data.ItemRepository.FlushOutcome
import java.util.concurrent.TimeUnit

/**
 * Sends the offline queue when the phone is online. The notification listener first tries to
 * send right away (fast path, a few seconds); this worker is the retry path when that fails.
 */
class UploadWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val container = (applicationContext as KinGuardApp).container
        return when (container.items.flush()) {
            FlushOutcome.DONE, FlushOutcome.NOT_PAIRED, FlushOutcome.AUTH_LOST -> Result.success()
            FlushOutcome.RETRY_LATER -> if (runAttemptCount < MAX_ATTEMPTS) Result.retry() else Result.failure()
        }
    }

    companion object {
        private const val UNIQUE_NAME = "kinguard-upload"
        private const val MAX_ATTEMPTS = 20

        fun schedule(context: Context) {
            val request = OneTimeWorkRequestBuilder<UploadWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .build()
            // KEEP: a worker already waiting will send everything in the queue, new items included.
            WorkManager.getInstance(context).enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.KEEP, request)
        }
    }
}
