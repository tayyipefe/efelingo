package com.efe.altyazitr

import java.text.Normalizer
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/** A place on the picture; every value is a share of the picture (0..1). */
data class Box(val x: Float, val y: Float, val w: Float, val h: Float) {
    val right get() = x + w
    val bottom get() = y + h
    val centerX get() = x + w / 2
    val centerY get() = y + h / 2

    fun union(o: Box): Box {
        val left = min(x, o.x)
        val top = min(y, o.y)
        return Box(left, top, max(right, o.right) - left, max(bottom, o.bottom) - top)
    }

    /** Share of the smaller box that lies in the other one. */
    fun overlap(o: Box): Float {
        val wide = min(right, o.right) - max(x, o.x)
        val tall = min(bottom, o.bottom) - max(y, o.y)
        if (wide <= 0 || tall <= 0) return 0f
        return wide * tall / max(1e-9f, min(w * h, o.w * o.h))
    }
}

data class Line(val text: String, val box: Box)

const val TALK_LOW = 0.58f          // talks have their middle below this part of the picture
const val TALK_OFF_CENTER = 0.2f    // and at most this far from its middle
private const val MANY_WORDS = 4    // words that make a sentence even without punctuation
private const val PIECE_GAP = 3f    // line heights between two pieces of one row
private const val ROW_GAP = 1.3f    // line heights between two rows of one talk
private const val SAME_SIZE = 1.7f  // how much the letter heights of one talk may differ

private val SPEAKER = Regex("""^([A-Z][\w'’.\-]*(?: [A-Z0-9][\w'’.\-]*){0,2}):\s+(\S.*)$""", RegexOption.DOT_MATCHES_ALL)
private val CAPS_SPEAKER = Regex(
    """^([A-Z][A-Z0-9'’.\-]{1,20}(?: [A-Z0-9][A-Z0-9'’.\-]{0,20}){0,2})\s+(?:[-–—]\s?[-–—]\s*|[-–—]\s+)(\S.*)$""",
    RegexOption.DOT_MATCHES_ALL)
/** The same when the reading lost the spaces around the dash; a small letter tells it from names like AT-ST. */
private val TIGHT_SPEAKER = Regex("""^([A-Z][A-Z0-9'’.]{1,20})\s*[-–—]\s*((?:I|[A-Z]['’]?[a-z])\S*\s.*)$""", RegexOption.DOT_MATCHES_ALL)
private val END = Regex("""[.!?,…:;\-–—]['"”’)]*$""")
private val LOWER = Regex("[a-z]")
private val WORD = Regex("[A-Za-z]{2}")
private val MARKS = Regex("\\p{M}+")

fun splitSpeaker(text: String): Pair<String?, String> {
    val match = SPEAKER.find(text) ?: CAPS_SPEAKER.find(text) ?: TIGHT_SPEAKER.find(text) ?: return null to text
    return match.groupValues[1] to match.groupValues[2]
}

/** Only plain letters and digits: spaces and accents are what reading gets wrong most. */
fun squeeze(text: String): String =
    MARKS.replace(Normalizer.normalize(text.lowercase(), Normalizer.Form.NFKD), "")
        .filter { it in 'a'..'z' || it in '0'..'9' }

/** 1 for equal texts, 0 for texts without a common letter. */
fun similarity(a: String, b: String): Float {
    if (a.isEmpty() && b.isEmpty()) return 1f
    val one = a.lowercase()
    val two = b.lowercase()
    var above = IntArray(two.length + 1)
    for (c in one) {
        val row = IntArray(two.length + 1)
        for (j in two.indices) row[j + 1] = if (c == two[j]) above[j] + 1 else max(above[j + 1], row[j])
        above = row
    }
    return 2f * above[two.length] / (one.length + two.length)
}

private val NEGATIONS = setOf("not", "no", "never")
/** Contractions written without their apostrophe, as reading often leaves them. */
private val BARE_NEGATIONS = setOf(
    "cant", "dont", "wont", "isnt", "arent", "didnt", "doesnt", "wasnt", "werent", "havent", "hasnt", "hadnt",
    "shouldnt", "wouldnt", "couldnt", "aint", "mustnt", "neednt",
)
private val CLOSING = "\"'”’»)]"

private fun negations(text: String): Int =
    text.lowercase().replace('’', '\'').split(Regex("[^a-z']+")).count { word ->
        val bare = word.trim('\'')
        bare in NEGATIONS || bare in BARE_NEGATIONS || bare.endsWith("n't")
    }

/** The "?" and "!" that end the text. */
private fun finalMarks(text: String): Set<Char> =
    text.trim().trimEnd { it in CLOSING }.takeLastWhile { it in ".!?…" }.filter { it == '?' || it == '!' }.toSet()

/** A reread that says something else: a negation or a final "?"/"!" came or went. Spelling noise alone is no change. */
fun meaningChanged(old: String, new: String): Boolean =
    negations(old) != negations(new) || finalMarks(old) != finalMarks(new)

private val TURKISH_ONLY = "ğşıĞŞİ".toSet()

fun looksTurkish(text: String): Boolean = text.count { it in TURKISH_ONLY } >= 2

