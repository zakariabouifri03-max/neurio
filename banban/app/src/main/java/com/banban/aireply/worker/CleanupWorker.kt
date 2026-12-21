package com.banban.aireply.worker

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.banban.aireply.BanBanApplication
import java.util.concurrent.TimeUnit

/** Periodic housekeeping: prunes history older than 90 days. */
class CleanupWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val app = applicationContext as? BanBanApplication ?: return Result.failure()
        return runCatching {
            app.repository.pruneOlderThan(90)
            Result.success()
        }.getOrDefault(Result.retry())
    }

    companion object {
        fun schedule(context: Context) {
            val request = PeriodicWorkRequestBuilder<CleanupWorker>(1, TimeUnit.DAYS)
                .build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                "banban_cleanup",
                ExistingPeriodicWorkPolicy.KEEP,
                request
            )
        }
    }
}
