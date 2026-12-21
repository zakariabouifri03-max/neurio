package com.banban.aireply.ai

/**
 * Text normalization shared by the language detector and intent classifier.
 * Pure Kotlin/JVM — no Android APIs.
 */
object TextNormalizer {

    private val accentMap = mapOf(
        'à' to 'a', 'á' to 'a', 'â' to 'a', 'ã' to 'a', 'ä' to 'a', 'å' to 'a',
        'ç' to 'c',
        'è' to 'e', 'é' to 'e', 'ê' to 'e', 'ë' to 'e',
        'ì' to 'i', 'í' to 'i', 'î' to 'i', 'ï' to 'i',
        'ñ' to 'n',
        'ò' to 'o', 'ó' to 'o', 'ô' to 'o', 'õ' to 'o', 'ö' to 'o',
        'ù' to 'u', 'ú' to 'u', 'û' to 'u', 'ü' to 'u',
        'ý' to 'y', 'ÿ' to 'y',
        'æ' to 'a', 'œ' to 'o'
    )

    /** Lower-cased text with Latin accents folded (é -> e, ç -> c ...). */
    fun normalizeLatin(raw: String): String {
        val sb = StringBuilder(raw.length)
        for (ch in raw.lowercase()) {
            sb.append(accentMap[ch] ?: ch)
        }
        return sb.toString()
    }

    /**
     * Arabic text folded to a canonical form:
     * أ إ آ -> ا, ة -> ه, ى -> ي, ؤ -> و, ئ -> ي, diacritics & tatweel removed.
     * Both the comment and the keyword phrases go through this, so matching
     * works regardless of hamza/taa-marbuta spelling variants.
     */
    fun normalizeArabic(raw: String): String {
        val sb = StringBuilder(raw.length)
        for (ch in raw) {
            when {
                ch in '\u064B'..'\u0652' -> Unit // harakat/tanwin
                ch == '\u0670' -> Unit // superscript alef
                ch == '\u0640' -> Unit // tatweel ـ
                ch == 'أ' || ch == 'إ' || ch == 'آ' -> sb.append('ا')
                ch == 'ة' -> sb.append('ه')
                ch == 'ى' -> sb.append('ي')
                ch == 'ؤ' -> sb.append('و')
                ch == 'ئ' -> sb.append('ي')
                else -> sb.append(ch)
            }
        }
        return sb.toString()
    }

    fun normalized(raw: String): String = normalizeArabic(normalizeLatin(raw))

    /** Stable fingerprint of a comment for duplicate detection. */
    fun fingerprint(raw: String): String {
        val cleaned = normalized(raw)
            .map { ch ->
                when {
                    ch.isLetterOrDigit() || ch in '\u0600'..'\u06FF' -> ch
                    else -> ' '
                }
            }
            .joinToString("") { it.toString() }
            .replace(Regex("\\s+"), " ")
            .trim()
        return cleaned
    }

    fun countArabicScript(raw: String): Int =
        raw.count { it in '\u0600'..'\u06FF' && it.isLetter() }

    fun countAccentedLatin(raw: String): Int =
        raw.count { it.lowercaseChar() in accentMap }

    fun tokens(rawNormalized: String): List<String> =
        rawNormalized.split(Regex("[^\\p{L}\\p{N}]+")).filter { it.length > 1 }
}
