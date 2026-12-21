package com.banban.aireply

import com.banban.aireply.ai.AiEngine
import com.banban.aireply.ai.CommentIntent
import com.banban.aireply.ai.Personality
import com.banban.aireply.ai.ReplyContext
import com.banban.aireply.ai.ReplyLength
import com.banban.aireply.ai.ResponseLanguage
import com.banban.aireply.ai.SupportedLanguage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AiEngineTest {

    // ------------------------------------------------------------ Language

    @Test
    fun detectsEnglish() {
        assertEquals(SupportedLanguage.ENGLISH, AiEngine.analyze("How much does this cost?").language)
    }

    @Test
    fun detectsFrench() {
        assertEquals(
            SupportedLanguage.FRENCH,
            AiEngine.analyze("C'est combien avec la livraison ?").language
        )
    }

    @Test
    fun detectsArabicMsa() {
        assertEquals(SupportedLanguage.ARABIC, AiEngine.analyze("كم سعر هذا المنتج؟").language)
    }

    @Test
    fun detectsDarijaArabicScript() {
        assertEquals(SupportedLanguage.DARIJA, AiEngine.analyze("بشحال هادا؟ واش كاين التوصيل؟").language)
    }

    @Test
    fun detectsDarijaLatinScript() {
        assertEquals(SupportedLanguage.DARIJA, AiEngine.analyze("bghit ntalab, chhal taman?").language)
    }

    // -------------------------------------------------------------- Intent

    @Test
    fun intentPriceInEnglishFrenchArabicDarija() {
        assertEquals(CommentIntent.PRICE_INQUIRY, AiEngine.analyze("How much is it?").intent)
        assertEquals(CommentIntent.PRICE_INQUIRY, AiEngine.analyze("C'est combien ?").intent)
        assertEquals(CommentIntent.PRICE_INQUIRY, AiEngine.analyze("بشحال هادا؟").intent)
        assertEquals(CommentIntent.PRICE_INQUIRY, AiEngine.analyze("chhal taman?").intent)
    }

    @Test
    fun intentOrder() {
        assertEquals(CommentIntent.ORDER_PURCHASE, AiEngine.analyze("I want to order one please").intent)
        assertEquals(CommentIntent.ORDER_PURCHASE, AiEngine.analyze("بغيت نطلب واحد").intent)
        assertEquals(CommentIntent.ORDER_PURCHASE, AiEngine.analyze("Je veux commander").intent)
    }

    @Test
    fun intentComplimentThanksGreeting() {
        assertEquals(CommentIntent.COMPLIMENT, AiEngine.analyze("This is beautiful, love it!").intent)
        assertEquals(CommentIntent.THANKS, AiEngine.analyze("Thank you so much").intent)
        assertEquals(CommentIntent.GREETING, AiEngine.analyze("Hello there").intent)
    }

    @Test
    fun intentNegativeAndSpamWinOverPrice() {
        assertEquals(
            CommentIntent.NEGATIVE,
            AiEngine.analyze("Terrible quality, total scam and overpriced").intent
        )
        assertEquals(
            CommentIntent.SPAM,
            AiEngine.analyze("buy followers cheap at bit.ly/abc123").intent
        )
    }

    @Test
    fun intentShippingAndAvailability() {
        assertEquals(CommentIntent.SHIPPING_QUESTION, AiEngine.analyze("Do you deliver to Casablanca? delivery time?").intent)
        assertEquals(CommentIntent.AVAILABILITY, AiEngine.analyze("Is it still available?").intent)
    }

    // ---------------------------------------------------------- Generation

    private fun context(
        personality: Personality = Personality.FRIENDLY,
        length: ReplyLength = ReplyLength.SHORT,
        language: ResponseLanguage = ResponseLanguage.AUTO,
        priceInfo: String = "199 MAD",
        recent: List<String> = emptyList()
    ) = ReplyContext(
        personality = personality,
        length = length,
        preferredLanguage = language,
        priceInfo = priceInfo,
        recentReplies = recent
    )

    @Test
    fun generatesPriceReplyContainingPriceInfo() {
        val reply = AiEngine.replyTo("How much does this cost?", context())
        assertNotNull(reply)
        assertTrue(reply!!.text.contains("199 MAD"))
    }

    @Test
    fun autoLanguageMatchesCommentLanguage() {
        val french = AiEngine.replyTo("C'est combien ?", context())
        assertNotNull(french)
        assertEquals(SupportedLanguage.FRENCH, french!!.language)

        val darija = AiEngine.replyTo("بشحال هادا؟", context())
        assertEquals(SupportedLanguage.DARIJA, darija!!.language)
    }

    @Test
    fun preferredLanguageOverridesCommentLanguage() {
        val reply = AiEngine.replyTo("How much?", context(language = ResponseLanguage.DARIJA))
        assertEquals(SupportedLanguage.DARIJA, reply!!.language)
        assertTrue(reply.text.any { it in '\u0600'..'\u06FF' })
    }

    @Test
    fun professionalPersonalityStripsEmoji() {
        val reply = AiEngine.replyTo(
            "How much does this cost?",
            context(personality = Personality.PROFESSIONAL)
        )!!
        val hasEmoji = reply.text.any { ch ->
            val cp = ch.code
            cp in 0x1F000..0x1FAFF || cp in 0x2600..0x27BF || cp == 0x2764
        }
        assertFalse("Professional replies must not contain emoji: ${reply.text}", hasEmoji)
    }

    @Test
    fun detailedReplyIsLongerThanShort() {
        val short = AiEngine.replyTo("How much does this cost?", context(length = ReplyLength.SHORT))!!
        val detailed = AiEngine.replyTo("How much does this cost?", context(length = ReplyLength.DETAILED))!!
        assertTrue(detailed.text.length > short.text.length)
    }

    @Test
    fun antiRepetitionAvoidsRecentReply() {
        val first = AiEngine.replyTo("How much does this cost?", context())!!
        val second = AiEngine.replyTo(
            "How much does this cost?",
            context(recent = listOf(first.text))
        )!!
        assertNotEquals(first.text, second.text)
    }

    @Test
    fun spamGetsNoReply() {
        val reply = AiEngine.replyTo("buy followers cheap bit.ly/xyz", context())
        assertNull(reply)
    }

    @Test
    fun fingerprintIsStableAndIgnoresPunctuationAndCase() {
        assertEquals(
            AiEngine.fingerprint("How much?!"),
            AiEngine.fingerprint("how much")
        )
    }
}
