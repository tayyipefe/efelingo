// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

/** Knows the games' controller hints: "R2 Swing", "L1 + R1 Spartan Rage", "△ Pick up", "Press ✕ to jump". */
object ButtonPrompts {
    private val buttons = setOf(
        "r1", "r2", "r3", "l1", "l2", "l3", "options", "touchpad",
        "✕", "×", "⨯", "✖", "○", "◯", "●", "□", "▢", "◻", "■", "△", "▲", "δ", "⨂",
    )
    /** A word that is only brackets is a button read as text: □ "[]", ○ "()". */
    private val bracketIcons = mapOf("[]" to "□", "()" to "○")
    /** Buttons that reading may turn into letters; they count only in a hint's shape. */
    private val lookalikes = setOf("X", "O")
    private val verbs = setOf("press", "hold", "tap", "push", "use", "mash", "release")
    private val separators = Regex("[ \\t+/]+")
    private const val BRACKETS = "()[]{}<>「」"

    private fun isButton(token: String) = token.lowercase() in buttons

    fun isPrompt(line: String): Boolean {
        val tokens = line.split(separators).map { bracketIcons[it] ?: it.trim { c -> c in BRACKETS } }.filter { it.isNotEmpty() }
        if (tokens.isEmpty()) return false
        val first = tokens[0]
        val words = tokens.count { !isButton(it) && it.any { c -> c.isLetter() } }
        if (isButton(first)) return words <= 5
        if (isButton(tokens.last()) && words <= 4 && !endsSentence(line)) return true
        if (first in lookalikes && tokens.size in 2..4 && tokens[1][0].isUpperCase() && !endsSentence(line)) return true
        // "A Turn Off": △ read as "A". Every word after it starts with a capital ("A little help" is speech); a line in
        // capitals only ("A LIBERTY CITY MEMOIR") is a title.
        if (first == "A" && tokens.size in 2..4 && !endsSentence(line) &&
            tokens.drop(1).all { it[0].isUpperCase() } && line.any { it.isLowerCase() }) return true
        if (first.lowercase() in verbs && tokens.size in 2..10 && (isButton(tokens[1]) || tokens[1] in lookalikes)) return true
        return isIconPrompt(tokens, line) || isGlyphPrompt(line) || isGlyphBar(line) || isColonGlyphPrompt(line) ||
            isColonActionPrompt(line)
    }

    /**
     * A button stuck to a colon: at the line's start or after a space at most two characters (three at the start), then
     * a colon without a space and a capital ("A:Rest", "):Marker", "L :Map", ":Zoom", "Ove :Back").
     */
    private val colonMark = Regex("""^[^\s:]{3}\s?:(?=\p{Lu})|(?:^|(?<=\s))(?:[^\s:]{1,2}\s?)?:(?=\p{Lu})""")

    /** A button read as a letter stuck to the action's first letter ("ATouch grace": Xbox Ⓐ). */
    private val gluedGlyph = Regex("""^[AXYB](?=\p{Lu}\p{Ll}{2,}(?:\s|$))""")

    /**
     * Elden Ring: "Ⓐ:Rest at site of grace" read with the button as one letter stuck to the colon and the action
     * ("A:Rest at site of grace", "O :Remove"), sometimes to the action's first letter ("ATouch grace"), and a bar of
     * several "button :Action" pairs on one line. A hint: a button trace right before a capital at the line's start with
     * at most six words, at least two traces (a bar), one trace inside the line after a cut word in small letters, or
     * A/X/Y/B stuck to the action's capital. A sentence end, ?/!, a quote, or a speaker's name with a space after the
     * colon ("O: Listen to me") is no hint.
     */
    internal fun isColonActionPrompt(line: String): Boolean {
        val trimmed = line.trim()
        if (trimmed.any { it in "!?\"“”" } || endsSentence(trimmed)) return false
        val marks = colonMark.findAll(trimmed).toList()
        val words = withoutColonGlyphs(trimmed).split(Regex("\\s+")).filter { word -> word.any { it.isLetter() } }
        // a bar may start with a letter crumb of the button ("ck O:Remove A:Switch view")
        if (marks.size >= 2) return words.size in 1..16
        if (words.isEmpty() || words.size > 6) return false
        val upper = words[0][0].isUpperCase()
        // one trace not at the line's start follows a cut word in small letters ("t view :Help")
        if (marks.size == 1) return if (marks[0].range.first == 0) upper else !upper
        return upper && gluedGlyph.containsMatchIn(trimmed) && trimmed.none { it in ",;:" }
    }

