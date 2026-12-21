package com.banban.aireply.ai

/**
 * Rule-based intent classifier (multilingual: EN / FR / AR / Darija AR+Latin).
 *
 * Every phrase list is normalized with the same normalizer as incoming
 * comments, then scored by substring matches. Ties are resolved by a fixed
 * safety-first priority: SPAM & NEGATIVE always win over sales intents, so a
 * spammy comment that also mentions "price" is still blocked.
 */
object IntentClassifier {

    private val phrases: Map<CommentIntent, List<String>> = mapOf(
        CommentIntent.SPAM to listOf(
            "buy followers", "free followers", "get followers fast", "crypto",
            "bitcoin", "btc usdt", "free money", "make money online", "work from home",
            "click here", "bit.ly", "http://", "https://", "www.", "t.me/",
            "giveaway winner", "you won", "claim your prize", "earn $$$$",
            "متابعين مجانا", "متابعين مجاني", "اربح المال", "ربح سريع", "عمل من المنزل",
            "اضغط هنا", "فوزت معنا", "جائزة مجانية",
            "gagner de l'argent", "argent gratuit", "cliquez ici", "followers gratuit"
        ),
        CommentIntent.NEGATIVE to listOf(
            "bad quality", "terrible", "awful", "worst", "scam", "fake", "fraud",
            "disappointed", "disappointing", "overpriced", "rip off", "ripoff",
            "never again", "don't buy", "do not buy",
            "سيء", "سيئة", "سيئه", "نصب", "احتيال", "محتال", "خداع", "غالي بزاف",
            "ما كيعجبش", "مخيب", "خايب", "خايبة", "رديء",
            "arnaque", "nul", "horrible", "déçu", "decu", "mauvais", "escroc",
            "plus jamais", "arnaquer"
        ),
        CommentIntent.PRICE_INQUIRY to listOf(
            "how much", "how much is", "what's the price", "what is the price",
            "price please", "price?", "cost", "much does", "chhal", "bshhal",
            "بشحال", "شحال", "كم السعر", "كم سعر", "ما السعر", "الثمن", "ثمنو",
            "combien", "quel est le prix", "le prix", "ça coûte", "ca coute", "tarif"
        ),
        CommentIntent.ORDER_PURCHASE to listOf(
            "i want to buy", "i want to order", "how to order", "how can i order",
            "how to purchase", "i want one", "buy now", "place an order",
            "أريد الشراء", "اريد الشراء", "أريد أن أطلب", "اريد ان اطلب", "كيف أطلب",
            "كيف اطلب", "بغيت نطلب", "بغيت نشري", "نطلب واحد", "صيفت ليا",
            "je veux commander", "comment commander", "je veux acheter", "acheter",
            "passer une commande", "je commande"
        ),
        CommentIntent.SHIPPING_QUESTION to listOf(
            "delivery", "deliver", "shipping", "ship to", "how long does delivery",
            "توصيل", "شحن", "يوصل", "غادي يوصل", "مدة التوصيل", "فين كتوصل",
            "livraison", "delai de livraison", "délai de livraison", "expedition",
            "vous livrez", "livrez-vous"
        ),
        CommentIntent.AVAILABILITY to listOf(
            "available", "in stock", "still available", "is it available",
            "متوفر", "متوفرة", "متاح", "مازال كاين", "واش باقي", "واش كاين", "باقي متوفر",
            "disponible", "en stock", "toujours disponible", "encore disponible", "reste"
        ),
        CommentIntent.PRODUCT_QUESTION to listOf(
            "what is this", "what's this", "more details", "more info",
            "what size", "which color", "what colour", "tell me more",
            "ما هذا", "ما هاذا", "تفاصيل", "معلومات اكثر", "معلومات أكثر", "المقاس", "اللون",
            "شنو هادا", "شنو هو", "شنو هادي", "عطيني تفاصيل",
            "c'est quoi", "plus d'info", "plus de détails", "quelle taille",
            "quelle couleur", "les détails", "donnez-moi plus"
        ),
        CommentIntent.COMPLIMENT to listOf(
            "beautiful", "amazing", "awesome", "love it", "love this", "so nice",
            "great job", "wonderful", "stunning", "perfect",
            "جميل", "جميلة", "رائع", "رائعة", "مذهل", "احببته", "أحببته", "زويْن", "زوين",
            "مزيان بزاف", "تبارك الله",
            "magnifique", "superbe", "j'aime", "très beau", "tres beau", "belle",
            "beau produit", "top qualité"
        ),
        CommentIntent.THANKS to listOf(
            "thank you", "thanks", "thank u", "thx",
            "شكرا", "شكراً", "شكرا جزيلا", "بارك الله فيك",
            "merci", "merci beaucoup"
        ),
        CommentIntent.GREETING to listOf(
            "hello", "hi there", "hey ", "salam", "سلام", "السلام عليكم",
            "مرحبا", "صباح الخير", "مساء الخير", "سلا م",
            "bonjour", "bonsoir", "salut"
        ),
        CommentIntent.GENERAL_QUESTION to listOf(
            "how", "what", "when", "where", "why", "do you", "can i", "can we",
            "is there", "are you", "?",
            "كيف", "متى", "أين", "اين", "لماذا", "هل", "واش", "؟", "شنو", "فين", "علاش",
            "kifach", "fin", "wach", "chno", "ima", "علاش",
            "comment", "quand", "où", "ou ?", "pourquoi", "est-ce que", "pouvez-vous"
        )
    ).mapValues { (_, list) -> list.map { TextNormalizer.normalized(it) } }

