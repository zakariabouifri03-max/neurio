package com.banban.aireply.ai

/**
 * Heuristic language detection for English, French, Arabic (MSA) and
 * Moroccan Darija (both Arabic-script and Latin-script / "Arabizi").
 *
 * Strategy:
 *  - Arabic script present  -> ARABIC or DARIJA depending on Darija markers.
 *  - Latin script           -> score EN vs FR markers, Darija-Latin wins first.
 *  - Emoji-only / unknown   -> ENGLISH (safe default; user can override in AI
 *    settings with "preferred response language").
 */
object LanguageDetector {

    // Strong Darija markers in Arabic script.
    private val darijaArabicMarkers = listOf(
        "واش", "شحال", "بشحال", "بزاف", "بغيت", "بغينا", "دابا", "كيداير", "كيدير",
        "مزيان", "واخا", "زوين", "زوينة", "خايب", "خايبة", "صيفط", "صيفطي",
        "طلبي", "طلب", "كاين", "باقي", "علاش", "فين", "كيكون", "غادي", "باش",
        "ديال", "هادي", "هادا", "هاد", "كيديره", "لاباس", "الحمد لله"
    )

    // Strong Darija markers in Latin script ("Arabizi").
    private val darijaLatinMarkers = listOf(
        "chhal", "shhal", "bzzaf", "bghit", "bargit", "daba", "kifach", "kidair",
        "kidayr", "mzyan", "mazyan", "wakha", "sift", "sayft", "seft",
        "thaman", "taman", "labas", "salam aleykoum", "salam alaykoum", "salamo",
        "kayn", "zwina", "zwin", "khayeb", "bshhal", "talab", "ntalab",
        "bghina", "bghit n", "fin ghadi", "achno", "aachno", "chno", "ashno",
        "wesh", "wash", "wech"
    )

    private val frenchMarkers = listOf(
        "combien", "prix", "merci", "bonjour", "livraison", "commande",
        "disponible", "je voudrais", "je veux", "est-ce", "quand", "pourquoi",
        "comment", "coûte", "coute", "tarif", "payer", "achat", "achete",
        "les frais", "delai", "délai", "magasin", "boutique", "bonsoir",
        "s'il vous", "vous avez", "avoir", "etape", "étape", "pouvez", "savoir",
        "aimerais", "interesse", "intéressé", "produit", "article"
    )

    private val englishMarkers = listOf(
        "how much", "price", "cost", "thanks", "thank you", "hello", "buy",
        "order", "shipping", "delivery", "available", "stock", "please",
        "where", "when", "do you", "can i", "i want", "is this", "how to",
        "how long", "would like", "great", "love", "please send"
    )

    fun detect(raw: String): SupportedLanguage {
        val arabicChars = TextNormalizer.countArabicScript(raw)
        if (arabicChars >= 2) {
            val normalizedArabic = TextNormalizer.normalizeArabic(raw)
            val darijaHit = darijaArabicMarkers.any { marker ->
                normalizedArabic.contains(TextNormalizer.normalizeArabic(marker))
            }
            return if (darijaHit) SupportedLanguage.DARIJA else SupportedLanguage.ARABIC
        }

        val latin = TextNormalizer.normalizeLatin(raw.lowercase())
        if (latin.none { it in 'a'..'z' }) {
            // Emoji / symbols only — keep Arabic when script was present but tiny.
            return if (arabicChars > 0) SupportedLanguage.ARABIC else SupportedLanguage.ENGLISH
        }

        val darijaLatinHit = darijaLatinMarkers.any { marker ->
            latin.contains(TextNormalizer.normalizeLatin(marker))
        }
        if (darijaLatinHit) return SupportedLanguage.DARIJA

        val frenchScore = frenchMarkers.count { latin.contains(TextNormalizer.normalizeLatin(it)) } +
            if (TextNormalizer.countAccentedLatin(raw) >= 2) 1 else 0
        val englishScore = englishMarkers.count { latin.contains(it) }

        return if (frenchScore > englishScore) SupportedLanguage.FRENCH else SupportedLanguage.ENGLISH
    }
}
