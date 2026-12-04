// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import com.efe.altyazitr.splitSpeaker
import java.util.Locale

/** A subtitle is given to the machine sentence by sentence; speaker labels and dialogue dashes are not touched. */
object Sentences {
    /** A piece to translate, or a separator or label that stays as it is. */
    data class Piece(val text: String, val translate: Boolean)

    // A label at the start of a line or sentence: a name of up to three words and a colon. Either all capitals
    // ("ATREUS:", "OLD MAN:") or every word starting with a capital ("Kratos:", "Mimir Head:").
    private val speakerLabel = Regex(
        "^(?<label>(?<name>\\p{Lu}[\\p{Lu}\\d'’.\\-]+(?:[ ]\\p{Lu}[\\p{Lu}\\d'’.\\-]*){0,2}|\\p{Lu}\\p{Ll}[\\p{L}'’.\\-]*(?:[ ]\\p{Lu}[\\p{L}'’.\\-]*){0,2}):)(?:\\s+|$)"
    )

    /** Game headings that start with a capital and end with a colon but are no names; these are translated. */
    private val notNames = setOf(
        "note", "warning", "tip", "hint", "objective", "objectives", "quest", "goal", "new", "reward", "rewards",
        "location", "chapter", "mission", "task", "tutorial", "update", "info", "status", "level", "controls",
        "press", "hold", "tap", "remember", "example", "question", "answer", "result", "results", "time",
        "listen", "look", "wait", "okay", "ok", "well", "so", "yes", "no", "now", "then", "and", "but",
    )

    private val dialogueDash = Regex("^(?<dash>[-–—]+)\\s*")
    // The end of a sentence: . ! ? … then closing quotes or brackets and a space. Java's look-behind needs a bounded
    // length; ten characters are enough for the closers.
    private val sentenceGap = Regex("(?<=[.!?…][\"'”’)\\]]{0,10})\\s+")
    private val whitespace = Regex("\\s+")

    /** Abbreviations after whose dot the sentence goes on ("Mr. Smith"). */
    private val abbreviations = setOf(
        "mr", "mrs", "ms", "dr", "st", "jr", "sr", "prof", "mt", "vs", "etc", "e.g", "i.e", "lt", "sgt", "capt", "gen", "col",
    )

    /** The sentences of [text], without labels and separators. */
    fun split(text: String): List<String> = pieces(text).filter { it.translate }.map { it.text }

    /** The name in a label piece ("ATREUS: " → "ATREUS"); null for any other piece. */
    fun labelName(piece: Piece): String? =
        if (!piece.translate && piece.text.endsWith(": ")) piece.text.dropLast(2) else null

    /** The speaker label at the start of a line; one-word headings ("Note:", "Objective:") are no names. */
    private fun speakerLabel(text: String): MatchResult? {
        val match = speakerLabel.find(text) ?: return null
        val name = match.groups["name"]!!.value
        return if (!name.contains(' ') && name.lowercase(Locale.ROOT) in notNames) null else match
    }

    fun pieces(text: String): List<Piece> {
        val pieces = mutableListOf<Piece>()
        val block = StringBuilder()
        var pendingSeparator = ""
        fun flushBlock() {
            if (block.isEmpty()) return
            if (pendingSeparator.isNotEmpty()) pieces.add(Piece(pendingSeparator, false))
            addBlock(pieces, block.toString())
            block.clear()
            pendingSeparator = "\n"
        }
        for (raw in text.replace("\r\n", "\n").split('\n')) {
            val line = raw.trim()
            if (line.isEmpty()) continue
            // A line with a label or a dash is a new talk; other lines are the wrap of the one above and are joined.
            val named = speakerLabel(line) != null || splitSpeaker(line).first != null
            if (named || dialogueDash.containsMatchIn(line) || startsReply(line, block.toString())) flushBlock()
            if (block.isNotEmpty()) block.append(' ')
            block.append(line)
        }
        flushBlock()
        return pieces
    }

