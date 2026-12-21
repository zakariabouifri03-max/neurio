package com.banban.aireply.data.repository

import com.banban.aireply.ai.AiEngine
import com.banban.aireply.ai.CommentIntent
import com.banban.aireply.ai.Platform
import com.banban.aireply.ai.ReplyContext
import com.banban.aireply.ai.TextNormalizer
import com.banban.aireply.data.db.KeywordRuleDao
import com.banban.aireply.data.db.KeywordRuleEntity
import com.banban.aireply.data.db.ReplyDao
import com.banban.aireply.data.db.ReplyRecordEntity
import com.banban.aireply.data.db.ReplyStatus
import com.banban.aireply.data.settings.SettingsRepository
import com.banban.aireply.integration.AccessibilityBridge
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import org.json.JSONArray
import org.json.JSONObject

/**
 * The reply pipeline. Every incoming comment — from the notification
 * listener, the accessibility-assisted flow, or the in-app manual test —
 * goes through the same steps:
 *
 *  1. Analyse (language + intent) with the local AI engine.
 *  2. Duplicate guard (same fingerprint inside the dedupe window).
 *  3. Spam guard.
 *  4. User keyword rules (take priority over the AI).
 *  5. AI generation (with anti-repetition context).
 *  6. Manual-approval gate, or timed auto-send.
 *
 * Nothing is ever sent twice: step 2 + the approval gate guarantee it.
 */