    /** The line without the button traces stuck to colons or to the action ("A:Rest at site" → "Rest at site"). */
    internal fun withoutColonGlyphs(line: String): String {
        val trimmed = line.trim()
        var text = colonMark.replace(trimmed, " ")
        if (text == trimmed) text = gluedGlyph.replace(trimmed, "")
        return text.split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")
    }

    private val colonGlyph = Regex("""^[^\s:]\s*:\s*\p{Lu}[\p{Lu}'’\-]+(?:\s+\p{Lu}[\p{Lu}'’\-]*){0,5}$""")

    /**
     * "◯ : SPEAK WITH DAISY" with the button read as one character ("O :SPEAK WITH DAISY", "e: LISTEN"): one character,
     * a colon and at most six words in capitals. A speaker's name has two letters or more and stays.
     */
    internal fun isColonGlyphPrompt(line: String): Boolean = colonGlyph.matches(line.trim())

    /**
     * Lies of P: the buttons of a bar stand inside the line too, read as bracketed letters or digits ("(U) Equip (O
     * Unequip Rotate (e) Charactc"), button names ("Rotate R3 Character") or single letters ("Back D U Next"). A button:
     * a button name, one bracketed character, two bracketed capitals or digits ("(U)", "IP]", "R2)"), a single capital
     * other than "A"/"I", and "•" (at least two of the last two kinds). With all other words starting with a capital, at
     * most three between buttons, at most eight in all, and no sentence end, speaker or quote, the line is a bar. A
     * bracketed button followed by a verb and at most five words is a hint too ("(8) Press the button").
     */
    internal fun isGlyphBar(line: String): Boolean {
        if (endsSentence(line)) return false
        val raw = line.split(Regex("\\s+")).filter { it.isNotEmpty() }
        if (raw.size < 2) return false
        var strong = 0
        var weak = 0
        var words = 0
        var run = 0
        var instruction = false
        for (token in raw) {
            val core = token.filter { it.isLetterOrDigit() }
            if (core.isEmpty()) {
                if ('•' in token) weak++
                continue
            }
            val bracketed = token.any { it in BRACKETS }
            if (isButton(core) || bracketed && (core.length == 1 || core.length == 2 && core.none { it.isLowerCase() })) {
                strong++
                run = 0
                continue
            }
            if (core.length == 1 && !bracketed) {
                if (core[0].isDigit()) continue
                if (core[0].isUpperCase() && core != "A" && core != "I") {
                    weak++
                    run = 0
                    continue
                }
            }
            if (token.any { it in "!?\"“”:" }) return false
            if (words == 0 && strong > 0 && weak == 0 && core.lowercase() in verbs) instruction = true
            if (!instruction && !token[0].isUpperCase()) return false
            words++
            run++
            if (if (instruction) words > 5 else run > 3 || words > 8) return false
        }
        return words > 0 && (strong > 0 || weak >= 2)
    }

    /**
     * The one-character reading of a button: a bracketed character ("(8)", "(8", "x)", "(A)"), one like ✕/○ ("X'", "8",
     * "0", "o") or a stick letter ("R Scroll", "L"). The article "A", "I" and other digits ("1 can do that") are none.
     */
    internal fun isGlyphRemnant(token: String): Boolean {
        val bracketed = token.any { it in BRACKETS }
        val core = token.trim { it in BRACKETS || it in "'’‘`.,;" }
        if (core.isEmpty()) return bracketed
        if (core.length != 1) return false
        val c = core[0]
        return bracketed || c in "08xXoORL" || (c == 'i' && token.length == 1)
    }

