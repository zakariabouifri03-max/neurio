package com.banban.aireply.ai

/**
 * Facade of the local AI engine: language detection + intent classification +
 * reply generation. Fully offline, zero Android dependencies, deterministic.
 *
 * The rest of the app (Room, detection services, UI) talks only to this
 * facade, so a future on-device ML model or official Meta API integration can
 * swap the internals without touching the UI or storage layers.
 */
object AiEngine {

    fun analyze(commentText: String): AnalysisResult {
        val language = LanguageDetector.detect(commentText)
        val (intent, confidence) = IntentClassifier.analyze(commentText)
        return AnalysisResult(language = language, intent = intent, confidence = confidence)
    }

    fun isSpam(commentText: String): Boolean = IntentClassifier.isLikelySpam(commentText)

    /** Stable duplicate-detection fingerprint for a comment. */
    fun fingerprint(commentText: String): String = TextNormalizer.fingerprint(commentText)

    fun generateReply(
        commentText: String,
        context: ReplyContext,
        analysis: AnalysisResult = analyze(commentText)
    ): GeneratedReply? = ReplyGenerator.generate(commentText, analysis, context)

    /** Convenience: analyze + generate in one call. Used by the quick-test UI. */
    fun replyTo(commentText: String, context: ReplyContext): GeneratedReply? {
        val analysis = analyze(commentText)
        return ReplyGenerator.generate(commentText, analysis, context)
    }
}
