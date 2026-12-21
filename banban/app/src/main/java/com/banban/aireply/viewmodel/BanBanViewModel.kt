package com.banban.aireply.viewmodel

import android.app.Application
import android.content.Context
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.banban.aireply.BanBanApplication
import com.banban.aireply.ai.AiEngine
import com.banban.aireply.ai.GeneratedReply
import com.banban.aireply.ai.Platform
import com.banban.aireply.ai.ReplyContext
import com.banban.aireply.ai.TextNormalizer
import com.banban.aireply.data.db.KeywordRuleEntity
import com.banban.aireply.data.db.ReplyRecordEntity
import com.banban.aireply.data.settings.AppSettings
import com.banban.aireply.integration.AccessibilityBridge
import com.banban.aireply.integration.IntegrationManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class BanBanViewModel(application: Application) : AndroidViewModel(application) {

    private val app = application as BanBanApplication
    private val repository = app.repository
    private val settingsRepository = app.settingsRepository
    private val accountRepository = app.accountRepository

    private val welcomePrefs = application.getSharedPreferences("banban_seen", Context.MODE_PRIVATE)

    val settings: StateFlow<AppSettings> = settingsRepository.settings
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), AppSettings())

    val allReplies: StateFlow<List<ReplyRecordEntity>> = repository.allReplies
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val pendingReplies: StateFlow<List<ReplyRecordEntity>> = repository.pendingReplies
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val keywordRules: StateFlow<List<KeywordRuleEntity>> = repository.keywordRules
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    private val _welcomeSeen = MutableStateFlow(welcomePrefs.getBoolean("welcome_seen", false))
    val welcomeSeen: StateFlow<Boolean> = _welcomeSeen

    private val _hasPassword = MutableStateFlow(accountRepository.hasPassword)
    val hasPassword: StateFlow<Boolean> = _hasPassword

    fun markWelcomeSeen() {
        welcomePrefs.edit().putBoolean("welcome_seen", true).apply()
        _welcomeSeen.value = true
    }

    private val _accessibilityEnabled = MutableStateFlow(
        IntegrationManager.isAccessibilityServiceEnabled(application)
    )
    val accessibilityEnabled: StateFlow<Boolean> = _accessibilityEnabled

    private val _notificationEnabled = MutableStateFlow(
        IntegrationManager.isNotificationListenerEnabled(application)
    )
    val notificationEnabled: StateFlow<Boolean> = _notificationEnabled

    private val _visibleTexts = MutableStateFlow<List<String>>(emptyList())
    val visibleTexts: StateFlow<List<String>> = _visibleTexts

    fun refreshIntegrationState() {
        _visibleTexts.value = AccessibilityBridge.lastVisibleTexts
        _accessibilityEnabled.value =
            IntegrationManager.isAccessibilityServiceEnabled(getApplication())
        _notificationEnabled.value =
            IntegrationManager.isNotificationListenerEnabled(getApplication())
    }

    // ------------------------------------------------------------------ AI

    /**
     * Preview generation identical to the real pipeline (keyword rules first,
     * then AI with anti-repetition context) but without writing to history.
     */
    fun generatePreview(comment: String, author: String, platform: Platform): GeneratedReply? {
        val current = settings.value
        val fingerprint = TextNormalizer.fingerprint(comment)
        val rule = keywordRules.value.firstOrNull { rule ->
            rule.enabled &&
                (rule.platform == "ALL" || rule.platform == platform.code) &&
                fingerprint.contains(TextNormalizer.fingerprint(rule.keyword))
        }
        if (rule != null) {
            val text = rule.reply
                .replace("{name}", author.trim())
                .replace("{store}", current.storeName.trim().ifBlank { "our store" })
            return GeneratedReply(
                text = text,
                intent = com.banban.aireply.ai.CommentIntent.fromCode(
                    AiEngine.analyze(comment).intent.code
                ),
                language = AiEngine.analyze(comment).language,
                isSpamBlocked = false
            )
        }
        val recent = allReplies.value
            .filter { it.status == "sent" }
            .take(10)
            .map { it.replyText }
        return AiEngine.replyTo(
            comment,
            ReplyContext(
                personality = current.personality,
                length = current.replyLength,
                preferredLanguage = current.responseLanguage,
                authorName = author,
                storeName = current.storeName,
                productName = current.productName,
                priceInfo = current.priceInfo,
                signature = current.signature,
                useEmoji = current.useEmoji,
                recentReplies = recent
            )
        )
    }

    fun processManual(platform: Platform, author: String, comment: String) {
        viewModelScope.launch {
            repository.processIncoming(
                platform = platform,
                author = author,
                commentText = comment,
                source = "manual"
            )
        }
    }

    // ------------------------------------------------------------- Settings

    fun setPersonality(v: com.banban.aireply.ai.Personality) = launch { settingsRepository.setPersonality(v) }
    fun setReplyLength(v: com.banban.aireply.ai.ReplyLength) = launch { settingsRepository.setReplyLength(v) }
    fun setResponseLanguage(v: com.banban.aireply.ai.ResponseLanguage) = launch { settingsRepository.setResponseLanguage(v) }
    fun setUseEmoji(v: Boolean) = launch { settingsRepository.setUseEmoji(v) }
    fun setStoreName(v: String) = launch { settingsRepository.setStoreName(v) }
    fun setProductName(v: String) = launch { settingsRepository.setProductName(v) }
    fun setPriceInfo(v: String) = launch { settingsRepository.setPriceInfo(v) }
    fun setSignature(v: String) = launch { settingsRepository.setSignature(v) }
    fun setAutoReplyEnabled(v: Boolean) = launch { settingsRepository.setAutoReplyEnabled(v) }
    fun setManualApproval(v: Boolean) = launch { settingsRepository.setManualApproval(v) }
    fun setDelaySeconds(v: Int) = launch { settingsRepository.setDelaySeconds(v) }
    fun setDedupeWindowMinutes(v: Int) = launch { settingsRepository.setDedupeWindowMinutes(v) }
    fun setSpamProtection(v: Boolean) = launch { settingsRepository.setSpamProtection(v) }
    fun setNotifyOnNewComment(v: Boolean) = launch { settingsRepository.setNotifyOnNewComment(v) }
    fun setInstagramEnabled(v: Boolean) = launch { settingsRepository.setInstagramEnabled(v) }
    fun setFacebookEnabled(v: Boolean) = launch { settingsRepository.setFacebookEnabled(v) }
    fun setAccountName(v: String) = launch { settingsRepository.setAccountName(v) }
    fun setAccountHandle(v: String) = launch { settingsRepository.setAccountHandle(v) }
    fun setBrandName(v: String) = launch { settingsRepository.setBrandName(v) }

    // --------------------------------------------------------------- Records

    fun approve(id: Long, edited: String? = null) = launch { repository.approve(id, edited) }
    fun reject(id: Long) = launch { repository.reject(id) }
    fun deleteRecord(id: Long) = launch { repository.deleteRecord(id) }
    fun updateReplyText(id: Long, text: String) = launch { repository.updateReplyText(id, text) }
    fun clearHistory() = launch { repository.clearHistory() }

    fun exportJson(): String = repository.exportJson(allReplies.value)

    // --------------------------------------------------------------- Keywords

    fun addKeywordRule(keyword: String, reply: String, platform: String) {
        launch { repository.addKeywordRule(keyword, reply, platform) }
    }

    fun toggleKeywordRule(rule: KeywordRuleEntity) {
        launch { repository.updateKeywordRule(rule.copy(enabled = !rule.enabled)) }
    }

    fun deleteKeywordRule(id: Long) = launch { repository.deleteKeywordRule(id) }

    // --------------------------------------------------------------- Security

    fun setPassword(password: String): Boolean {
        val ok = accountRepository.setPassword(password)
        if (ok) _hasPassword.value = true
        return ok
    }

    fun verifyPassword(password: String): Boolean = accountRepository.verifyPassword(password)

    fun clearPassword() {
        accountRepository.clearPassword()
        _hasPassword.value = false
    }

    fun resetAll() {
        launch {
            repository.clearHistory()
            repository.clearKeywordRules()
            clearPassword()
        }
    }

    private fun launch(block: suspend () -> Unit) {
        viewModelScope.launch { runCatching { block() } }
    }
}