    /**
     * Lies of P: "✕ Investigate" read as "(8) Investigate", "X' Investigate", "i x) Investigate". At most two remnants
     * ([isGlyphRemnant]) at the start or one bracketed at the end, then at most three words starting with a capital and
     * not with a verb (or at most six that all start with a capital: "0 Disagree Language Settings R Scroll"), without
     * a sentence end, speaker or quote: a hint.
     */
    internal fun isGlyphPrompt(line: String): Boolean {
        if (line.any { it in "!?\"“”:" } || endsSentence(line)) return false
        val raw = line.split(Regex("\\s+")).filter { it.isNotEmpty() }
        if (raw.size < 2) return false
        var lead = 0
        while (lead < minOf(2, raw.size - 1) && isGlyphRemnant(raw[lead])) lead++
        val trail = if (lead == 0 && raw.last().any { it in "()[]" } && isGlyphRemnant(raw.last())) 1 else 0
        if (lead + trail == 0) return false
        val words = raw.subList(lead, raw.size - trail).filter { t -> t.any { it.isLetter() } }
        if (words.isEmpty() || raw[lead].none { it.isLetter() } || !words[0][0].isUpperCase() || words[0].lowercase() in verbs)
            return false
        return words.size <= 3 || (words.size <= 6 && words.all { it[0].isUpperCase() })
    }

    private val connectors = setOf("and", "or")
    /** Short English words in capitals are no button remnant ("HOLD ON TO IT"). */
    private val shortWords = setOf("on", "up", "it", "in", "at", "out", "off", "me", "us", "him", "her", "my", "an", "the", "you", "its")
    /** After "to" one of these instead of an action makes speech ("Hold to your course"). */
    private val objects = setOf(
        "the", "a", "an", "my", "your", "his", "her", "our", "their", "me", "you", "him", "them", "us", "it", "this", "that",
    )

    /**
     * What reading leaves of a button's picture: no letters ("@", "•", "9"), one character ("D", "i"; not "a"), a button
     * name, "and"/"or", or at most three characters with a capital ("LI", "RE", "Rd", "RB").
     */
    private fun isIconRemnant(token: String): Boolean {
        if (token.none { it.isLetter() } || isButton(token) || token in lookalikes || token.lowercase() in connectors) return true
        if (token.length == 1) return token != "a"
        return token.length <= 3 && token.any { it.isUpperCase() } && token.lowercase() !in shortWords
    }

    /**
     * GTA 6: in "Press/Hold/Use ... to ..." the button is a picture; reading skips it ("Press  to open the map") or
     * makes letters and marks of it ("Press @ to", "Hold I LI to", "Press [RB] to take cover"). At most three remnants
     * between the verb and "to"; a line with "!", "?", a quote or a speaker (":") and one with an object after "to"
     * instead of an action ("Hold to your course") is speech.
     */
    private fun isIconPrompt(tokens: List<String>, line: String): Boolean {
        if (line.any { it in "!?\"“”:" }) return false
        val all = tokens.dropWhile { token -> token.none { it.isLetter() } }
        if (all.size < 3 || all[0].lowercase() !in verbs) return false
        val to = (1 until all.size).firstOrNull { all[it].lowercase() == "to" } ?: return false
        if (to > 4 || !all.subList(1, to).all(::isIconRemnant)) return false
        val next = all.drop(to + 1).firstOrNull { token -> token.any { it.isLetter() } } ?: return false
        return all.size - to - 1 <= 10 && next.lowercase() !in objects
    }

    /**
     * An interaction or HUD label: at most three words, no small letter (at least one capital), no sentence end
     * ("TAKE AMMO PACK (0/3)", "• ADD TO TRUNK", "BENCH PRESS"). Speech has small letters or ends with a mark ("Yes.",
     * "OKAY.", "WHAT?"); text without letter case is left alone. Meant for a line read on its own.
     */
    fun isActionLabel(line: String): Boolean {
        val words = line.split(Regex("\\s+")).count { word -> word.any { it.isLetter() } }
        return words in 1..3 && line.any { it.isUpperCase() } && line.none { it.isLowerCase() } && !endsSentence(line)
    }
}
