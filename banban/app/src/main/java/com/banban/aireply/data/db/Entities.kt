package com.banban.aireply.data.db

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

enum class ReplyStatus(val code: String) {
    PENDING_APPROVAL("pending"),
    SENT("sent"),
    REJECTED("rejected"),
    BLOCKED_SPAM("spam"),
    SKIPPED_DUPLICATE("duplicate"),
    FAILED("failed");

    companion object {
        fun fromCode(code: String?): ReplyStatus =
            entries.firstOrNull { it.code == code } ?: FAILED
    }
}

/**
 * One processed comment. Every detection path (notification listener,
 * accessibility-assisted flow, manual paste / quick test) ends up here, which
 * is what makes History, Analytics and duplicate-protection possible.
 */
@Entity(
    tableName = "replies",
    indices = [Index(value = ["commentFingerprint"]), Index(value = ["createdAt"])]
)
data class ReplyRecordEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val platform: String,
    val author: String,
    val commentText: String,
    val commentFingerprint: String,
    val replyText: String,
    val intent: String,
    val language: String,
    val status: String,
    /** notification | accessibility | manual | keyword */
    val source: String,
    val viaKeywordRule: Boolean = false,
    val createdAt: Long = System.currentTimeMillis(),
    val handledAt: Long? = null
)

/** User-defined keyword -> fixed reply rules. Checked before the AI engine. */
@Entity(tableName = "keyword_rules")
data class KeywordRuleEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val keyword: String,
    val reply: String,
    /** Platform code, or "ALL". */
    val platform: String = "ALL",
    val enabled: Boolean = true,
    val createdAt: Long = System.currentTimeMillis()
)
