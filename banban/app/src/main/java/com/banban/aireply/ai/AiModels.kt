package com.banban.aireply.ai

/**
 * Pure-Kotlin AI domain models.
 *
 * This package intentionally has ZERO Android dependencies so the whole AI
 * engine (language detection, intent classification, reply generation) can be
 * unit-tested on a plain JVM and reused unchanged if a server-side or
 * on-device ML model is added later.
 */

enum class SupportedLanguage(val code: String, val displayName: String) {
    ENGLISH("en", "English"),
    FRENCH("fr", "Français"),
    ARABIC("ar", "العربية"),
    DARIJA("darija", "الدارجة المغربية")
}

enum class Personality(val code: String) {
    FRIENDLY("friendly"),
    PROFESSIONAL("professional"),
    FUNNY("funny"),
    SALES("sales");

    companion object {
        fun fromCode(code: String?): Personality =
            entries.firstOrNull { it.code == code } ?: FRIENDLY
    }
}

enum class ReplyLength(val code: String) {
    SHORT("short"),
    DETAILED("detailed");

    companion object {
        fun fromCode(code: String?): ReplyLength =
            entries.firstOrNull { it.code == code } ?: SHORT
    }
}

/** Preferred reply language. AUTO = reply in the language of the comment. */
enum class ResponseLanguage(val code: String) {
    AUTO("auto"),
    ENGLISH("en"),
    FRENCH("fr"),
    ARABIC("ar"),
    DARIJA("darija");

    fun toSupported(fallback: SupportedLanguage): SupportedLanguage = when (this) {
        AUTO -> fallback
        ENGLISH -> SupportedLanguage.ENGLISH
        FRENCH -> SupportedLanguage.FRENCH
        ARABIC -> SupportedLanguage.ARABIC
        DARIJA -> SupportedLanguage.DARIJA
    }

    companion object {
        fun fromCode(code: String?): ResponseLanguage =
            entries.firstOrNull { it.code == code } ?: AUTO
    }
}

enum class CommentIntent(val code: String, val label: String) {
    PRICE_INQUIRY("price", "Price inquiry"),
    ORDER_PURCHASE("order", "Order / purchase"),
    SHIPPING_QUESTION("shipping", "Shipping question"),
    AVAILABILITY("availability", "Availability"),
    PRODUCT_QUESTION("product", "Product question"),
    COMPLIMENT("compliment", "Compliment"),
    GREETING("greeting", "Greeting"),
    THANKS("thanks", "Thanks"),
    NEGATIVE("negative", "Negative comment"),
    SPAM("spam", "Spam"),
    GENERAL_QUESTION("question", "Question"),
    ENGAGEMENT("engagement", "Reaction / engagement"),
    OTHER("other", "Other");

    companion object {
        fun fromCode(code: String?): CommentIntent =
            entries.firstOrNull { it.code == code } ?: OTHER
    }
}

enum class Platform(val code: String, val displayName: String, val packageName: String) {
    INSTAGRAM("instagram", "Instagram", "com.instagram.android"),
    FACEBOOK("facebook", "Facebook", "com.facebook.katana"),
    MANUAL("manual", "Manual test", "");

    companion object {
        fun fromCode(code: String?): Platform =
            entries.firstOrNull { it.code == code } ?: MANUAL
    }
}

data class AnalysisResult(
    val language: SupportedLanguage,
    val intent: CommentIntent,
    val confidence: Float
)

data class GeneratedReply(
    val text: String,
    val intent: CommentIntent,
    val language: SupportedLanguage,
    val isSpamBlocked: Boolean = false
)

/** Everything the generator needs beyond the comment itself. */
data class ReplyContext(
    val personality: Personality = Personality.FRIENDLY,
    val length: ReplyLength = ReplyLength.SHORT,
    val preferredLanguage: ResponseLanguage = ResponseLanguage.AUTO,
    val authorName: String = "",
    val storeName: String = "",
    val productName: String = "",
    val priceInfo: String = "",
    val signature: String = "",
    val useEmoji: Boolean = true,
    /** Recently sent replies (newest first) used to avoid repetition. */
    val recentReplies: List<String> = emptyList()
)
