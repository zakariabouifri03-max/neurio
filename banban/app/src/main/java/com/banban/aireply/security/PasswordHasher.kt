package com.banban.aireply.security

import java.security.SecureRandom
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec

/**
 * PBKDF2 password hashing. Pure JVM (javax.crypto) so it is unit-testable.
 * Only the salt + derived hash are ever stored — never the raw password.
 */
object PasswordHasher {

    private const val ITERATIONS = 60_000
    private const val KEY_LENGTH_BITS = 256
    private val ALGORITHMS = listOf("PBKDF2WithHmacSHA256", "PBKDF2WithHmacSHA1")

    fun newSaltHex(): String {
        val salt = ByteArray(16)
        SecureRandom().nextBytes(salt)
        return toHex(salt)
    }

    fun hash(password: String, saltHex: String): String {
        val salt = fromHex(saltHex)
        val spec = PBEKeySpec(password.toCharArray(), salt, ITERATIONS, KEY_LENGTH_BITS)
        val factory = ALGORITHMS.firstNotNullOfOrNull { name ->
            try {
                SecretKeyFactory.getInstance(name)
            } catch (e: Exception) {
                null
            }
        } ?: throw IllegalStateException("No PBKDF2 algorithm available")
        return toHex(factory.generateSecret(spec).encoded)
    }

    fun verify(password: String, saltHex: String, expectedHashHex: String): Boolean {
        if (password.isEmpty() || expectedHashHex.isBlank()) return false
        val actual = hash(password, saltHex)
        // Constant-time-ish comparison.
        if (actual.length != expectedHashHex.length) return false
        var diff = 0
        for (i in actual.indices) diff = diff or (actual[i].code xor expectedHashHex[i].code)
        return diff == 0
    }

    private fun toHex(bytes: ByteArray): String =
        bytes.joinToString("") { "%02x".format(it) }

    private fun fromHex(hex: String): ByteArray {
        val clean = hex.filter { it.isDigit() || it in 'a'..'f' || it in 'A'..'F' }
        return ByteArray(clean.length / 2) { i ->
            val hi = Character.digit(clean[i * 2], 16)
            val lo = Character.digit(clean[i * 2 + 1], 16)
            ((hi shl 4) + lo).toByte()
        }
    }
}
