package com.banban.aireply.security

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Local account & optional app password, stored in EncryptedSharedPreferences
 * (Android Keystore-backed AES256-GCM). The password is only kept as a
 * PBKDF2 hash; BanBan has no server and nothing is transmitted anywhere.
 */
class AccountRepository(context: Context) {

    private val prefs = EncryptedSharedPreferences.create(
        context.applicationContext,
        "banban_secure_prefs",
        MasterKey.Builder(context.applicationContext)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    val hasPassword: Boolean
        get() = prefs.contains(KEY_HASH) && !prefs.getString(KEY_HASH, null).isNullOrBlank()

    fun setPassword(password: String): Boolean {
        if (password.length < 4) return false
        val salt = PasswordHasher.newSaltHex()
        prefs.edit()
            .putString(KEY_SALT, salt)
            .putString(KEY_HASH, PasswordHasher.hash(password, salt))
            .apply()
        return true
    }

    fun verifyPassword(password: String): Boolean {
        val salt = prefs.getString(KEY_SALT, null) ?: return false
        val hash = prefs.getString(KEY_HASH, null) ?: return false
        return PasswordHasher.verify(password, salt, hash)
    }

    fun clearPassword() {
        prefs.edit().remove(KEY_SALT).remove(KEY_HASH).apply()
    }

    private companion object {
        const val KEY_SALT = "pwd_salt"
        const val KEY_HASH = "pwd_hash"
    }
}
