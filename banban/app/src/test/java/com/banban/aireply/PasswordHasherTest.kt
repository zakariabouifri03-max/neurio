package com.banban.aireply

import com.banban.aireply.security.PasswordHasher
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PasswordHasherTest {

    @Test
    fun verifyCorrectPassword() {
        val salt = PasswordHasher.newSaltHex()
        val hash = PasswordHasher.hash("banban2026", salt)
        assertTrue(PasswordHasher.verify("banban2026", salt, hash))
    }

    @Test
    fun rejectWrongPassword() {
        val salt = PasswordHasher.newSaltHex()
        val hash = PasswordHasher.hash("banban2026", salt)
        assertFalse(PasswordHasher.verify("wrong-password", salt, hash))
    }

    @Test
    fun differentSaltsProduceDifferentHashes() {
        val h1 = PasswordHasher.hash("same-password", PasswordHasher.newSaltHex())
        val h2 = PasswordHasher.hash("same-password", PasswordHasher.newSaltHex())
        assertNotEquals(h1, h2)
    }
}
