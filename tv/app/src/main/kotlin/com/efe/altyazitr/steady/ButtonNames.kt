// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr.steady

/**
 * The controller's buttons in a text (R1, L2, R3, ✕, ○, △, □): in every game they stay as they are, never translated
 * ("R3 Meditate" is "R3 Meditasyon yap", not "tr3 ..."), and they are drawn in a colour of their own.
 */
object ButtonNames {
    /** A text split round the buttons in front of its words ("L1 + R1 Spartan Rage"); only [body] is translated. */
    data class Parts(val lead: String, val body: String)

    /** A piece of a text to draw: a button, or the words between buttons. */
    data class Piece(val text: String, val button: Boolean)

    private const val SHAPES = "✕×✖⨯○◯●□▢◻■△▲"
    private val bracketIcons = mapOf("[]" to "□", "()" to "○")
    private val joins = setOf("+", "/", "&")
    private val spaces = Regex("\\s+")

    /** A stick or shoulder button, with at most a crumb of its picture stuck to it: "R3", "tR3", "(L2)", "R2:". */
    private val stick = Regex("^[^\\p{L}\\p{N}]{0,2}\\p{Ll}?([RL][1-3])[^\\p{L}\\p{N}]{0,2}$")

    /** Where a button stands in a Turkish text: a stick button (a suffix may follow, "R2'yi"), ✕ written "X", a shape. */
    private val mark = Regex("(?<![\\p{L}\\p{N}])(?:[RL][1-3](?!\\p{N})|X(?![\\p{L}\\p{N}]))|[$SHAPES]")

    /** The button [token] stands for, written as the games write it; null for a word. */
    fun button(token: String): String? {
        bracketIcons[token]?.let { return it }
        if (token.length == 1 && (token[0] in SHAPES || token == "X")) return token
        return stick.find(token)?.groupValues?.get(1)
    }

    /** The buttons in front of [text]'s words, and the words. A text that is only buttons has no words. */
    fun split(text: String): Parts {
        val tokens = text.trim().split(spaces).filter { it.isNotEmpty() }
        val lead = mutableListOf<String>()
        var taken = 0
        for ((n, token) in tokens.withIndex()) {
            val name = button(token)
            if (name != null) {
                lead += name
                taken = n + 1
            } else if (token in joins && lead.isNotEmpty()) {
                lead += token
            } else {
                break
            }
        }
        val names = lead.dropLastWhile { it in joins }
        if (names.isEmpty()) return Parts("", text.trim())
        return Parts(names.joinToString(" "), tokens.drop(taken).joinToString(" "))
    }

    /** [turkish] with the stick buttons of [english] written as the game writes them ("r2'yi" → "R2'yi", "tr3" → "R3"). */
    fun keep(english: String, turkish: String): String {
        var out = turkish
        val sticks = english.split(spaces).mapNotNull(::button).filter { it.length == 2 }.distinct()
        for (name in sticks) out = Regex("(?<![\\p{L}\\p{N}])\\p{L}?(?i:$name)(?!\\p{N})").replace(out, name)
        return out
    }

    /** Where the buttons stand in [text], to give them their own colour. */
    fun marks(text: String): List<IntRange> = mark.findAll(text).map { it.range }.toList()

    /** [text] in pieces of words and buttons, in order; together they make the text again. */
    fun pieces(text: String): List<Piece> {
        val out = mutableListOf<Piece>()
        var at = 0
        for (range in marks(text)) {
            if (range.first > at) out += Piece(text.substring(at, range.first), false)
            out += Piece(text.substring(range), true)
            at = range.last + 1
        }
        if (at < text.length || out.isEmpty()) out += Piece(text.substring(at), false)
        return out
    }
}
