// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import com.efe.altyazitr.steady.ButtonNames

/**
 * The last few lines said in the game, given to Gemini so that "he", "it" and the tone are understood, as
 * talk_context.py on the computer. Only lines of talks go in, never menus or the line itself; it lives in memory only
 * and starts empty with every game and every start.
 */
class TalkContext {
    private val lines = ArrayList<String>()

    @Synchronized fun add(text: String) {
        // a single word ("OK", "Continue") or a button says nothing about the talk
        val words = text.split(Regex("\\s+")).count { w -> w.count { it.isLetter() } >= 2 && ButtonNames.button(w.trim('[', ']')) == null }
        if (words < FEWEST_WORDS) return
        val key = squeeze(text)
        // the same line again, or a line that grew from it ("We need to" -> "We need to find the boat.")
        lines.removeAll { key.startsWith(squeeze(it)) }
        lines.add(text.trim())
        while (lines.size > MOST_LINES) lines.removeAt(0)
    }

    /** The newest lines that fit in MOST_CHARS, without the ones being translated now. */
    @Synchronized fun lines(leaving: List<String> = emptyList()): List<String> {
        val left = leaving.map(::squeeze).toSet()
        val kept = ArrayList<String>()
        var room = MOST_CHARS
        for (line in lines.filter { squeeze(it) !in left }.asReversed()) {
            if (line.length > room) break
            kept.add(0, line)
            room -= line.length
        }
        return kept
    }

    @Synchronized fun clear() = lines.clear()

    companion object {
        const val MOST_LINES = 4
        const val MOST_CHARS = 500
        const val FEWEST_WORDS = 2
        const val HEAD = "Önceki satırlar (yalnız bağlam için; bunları çevirme, cevaba katma):"

        /** The question: the earlier lines apart from what is to be translated. */
        fun question(asked: String, lines: List<String>): String =
            if (lines.isEmpty()) asked else (listOf(HEAD) + lines.map { "- $it" } + listOf("Çevrilecek liste:", asked)).joinToString("\n")
    }
}