    /**
     * A line that starts with a capital below a line that ended its sentence is another speaker's reply: games show two
     * speakers one below the other. A wrap that goes on in small letters and an abbreviation ("Mr.") are joined.
     */
    internal fun startsReply(line: String, block: String): Boolean {
        if (block.isEmpty()) return false
        val end = block.trim().trimEnd('"', '\'', '”', '’', ')', ']')
        // a talk that was cut off ("Yeah, maybe we can-") is answered too; a split word ("rein-") goes on
        val interrupted = end.length >= 2 && end.last() in "-–—" && !end[end.length - 2].isWhitespace()
        if (end.isEmpty() || (!interrupted && end.last() !in ".!?…") || endsWithAbbreviation(end)) return false
        val start = line.trimStart('"', '\'', '“', '‘', '¿', '¡')
        if (start.isEmpty()) return false
        if (start[0].isUpperCase()) return true
        // after a whole sentence a wrap does not start in small letters: it is the other speaker going on
        return start[0].isLowerCase() && !interrupted && endsWithWord(end)
    }

    /** The line ends with a plain word and one ". ! ?" ("Manifestick.", "okay?"; not "...", "p.m."). */
    private fun endsWithWord(end: String): Boolean {
        if (end.length < 3 || end.last() !in ".!?") return false
        val word = end.substring(end.lastIndexOf(' ') + 1, end.length - 1)
        return word.length >= 2 && word.all { it.isLetter() || it == '\'' || it == '’' } && word.lowercase(Locale.ROOT) !in abbreviations
    }

    private fun addBlock(pieces: MutableList<Piece>, original: String) {
        var block = whitespace.replace(original, " ")
        dialogueDash.find(block)?.let { dash ->
            pieces.add(Piece(dash.groups["dash"]!!.value + " ", false))
            block = block.substring(dash.value.length)
        }
        var first = true
        for (sentence in splitSentences(block)) {
            if (!first) pieces.add(Piece(" ", false))
            first = false
            var body = sentence
            speakerLabel(body)?.let { label ->
                pieces.add(Piece(label.groups["label"]!!.value + " ", false))
                body = body.substring(label.value.length)
            }
            if (body.isNotEmpty()) pieces.add(Piece(body, body.any { it.isLetter() }))
        }
    }

    private fun splitSentences(block: String): List<String> {
        val result = mutableListOf<String>()
        var start = 0
        for (gap in sentenceGap.findAll(block)) {
            val candidate = block.substring(start, gap.range.first)
            val after = gap.range.last + 1
            val next = if (after < block.length) block[after] else '\u0000'
            // "wait... what" going on in small letters and abbreviations do not end a sentence
            if (next.isLowerCase() || endsWithAbbreviation(candidate)) continue
            result.add(candidate)
            start = after
        }
        if (start < block.length) result.add(block.substring(start))
        return result
    }

    private fun endsWithAbbreviation(sentence: String): Boolean {
        if (!sentence.endsWith('.')) return false
        val word = sentence.substring(sentence.lastIndexOf(' ') + 1, sentence.length - 1)
        // one capital letter is an initial ("J. R. R.")
        return (word.length == 1 && word[0].isUpperCase()) || word.lowercase(Locale.ROOT) in abbreviations
    }

    /**
     * An all-capitals sentence ("THE GATE WILL NOT HOLD.") goes in sentence case: the machine took capital words for
     * names and left them untranslated. Known [names] (lower case) keep their capital.
     */
    fun normalizeCase(sentence: String, names: Set<String> = emptySet()): String {
        var letters = 0
        for (c in sentence) {
            if (c.isLowerCase()) return sentence
            if (c.isLetter()) letters++
        }
        if (letters < 2 || !sentence.trim().contains(' ')) return sentence
        val output = StringBuilder(sentence.length)
        val word = StringBuilder()
        var startOfSentence = true
        fun flushWord() {
            if (word.isEmpty()) return
            val lower = word.toString().lowercase(Locale.ROOT)
            val capital = startOfSentence || lower == "i" || lower in names
            output.append(if (capital) lower[0].uppercaseChar() + lower.substring(1) else lower)
            startOfSentence = false
            word.clear()
        }
        for (c in sentence) {
            if (c.isLetter() || c == '\'' || c == '’') {
                word.append(c)
                continue
            }
            flushWord()
            if (c == '.' || c == '!' || c == '?' || c == '…') startOfSentence = true
            output.append(c)
        }
        flushWord()
        return output.toString()
    }
}
