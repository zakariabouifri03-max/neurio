package com.banban.aireply.data.settings

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.banban.aireply.ai.Personality
import com.banban.aireply.ai.ReplyLength
import com.banban.aireply.ai.ResponseLanguage
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "banban_settings")

class SettingsRepository(context: Context) {

    private val store = context.applicationContext.dataStore

    val settings: Flow<AppSettings> = store.data.map { prefs ->
        AppSettings(
            personality = Personality.fromCode(prefs[Keys.PERSONALITY]),
            replyLength = ReplyLength.fromCode(prefs[Keys.REPLY_LENGTH]),
            responseLanguage = ResponseLanguage.fromCode(prefs[Keys.RESPONSE_LANGUAGE]),
            useEmoji = prefs[Keys.USE_EMOJI] ?: true,
            storeName = prefs[Keys.STORE_NAME].orEmpty(),
            productName = prefs[Keys.PRODUCT_NAME].orEmpty(),
            priceInfo = prefs[Keys.PRICE_INFO].orEmpty(),
            signature = prefs[Keys.SIGNATURE].orEmpty(),
            autoReplyEnabled = prefs[Keys.AUTO_REPLY_ENABLED] ?: true,
            manualApproval = prefs[Keys.MANUAL_APPROVAL] ?: true,
            delaySeconds = prefs[Keys.DELAY_SECONDS] ?: 5,
            dedupeWindowMinutes = prefs[Keys.DEDUPE_MINUTES] ?: 60,
            spamProtection = prefs[Keys.SPAM_PROTECTION] ?: true,
            notifyOnNewComment = prefs[Keys.NOTIFY_NEW] ?: true,
            instagramEnabled = prefs[Keys.INSTAGRAM_ENABLED] ?: true,
            facebookEnabled = prefs[Keys.FACEBOOK_ENABLED] ?: true,
            accountName = prefs[Keys.ACCOUNT_NAME].orEmpty(),
            accountHandle = prefs[Keys.ACCOUNT_HANDLE].orEmpty(),
            brandName = prefs[Keys.BRAND_NAME].orEmpty()
        )
    }

    suspend fun current(): AppSettings = settings.first()

    suspend fun setPersonality(value: Personality) = edit { it[Keys.PERSONALITY] = value.code }
    suspend fun setReplyLength(value: ReplyLength) = edit { it[Keys.REPLY_LENGTH] = value.code }
    suspend fun setResponseLanguage(value: ResponseLanguage) = edit { it[Keys.RESPONSE_LANGUAGE] = value.code }
    suspend fun setUseEmoji(value: Boolean) = edit { it[Keys.USE_EMOJI] = value }
    suspend fun setStoreName(value: String) = edit { it[Keys.STORE_NAME] = value }
    suspend fun setProductName(value: String) = edit { it[Keys.PRODUCT_NAME] = value }
    suspend fun setPriceInfo(value: String) = edit { it[Keys.PRICE_INFO] = value }
    suspend fun setSignature(value: String) = edit { it[Keys.SIGNATURE] = value }

    suspend fun setAutoReplyEnabled(value: Boolean) = edit { it[Keys.AUTO_REPLY_ENABLED] = value }
    suspend fun setManualApproval(value: Boolean) = edit { it[Keys.MANUAL_APPROVAL] = value }
    suspend fun setDelaySeconds(value: Int) = edit { it[Keys.DELAY_SECONDS] = value }
    suspend fun setDedupeWindowMinutes(value: Int) = edit { it[Keys.DEDUPE_MINUTES] = value }
    suspend fun setSpamProtection(value: Boolean) = edit { it[Keys.SPAM_PROTECTION] = value }
    suspend fun setNotifyOnNewComment(value: Boolean) = edit { it[Keys.NOTIFY_NEW] = value }
    suspend fun setInstagramEnabled(value: Boolean) = edit { it[Keys.INSTAGRAM_ENABLED] = value }
    suspend fun setFacebookEnabled(value: Boolean) = edit { it[Keys.FACEBOOK_ENABLED] = value }

    suspend fun setAccountName(value: String) = edit { it[Keys.ACCOUNT_NAME] = value }
    suspend fun setAccountHandle(value: String) = edit { it[Keys.ACCOUNT_HANDLE] = value }
    suspend fun setBrandName(value: String) = edit { it[Keys.BRAND_NAME] = value }

    private suspend fun edit(block: (androidx.datastore.preferences.core.MutablePreferences) -> Unit) {
        store.edit(block)
    }

    private object Keys {
        val PERSONALITY = stringPreferencesKey("personality")
        val REPLY_LENGTH = stringPreferencesKey("reply_length")
        val RESPONSE_LANGUAGE = stringPreferencesKey("response_language")
        val USE_EMOJI = booleanPreferencesKey("use_emoji")
        val STORE_NAME = stringPreferencesKey("store_name")
        val PRODUCT_NAME = stringPreferencesKey("product_name")
        val PRICE_INFO = stringPreferencesKey("price_info")
        val SIGNATURE = stringPreferencesKey("signature")
        val AUTO_REPLY_ENABLED = booleanPreferencesKey("auto_reply_enabled")
        val MANUAL_APPROVAL = booleanPreferencesKey("manual_approval")
        val DELAY_SECONDS = intPreferencesKey("delay_seconds")
        val DEDUPE_MINUTES = intPreferencesKey("dedupe_minutes")
        val SPAM_PROTECTION = booleanPreferencesKey("spam_protection")
        val NOTIFY_NEW = booleanPreferencesKey("notify_new")
        val INSTAGRAM_ENABLED = booleanPreferencesKey("instagram_enabled")
        val FACEBOOK_ENABLED = booleanPreferencesKey("facebook_enabled")
        val ACCOUNT_NAME = stringPreferencesKey("account_name")
        val ACCOUNT_HANDLE = stringPreferencesKey("account_handle")
        val BRAND_NAME = stringPreferencesKey("brand_name")
    }
}
