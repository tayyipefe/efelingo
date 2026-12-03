package com.efe.altyazitr

import java.util.Locale
import java.util.zip.CRC32

/** The number Unreal Engine keeps for a text. */
fun fingerprint(text: String): Long {
    val bytes = java.io.ByteArrayOutputStream(text.length * 4)
    var at = 0
    while (at < text.length) {
        val c = text.codePointAt(at)
        for (shift in 0..24 step 8) bytes.write(c shr shift and 255)
        at += Character.charCount(c)
    }
    return CRC32().apply { update(bytes.toByteArray()) }.value
}

/** Turkish of a translation patch, found by the number of the English. The laptop sends it. */
class PatchTexts(private val texts: Map<Long, String> = emptyMap()) {
    val size get() = texts.size

    fun find(english: String): String? {
        if (texts.isEmpty()) return null
        val seen = english.trim().replace('\u2018', '\'').replace('\u2019', '\'').replace("\u2026", "...").replace(SPACES, " ")
        if (seen.length < 2) return null
        if (seen.any(Char::isLetter) && seen == seen.uppercase(Locale.ROOT)) {
            // the game itself turns titles into capitals
            val small = seen.lowercase(Locale.ROOT)
            val titled = small.split(' ').joinToString(" ") { it.replaceFirstChar(Char::uppercaseChar) }
            for (form in listOf(seen, titled, small.replaceFirstChar(Char::uppercaseChar), small)) {
                texts[fingerprint(form)]?.let { return it.uppercase(Locale.forLanguageTag("tr")) }
            }
            return null
        }
        for (form in listOf(seen, "$seen ", seen.replace('\'', '\u2019'), seen.replace("...", "\u2026"))) {
            texts[fingerprint(form)]?.let { return it }
        }
        if (seen.length !in SHORTEST..LONGEST) return null
        return repairs(seen).firstNotNullOfOrNull { texts[fingerprint(it)] }
    }

    /** Only what reading gets wrong most: with many more tries a number would fit by chance. */
    private fun repairs(text: String) = sequence {
        val bare = text.trimEnd('.', '!', '?', ',', ' ')
        for (end in listOf(".", "!", "?", "", ",", "...")) yield(bare + end)
        for (i in text.indices) {
            val c = text[i]
            if (c == ' ') yield(text.removeRange(i, i + 1)) else if (i > 0) yield(text.substring(0, i) + " " + text.substring(i))
            LOOKALIKE[c]?.forEach { yield(text.replaceRange(i, i + 1, it.toString())) }
        }
    }

    companion object {
        private const val SHORTEST = 8
        private const val LONGEST = 220
        private val SPACES = Regex("\\s+")
        private val LOOKALIKE = mapOf('l' to "I1i", 'I' to "l1", '1' to "lI", '0' to "Oo", 'O' to "0", 'i' to "l", '.' to ",", ',' to ".")

        /** One text a row: number, tab, Turkish with \n written as two letters. */
        fun parse(text: String): Map<Long, String> = text.lineSequence().mapNotNull { row ->
            val tab = row.indexOf('\t')
            val number = if (tab > 0) row.substring(0, tab).toLongOrNull() else null
            number?.let { it to row.substring(tab + 1).replace("\\n", "\n") }
        }.toMap()
    }
}
