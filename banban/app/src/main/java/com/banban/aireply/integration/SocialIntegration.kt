package com.banban.aireply.integration

import android.content.Context
import android.content.Intent
import android.provider.Settings
import com.banban.aireply.ai.Platform

/**
 * Integration architecture.
 *
 * BanBan deliberately keeps the AI engine independent from social-media
 * access. Three integration paths exist, in descending order of reliability:
 *
 *  1. [NotificationListenerIntegration] — Android's NotificationListenerService.
 *     Reliable for *detecting* new comments when the user grants access and
 *     the social app posts content-rich notifications. This is the primary
 *     detection path and requires explicit user permission.
 *
 *  2. [AccessibilityIntegration] — user-authorized AccessibilityService that
 *     can inspect the visible Instagram/Facebook UI and assist with typing +
 *     tapping "send". Best-effort by nature: layouts change without notice,
 *     so it is used for assisted sending (with manual approval), never as a
 *     promise of background automation.
 *
 *  3. [MetaOfficialIntegration] — the correct long-term path: the official
 *     Meta Graph API. It requires creating a Meta app, permissions review
 *     (App Review) and a business verification, so it cannot ship without
 *     the creator's own Meta credentials. The interface is ready for it.
 *
 * Anything beyond this (scraping, unofficial clients, credential embedding)
 * would violate Meta's Terms of Service and Android policies, so BanBan does
 * not do it.
 */
interface SocialIntegration {
    val platform: Platform
    /** True when the user has granted everything this path needs. */
    fun isConnected(context: Context): Boolean
}

object NotificationListenerIntegration : SocialIntegration {
    override val platform: Platform = Platform.INSTAGRAM

    fun isEnabled(context: Context): Boolean =
        IntegrationManager.isNotificationListenerEnabled(context)

    override fun isConnected(context: Context): Boolean = isEnabled(context)
}

object AccessibilityIntegration : SocialIntegration {
    override val platform: Platform = Platform.INSTAGRAM

    fun isEnabled(context: Context): Boolean =
        IntegrationManager.isAccessibilityServiceEnabled(context)

    override fun isConnected(context: Context): Boolean = isEnabled(context)
}

/**
 * Future official integration stub. Intentionally NOT implemented: connecting
 * Instagram/Facebook through the Graph API needs the creator's own Meta app
 * credentials + App Review approval, which cannot be bundled into this app.
 * When those exist, implement [SocialIntegration] here and feed comments into
 * ReplyRepository.processIncoming(...) — the AI engine needs no changes.
 */
class MetaOfficialIntegration(override val platform: Platform) : SocialIntegration {

    override fun isConnected(context: Context): Boolean = false

    fun notImplementedReason(): String =
        "Meta Graph API requires your own Meta app credentials and App Review. " +
            "Use the notification/accessibility paths meanwhile."
}

object IntegrationManager {

    private const val ACCESSIBILITY_SERVICE_ID_SUFFIX = "BanBanAccessibilityService"

    fun isAccessibilityServiceEnabled(context: Context): Boolean {
        val enabled = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false
        return enabled.contains(context.packageName) &&
            enabled.contains(ACCESSIBILITY_SERVICE_ID_SUFFIX)
    }

    fun isNotificationListenerEnabled(context: Context): Boolean {
        val enabled = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_NOTIFICATION_LISTENERS
        ) ?: return false
        return enabled.contains(context.packageName)
    }

    fun openAccessibilitySettings(context: Context) {
        runCatching {
            context.startActivity(
                Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            )
        }
    }

    fun openNotificationListenerSettings(context: Context) {
        runCatching {
            context.startActivity(
                Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            )
        }
    }

    fun isAppInstalled(context: Context, packageName: String): Boolean {
        if (packageName.isBlank()) return false
        return runCatching {
            context.packageManager.getPackageInfo(packageName, 0)
            true
        }.getOrDefault(false)
    }

    fun launchApp(context: Context, packageName: String): Boolean {
        val intent = context.packageManager.getLaunchIntentForPackage(packageName)
            ?: return false
        return runCatching {
            context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            true
        }.getOrDefault(false)
    }
}

/** Bridge used by the repository to attempt an accessibility-assisted send. */
object AccessibilityBridge {

    @Volatile
    var lastVisibleTexts: List<String> = emptyList()
        private set

    fun onVisibleTexts(texts: List<String>) {
        lastVisibleTexts = texts
    }

    /**
     * Best-effort: finds the visible comment EditText in the currently open
     * Instagram/Facebook window, types [replyText], and taps send when a
     * clearly-labelled send/post button exists. Returns false when the
     * service is off or the UI does not match — the reply still lives in
     * History so the user can paste it manually.
     */
    fun trySendReply(replyText: String): Boolean {
        val service = BanBanAccessibilityService.instance ?: return false
        return service.trySendReply(replyText)
    }
}