    // SPAM and NEGATIVE are checked first; the rest follows purchase intent.
    private val priority: List<CommentIntent> = listOf(
        CommentIntent.SPAM,
        CommentIntent.NEGATIVE,
        CommentIntent.PRICE_INQUIRY,
        CommentIntent.ORDER_PURCHASE,
        CommentIntent.SHIPPING_QUESTION,
        CommentIntent.AVAILABILITY,
        CommentIntent.PRODUCT_QUESTION,
        CommentIntent.COMPLIMENT,
        CommentIntent.THANKS,
        CommentIntent.GREETING,
        CommentIntent.GENERAL_QUESTION,
        CommentIntent.ENGAGEMENT
    )

    fun classify(rawComment: String): CommentIntent = analyze(rawComment).intent

    fun analyze(rawComment: String): Pair<CommentIntent, Float> {
        val text = TextNormalizer.normalized(rawComment)
        if (text.isBlank()) return CommentIntent.OTHER to 0f

        val scores = HashMap<CommentIntent, Int>()
        for (intent in priority) {
            val list = phrases[intent] ?: continue
            var score = 0
            for (phrase in list) {
                if (phrase.isNotEmpty() && text.contains(phrase)) {
                    // Longer, more specific phrases count double.
                    score += if (phrase.length >= 8) 2 else 1
                }
            }
            if (score > 0) scores[intent] = score
        }

        // Pure-reaction comments (emoji/love reactions without words).
        if (scores.isEmpty()) {
            val reactionEmojis = listOf("❤", "😍", "🔥", "😮", "😂", "👏", "🙏", "💯", "✨", "😘", "🥰")
            val hits = reactionEmojis.count { rawComment.contains(it) }
            var codePointHits = 0
            var idx = 0
            while (idx < rawComment.length) {
                val cp = Character.codePointAt(rawComment, idx)
                if (cp in 0x1F300..0x1FAFF || cp in 0x2600..0x27BF) codePointHits++
                idx += Character.charCount(cp)
            }
            val reactionOnly = hits >= 1 || codePointHits >= 2
            return if (reactionOnly) CommentIntent.ENGAGEMENT to 0.8f
            else CommentIntent.OTHER to 0.4f
        }

        val bestScore = scores.values.max()
        val winner = priority.first { (scores[it] ?: 0) == bestScore }
        val confidence = when {
            bestScore >= 4 -> 0.95f
            bestScore >= 2 -> 0.85f
            else -> 0.65f
        }
        // SPAM links are a hard signal regardless of other words present.
        if ((scores[CommentIntent.SPAM] ?: 0) > 0 && looksLikeSpamLink(rawComment)) {
            return CommentIntent.SPAM to 0.95f
        }
        return winner to confidence
    }

    private fun looksLikeSpamLink(raw: String): Boolean {
        val t = raw.lowercase()
        return t.contains("http://") || t.contains("https://") ||
            t.contains("bit.ly") || t.contains("t.me/") || t.contains("www.")
    }

    /** True when the comment looks like spam even without known phrases. */
    fun isLikelySpam(rawComment: String): Boolean {
        if (looksLikeSpamLink(rawComment)) return true
        val text = TextNormalizer.normalized(rawComment)
        return phrases[CommentIntent.SPAM].orEmpty().any { text.contains(it) }
    }
}
