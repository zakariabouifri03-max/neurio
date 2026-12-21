package com.banban.aireply.data.settings

import com.banban.aireply.ai.Personality
import com.banban.aireply.ai.ReplyLength
import com.banban.aireply.ai.ResponseLanguage

/** All user preferences in one immutable snapshot, backed by DataStore. */
data class AppSettings(
    // ---- AI personality ----
    val personality: Personality = Personality.FRIENDLY,
    val replyLength: ReplyLength = ReplyLength.SHORT,
    val responseLanguage: ResponseLanguage = ResponseLanguage.AUTO,
    val useEmoji: Boolean = true,
    val storeName: String = "",
    val productName: String = "",
    val priceInfo: String = "",
    val signature: String = "",

    // ---- Automatic reply behaviour ----
    val autoReplyEnabled: Boolean = true,
    /** When true, nothing is sent without the user's tap on Approve. */
    val manualApproval: Boolean = true,
    val delaySeconds: Int = 5,
    val dedupeWindowMinutes: Int = 60,
    val spamProtection: Boolean = true,
    val notifyOnNewComment: Boolean = true,
    val instagramEnabled: Boolean = true,
    val facebookEnabled: Boolean = true,

    // ---- Local profile (never leaves the device) ----
    val accountName: String = "",
    val accountHandle: String = "",
    val brandName: String = ""
) {
    fun isPlatformEnabled(platformCode: String): Boolean = when (platformCode) {
        "instagram" -> instagramEnabled
        "facebook" -> facebookEnabled
        else -> true
    }
}
