package com.banban.aireply.ai

/**
 * Generates natural, non-repetitive replies from an [AnalysisResult].
 *
 * Anti-repetition strategy:
 *  1. The template rotation is seeded by a hash of the incoming comment, so
 *     different comments naturally map to different templates.
 *  2. Any candidate already present in [ReplyContext.recentReplies] is
 *     skipped in favour of the next rotation entry.
 *  3. Personality openers/closers rotate independently, multiplying variety.
 */
object ReplyGenerator {

    fun generate(
        commentText: String,
        analysis: AnalysisResult,
        context: ReplyContext
    ): GeneratedReply? {
        if (analysis.intent == CommentIntent.SPAM) return null

        val language = context.preferredLanguage.toSupported(analysis.language)
        val candidates = ReplyTemplates.bases[analysis.intent]?.get(language)
            ?: ReplyTemplates.bases[CommentIntent.OTHER]?.get(language)
            ?: return null

        // Seed from the comment itself so distinct comments rotate templates.
        val seed = TextNormalizer.fingerprint(commentText).hashCode() and 0x7FFFFFFF
        val recentNormalized = context.recentReplies.map { TextNormalizer.fingerprint(it) }.toSet()

        var picked: String? = null
        for (i in candidates.indices) {
            val candidate = candidates[(seed + i) % candidates.size]
            val rendered = render(candidate, language, context)
            val renderedFp = TextNormalizer.fingerprint(rendered)
            // A recent reply "uses" this template when it equals it or wraps
            // it with a personality opener/closer (substring on fingerprints).
            val alreadyUsed = recentNormalized.any { it == renderedFp || it.contains(renderedFp) }
            if (!alreadyUsed) {
                picked = rendered
                break
            }
            if (picked == null) picked = rendered
        }
        var text = picked ?: candidates.first()

        // Detailed mode: append the intent-specific extra sentence.
        if (context.length == ReplyLength.DETAILED) {
            val detail = ReplyTemplates.details[analysis.intent]?.get(language)
            if (!detail.isNullOrBlank()) {
                text = "$text ${render(detail, language, context)}"
            }
        }

        val isNegative = analysis.intent == CommentIntent.NEGATIVE
        val personality = if (isNegative) Personality.FRIENDLY else context.personality

        // Personality opener (skipped for negative comments to stay empathetic).
        if (!isNegative) {
            val openers = ReplyTemplates.openers(personality, language)
            if (openers.isNotEmpty()) {
                val opener = openers[(seed + 1) % openers.size]
                if (opener.isNotEmpty()) text = opener + text.replaceFirstChar { it.titlecase() }
            }
        }

        // Personality closer. SALES CTA only on purchase-related intents.
        val salesIntents = setOf(
            CommentIntent.PRICE_INQUIRY, CommentIntent.ORDER_PURCHASE,
            CommentIntent.AVAILABILITY, CommentIntent.PRODUCT_QUESTION
        )
        val applyCloser = !isNegative &&
            (personality != Personality.SALES || analysis.intent in salesIntents)
        if (applyCloser) {
            val closers = ReplyTemplates.closers(personality, language)
            if (closers.isNotEmpty()) {
                text += closers[(seed + 2) % closers.size]
            }
        }

        if (context.signature.isNotBlank()) {
            text += "\n${context.signature.trim()}"
        }

        if (!context.useEmoji || personality == Personality.PROFESSIONAL) {
            text = stripEmoji(text)
        }

        text = text.replace(Regex(" {2,}"), " ").trim()
        return GeneratedReply(text = text, intent = analysis.intent, language = language)
    }

    private fun render(template: String, language: SupportedLanguage, context: ReplyContext): String {
        var out = template
        out = out.replace("{name}", context.authorName.trim())
        out = out.replace("{store}", context.storeName.trim().ifBlank { defaultStore(language) })
        out = out.replace("{product}", context.productName.trim().ifBlank { defaultProduct(language) })

        val price = context.priceInfo.trim()
        out = if (price.isBlank()) {
            out.replace(" {priceInfo}", "").replace("{priceInfo} ", "").replace("{priceInfo}", "")
        } else {
            out.replace("{priceInfo}", price)
        }
        return out
    }

    private fun defaultStore(language: SupportedLanguage): String = when (language) {
        SupportedLanguage.ENGLISH -> "our store"
        SupportedLanguage.FRENCH -> "notre boutique"
        SupportedLanguage.ARABIC -> "متجرنا"
        SupportedLanguage.DARIJA -> "المتجر ديالنا"
    }

    private fun defaultProduct(language: SupportedLanguage): String = when (language) {
        SupportedLanguage.ENGLISH -> "this item"
        SupportedLanguage.FRENCH -> "cet article"
        SupportedLanguage.ARABIC -> "هذا المنتج"
        SupportedLanguage.DARIJA -> "هاد المنتج"
    }

    fun stripEmoji(text: String): String {
        val sb = StringBuilder(text.length)
        var i = 0
        while (i < text.length) {
            val cp = Character.codePointAt(text, i)
            val isEmoji = cp in 0x1F000..0x1FAFF || cp in 0x2600..0x27BF ||
                cp == 0xFE0F || cp == 0x2764 || cp == 0x2B50
            if (!isEmoji) sb.appendCodePoint(cp)
            i += Character.charCount(cp)
        }
        return sb.toString().replace(Regex(" {2,}"), " ").trim()
    }
}