private fun inTalkArea(box: Box) =
    box.centerY > TALK_LOW && abs(box.centerX - 0.5f) < TALK_OFF_CENTER

fun isTalk(text: String, box: Box): Boolean {
    if (!inTalkArea(box)) return false
    val (speaker, body) = splitSpeaker(text)
    if (!LOWER.containsMatchIn(body)) return false   // labels are written in capitals
    if (speaker != null) return true
    val words = body.split(Regex("\\s+")).filter { WORD.containsMatchIn(it) || it == "I" || it == "a" }
    return words.size >= MANY_WORDS || words.isNotEmpty() && END.containsMatchIn(body.trim())
}

/** A text of the screen translated as one: a row, or the wrapped lines of one text; [lineHeight] of one line. */
data class Block(val text: String, val box: Box, val lineHeight: Float)

/** The rows of a whole screen, the wrapped lines of one text joined: a sentence is translated whole, a menu item alone. */
internal fun blocks(lines: List<Line>): List<Block> {
    class Open(var text: String, var box: Box, var last: Line, var heights: Float, var count: Int)
    val open = mutableListOf<Open>()
    for (row in rows(lines)) {
        val into = open.firstOrNull { wraps(it.last, row) }
        if (into == null) {
            open += Open(row.text, row.box, row, row.box.h, 1)
            continue
        }
        val text = into.text
        into.text = if (text.length > 1 && text.endsWith('-') && text[text.length - 2].isLetter()) text.dropLast(1) + row.text else "$text ${row.text}"
        into.box = into.box.union(row.box)
        into.last = row
        into.heights += row.box.h
        into.count++
    }
    return open.map { Block(it.text, it.box, it.heights / it.count) }
}

/** [next] goes on with [above]: a long line, a next one just under it, of the same size and over the same place. */
private fun wraps(above: Line, next: Line): Boolean {
    if (above.text.trim().split(Regex("\\s+")).size < 4) return false
    val low = min(above.box.h, next.box.h)
    if (max(above.box.h, next.box.h) > 1.3f * low) return false
    val gap = next.box.y - above.box.bottom
    if (gap < -0.3f * low || gap > 0.6f * low) return false
    return min(above.box.right, next.box.right) - max(above.box.x, next.box.x) >= 0.5f * min(above.box.w, next.box.w)
}

/** Pieces that stand next to each other become rows, from top to bottom. */
internal fun rows(lines: List<Line>): List<Line> {
    val rows = mutableListOf<MutableList<Line>>()
    for (line in lines.sortedBy { it.box.centerY }) {
        val row = rows.lastOrNull()?.takeIf { abs(it[0].box.centerY - line.box.centerY) < 0.5f * min(it[0].box.h, line.box.h) }
        if (row != null) row += line else rows += mutableListOf(line)
    }
    val out = mutableListOf<Line>()
    for (row in rows) {
        var run: Line? = null
        for (piece in row.sortedBy { it.box.x }) {
            val last = run
            // heights are shares of the picture height, so a wide picture needs the ratio 16:9
            run = if (last != null && piece.box.x - last.box.right < PIECE_GAP * last.box.h * 9f / 16f) {
                Line("${last.text} ${piece.text}", last.box.union(piece.box))
            } else {
                last?.let { out += it }
                piece
            }
        }
        run?.let { out += it }
    }
    return out
}

/** What is said on the screen right now; two speakers are two parts. */
fun joinTalks(lines: List<Line>): List<Line> {
    val centered = rows(lines.filter { it.text.any(Char::isLetter) }).filter { inTalkArea(it.box) }
    val groups = mutableListOf<MutableList<Line>>()
    for (row in centered) {
        val group = groups.lastOrNull()
        val above = group?.last()
        val near = above != null && row.box.y - above.box.bottom < ROW_GAP * above.box.h &&
            max(row.box.h, above.box.h) < SAME_SIZE * min(row.box.h, above.box.h)
        if (group != null && near && splitSpeaker(row.text).first == null) group += row else groups += mutableListOf(row)
    }
    return groups.flatMap { g ->
        if (isMenu(g)) g
        else listOf(Line(g.joinToString(" ") { it.text.trim() }.replace(Regex("\\s+"), " "), g.map { it.box }.reduce(Box::union)))
    }.filter { isTalk(it.text, it.box) }
}

/**
 * Rows of a menu one under the other ("Continue", "New Game", "Quit to Desktop"): short, each starting with a capital,
 * none ending like speech. They are no talk together; the whole screen translates them one by one.
 */
private fun isMenu(rows: List<Line>): Boolean = rows.size >= 2 && rows.all { row ->
    val text = row.text.trim()
    text.split(Regex("\\s+")).size <= 3 && text.first().isUpperCase() && !END.containsMatchIn(text)
}

/** Tells whether a picture, given as small gray cells, differs from the last changed one. */
class ChangeWatch(private val threshold: Float = 10f) {
    private var last: FloatArray? = null

    fun changed(cells: FloatArray): Boolean {
        val old = last
        // the largest difference is used: one new word barely moves the average
        if (old != null && old.size == cells.size && cells.indices.all { abs(cells[it] - old[it]) < threshold }) return false
        last = cells.copyOf()
        return true
    }

    fun forget() { last = null }
}
