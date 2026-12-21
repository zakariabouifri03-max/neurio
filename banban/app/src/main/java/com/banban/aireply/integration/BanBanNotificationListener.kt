package com.banban.aireply.integration

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import com.banban.aireply.BanBanApplication
import com.banban.aireply.ai.Platform
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Detects new Instagram/Facebook comments from their notifications.
 *
 * This is an honest, permission-based detection path: it only works when the
 * user enables BanBan in Android's "Device & app notifications" settings AND
 * the social app posts a notification containing the comment text (which
 * Instagram/Facebook usually do for comments on your posts). It cannot read
 * comments that never surface as notifications — no Android mechanism can,
 * without the platform owner's API.
 */
class BanBanNotificationListener : NotificationListenerService() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val platform = when (sbn.packageName) {
            Platform.INSTAGRAM.packageName -> Platform.INSTAGRAM
            Platform.FACEBOOK.packageName, "com.facebook.lite" -> Platform.FACEBOOK
            else -> return
        }
        val extras = sbn.notification.extras
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val text = listOf(
            extras.getCharSequence(Notification.EXTRA_BIG_TEXT)?.toString(),
            extras.getCharSequence(Notification.EXTRA_TEXT)?.toString(),
            extras.getCharSequence(Notification.EXTRA_SUB_TEXT)?.toString()
        ).firstOrNull { !it.isNullOrBlank() } ?: return

        // Heuristic noise filter: skip pure "liked your photo" style notices.
        val lowered = text.lowercase()
        val noiseMarkers = listOf("liked", " أعجب", "علق", "commented on", "a commenté", "aimé")
        if (noiseMarkers.any { lowered.contains(it) } && !text.contains("?") && text.length < 40) {
            return
        }

        val app = applicationContext as? BanBanApplication ?: return
        scope.launch {
            runCatching {
                app.repository.processIncoming(
                    platform = platform,
                    author = title,
                    commentText = text,
                    source = "notification"
                )
            }
        }
    }
}