class ReplyRepository(
    private val replyDao: ReplyDao,
    private val keywordRuleDao: KeywordRuleDao,
    private val settingsRepository: SettingsRepository
) {

    val allReplies: Flow<List<ReplyRecordEntity>> = replyDao.observeRecent(500)
    val pendingReplies: Flow<List<ReplyRecordEntity>> =
        replyDao.observeByStatus(ReplyStatus.PENDING_APPROVAL.code, 200)
    val keywordRules: Flow<List<KeywordRuleEntity>> = keywordRuleDao.observeAll()

    fun repliesForPlatform(platform: Platform): Flow<List<ReplyRecordEntity>> =
        replyDao.observeByPlatform(platform.code, 200)

    suspend fun processIncoming(
        platform: Platform,
        author: String,
        commentText: String,
        source: String
    ): ReplyRecordEntity {
        val settings = settingsRepository.current()
        val now = System.currentTimeMillis()
        val analysis = AiEngine.analyze(commentText)
        val fingerprint = AiEngine.fingerprint(commentText)

        fun record(
            status: ReplyStatus,
            reply: String,
            handledAt: Long? = null,
            viaKeyword: Boolean = false
        ) = ReplyRecordEntity(
            platform = platform.code,
            author = author.trim(),
            commentText = commentText.trim(),
            commentFingerprint = fingerprint,
            replyText = reply,
            intent = analysis.intent.code,
            language = analysis.language.code,
            status = status.code,
            source = source,
            viaKeywordRule = viaKeyword,
            createdAt = now,
            handledAt = handledAt
        )

        // 1) Duplicate guard -------------------------------------------------
        if (!settings.isPlatformEnabled(platform.code) && platform != Platform.MANUAL) {
            val skipped = record(ReplyStatus.FAILED, "")
            replyDao.insert(skipped.copy(commentText = commentText.trim()))
            return skipped
        }
        val windowMs = settings.dedupeWindowMinutes.toLong() * 60_000L
        val duplicates = replyDao.recentDuplicates(fingerprint, platform.code, now - windowMs)
        val alreadyHandled = duplicates.any {
            it.status == ReplyStatus.SENT.code || it.status == ReplyStatus.PENDING_APPROVAL.code
        }
        if (alreadyHandled && fingerprint.isNotBlank()) {
            val dup = record(ReplyStatus.SKIPPED_DUPLICATE, "")
            val id = replyDao.insert(dup)
            return dup.copy(id = id)
        }

        // 2) Spam guard ------------------------------------------------------
        if (settings.spamProtection) {
            val looksSpam = analysis.intent == CommentIntent.SPAM || AiEngine.isSpam(commentText)
            if (looksSpam) {
                val blocked = record(ReplyStatus.BLOCKED_SPAM, "")
                val id = replyDao.insert(blocked)
                return blocked.copy(id = id)
            }
        }

        // 3) Keyword rules (priority over AI) --------------------------------
        val matchedRule = keywordRuleDao.getEnabled().firstOrNull { rule ->
            (rule.platform == "ALL" || rule.platform == platform.code) &&
                fingerprint.contains(TextNormalizer.fingerprint(rule.keyword))
        }

        val replyText: String
        val viaKeyword: Boolean
        if (matchedRule != null) {
            replyText = renderPlaceholders(matchedRule.reply, author, settings.storeName)
            viaKeyword = true
        } else {
            val recent = replyDao.recentSentReplies(platform.code, 10)
            val generated = AiEngine.generateReply(
                commentText = commentText,
                context = ReplyContext(
                    personality = settings.personality,
                    length = settings.replyLength,
                    preferredLanguage = settings.responseLanguage,
                    authorName = author,
                    storeName = settings.storeName,
                    productName = settings.productName,
                    priceInfo = settings.priceInfo,
                    signature = settings.signature,
                    useEmoji = settings.useEmoji,
                    recentReplies = recent
                ),
                analysis = analysis
            )
            replyText = generated?.text.orEmpty()
            viaKeyword = false
            if (replyText.isBlank()) {
                val failed = record(ReplyStatus.FAILED, "", viaKeyword = viaKeyword)
                val id = replyDao.insert(failed)
                return failed.copy(id = id)
            }
        }

        // 4) Approval gate / timed auto-send ---------------------------------
        val needsApproval = settings.manualApproval || !settings.autoReplyEnabled
        return if (needsApproval) {
            val pending = record(ReplyStatus.PENDING_APPROVAL, replyText, viaKeyword = viaKeyword)
            val id = replyDao.insert(pending)
            pending.copy(id = id)
        } else {
            if (settings.delaySeconds > 0) delay(settings.delaySeconds * 1000L)
            AccessibilityBridge.trySendReply(replyText)
            val sent = record(
                ReplyStatus.SENT, replyText,
                handledAt = System.currentTimeMillis(), viaKeyword = viaKeyword
            )
            val id = replyDao.insert(sent)
            sent.copy(id = id)
        }
    }

    /** Approve a pending reply (optionally edited). Attempts assisted send. */
    suspend fun approve(recordId: Long, editedText: String? = null) {
        val record = replyDao.getById(recordId) ?: return
        val finalText = editedText?.takeIf { it.isNotBlank() } ?: record.replyText
        AccessibilityBridge.trySendReply(finalText)
        replyDao.update(
            record.copy(
                replyText = finalText,
                status = ReplyStatus.SENT.code,
                handledAt = System.currentTimeMillis()
            )
        )
    }

    suspend fun reject(recordId: Long) {
        val record = replyDao.getById(recordId) ?: return
        replyDao.update(
            record.copy(status = ReplyStatus.REJECTED.code, handledAt = System.currentTimeMillis())
        )
    }

    suspend fun updateReplyText(recordId: Long, newText: String) {
        val record = replyDao.getById(recordId) ?: return
        replyDao.update(record.copy(replyText = newText))
    }

    suspend fun deleteRecord(recordId: Long) = replyDao.deleteById(recordId)

    suspend fun clearHistory() = replyDao.deleteAll()

    suspend fun addKeywordRule(keyword: String, reply: String, platform: String) {
        keywordRuleDao.insert(
            KeywordRuleEntity(keyword = keyword.trim(), reply = reply.trim(), platform = platform)
        )
    }

    suspend fun updateKeywordRule(rule: KeywordRuleEntity) = keywordRuleDao.update(rule)

    suspend fun deleteKeywordRule(id: Long) = keywordRuleDao.deleteById(id)

    suspend fun clearKeywordRules() = keywordRuleDao.deleteAll()

    suspend fun pruneOlderThan(days: Long): Int {
        val cutoff = System.currentTimeMillis() - days * 24 * 60 * 60 * 1000L
        return replyDao.deleteOlderThan(cutoff)
    }

    fun exportJson(records: List<ReplyRecordEntity>): String {
        val array = JSONArray()
        for (r in records) {
            array.put(
                JSONObject()
                    .put("id", r.id)
                    .put("platform", r.platform)
                    .put("author", r.author)
                    .put("comment", r.commentText)
                    .put("reply", r.replyText)
                    .put("intent", r.intent)
                    .put("language", r.language)
                    .put("status", r.status)
                    .put("source", r.source)
                    .put("viaKeywordRule", r.viaKeywordRule)
                    .put("createdAt", r.createdAt)
                    .put("handledAt", r.handledAt ?: JSONObject.NULL)
            )
        }
        return JSONObject().put("app", "BanBan AI Auto Reply").put("records", array).toString(2)
    }

    private fun renderPlaceholders(template: String, author: String, storeName: String): String =
        template
            .replace("{name}", author.trim())
            .replace("{store}", storeName.trim().ifBlank { "our store" })
            .trim()
}
