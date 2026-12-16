package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.speech.tts.TextToSpeech
import android.text.TextPaint
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import java.util.Locale
import kotlin.math.abs
import kotlin.random.Random

/**
 * The Öğren page on the whole screen. "Oku" shows the game's lines one by one, each English word with its Turkish
 * meaning under it, and reads them aloud; "Sına" asks the words in turns of exercises (see [Drill]): flash cards with
 * four answers, a word heard but not shown, and five words to match with their meanings. Right answers give points
 * and count toward the daily goal and the streak ([Progress]).
 */
@SuppressLint("ViewConstructor")
class LessonView(
    context: Context,
    private val book: LessonBook,
    private val dictionary: Dictionary,
    private val progress: Progress,
    quizFirst: Boolean,
    private val done: () -> Unit,
    /** The day's goal was met just now. */
    private val goalMet: () -> Unit = {},
    /** The end of a round's "Oyuna dön"; none, only "Bir tur daha" is offered. */
    private val backToGame: (() -> Unit)? = null,
) : View(context) {
    private var quizzing = quizFirst
    private var index = book.lines().size - 1
    private var picked: String? = null
    private val spots = mutableListOf<Pair<RectF, () -> Unit>>()
    private var downX = 0f
    private var downY = 0f

    private var quiz: LessonBook.Quiz? = null
    private var chosen = -1
    private var right = 0
    private var wrong = 0
    private val recent = ArrayDeque<String>()
    private val random = Random(System.nanoTime())

    /** The kind of the exercise shown, and how many were shown in this sitting. */
    private var kind = Drill.Kind.CARD
    private var drills = 0
    /** Matching: the words and meanings, their order on each side, and how the matching goes. */
    private var match: List<Pair<String, String>>? = null
    private var leftSide: List<Int> = emptyList()
    private var rightSide: List<Int> = emptyList()
    private val matched = HashSet<Int>()
    private val missed = HashSet<Int>()
    private var selected = -1
    private var flash = -1
    private var matchStart = 0L
    private var matchSeconds = -1
    /** Said in green when the daily goal was just met or a badge was earned. */
    private var cheer = ""
    /** Kısa pratik: five exercises, then the stop with Oyuna dön and Bir tur daha. */
    private val round = Round()
    private var roundOver = false

    private var voice: TextToSpeech? = null
    private var voiceOk = false
    private var note = ""

    init {
        setBackgroundColor(FilmView.DESK)
        isFocusable = true
        isFocusableInTouchMode = true
        voice = TextToSpeech(context.applicationContext) { status ->
            val tts = voice ?: return@TextToSpeech
            if (status == TextToSpeech.SUCCESS) {
                val result = tts.setLanguage(Locale.US)
                voiceOk = result != TextToSpeech.LANG_MISSING_DATA && result != TextToSpeech.LANG_NOT_SUPPORTED
                tts.setSpeechRate(0.9f)
            }
        }
        if (quizzing) nextQuiz() else showLine(index)
    }

    /** Opens on this line of the book. */
    fun at(line: Int) {
        quizzing = false
        showLine(line)
    }

    private val u get() = height / 100f
    private fun ink(size: Float, color: Int, bold: Boolean = false) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Sketch.hand
        textSize = size * u
        this.color = color
        isFakeBoldText = bold
        style = Paint.Style.FILL_AND_STROKE
        strokeWidth = size * u * 0.018f
    }

    // drawing -----------------------------------------------------------------------------
    override fun onDraw(c: Canvas) {
        spots.clear()
        val paper = RectF(3 * u, 3 * u, width - 3 * u, height - 3 * u)
        c.drawRoundRect(paper, 1.6f * u, 1.6f * u, Sketch.fill(Sketch.PAPER).apply { setShadowLayer(2 * u, 0f, 0.8f * u, Color.argb(130, 0, 0, 0)) })
        Sketch.squares(c, RectF(paper.left + 0.6f * u, paper.top + 0.6f * u, paper.right - 0.6f * u, paper.bottom - 0.6f * u), 4.2f * u)
        c.drawLine(paper.left + 15 * u, paper.top, paper.left + 15 * u, paper.bottom, Sketch.pen(Color.parseColor("#f0a6a0"), 0.25f * u))

        val head = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.title; textSize = 6.4f * u; color = Sketch.RED }
        val title = if (quizzing) "Kelime sına" else "Kelime kelime"
        Sketch.write(c, title, paper.left + 19 * u, paper.top + 9 * u, head)
        c.drawPath(Sketch.line(paper.left + 19 * u, paper.top + 10.8f * u, paper.left + 19 * u + Sketch.measure(head, title), paper.top + 10.8f * u, 4, 0.25f * u),
            Sketch.pen(Sketch.RED, 0.35f * u))

        val close = RectF(paper.right - 22 * u, paper.top + 2.5f * u, paper.right - 3 * u, paper.top + 10.5f * u)
        button(c, close, "Kapat", Sketch.MARKER, 9, done)
        tab(c, RectF(close.left - 42 * u, close.top, close.left - 23 * u, close.bottom), "Oku", !quizzing) { if (quizzing) { quizzing = false; showLine(index) } }
        tab(c, RectF(close.left - 21 * u, close.top, close.left - 2 * u, close.bottom), "Sına", quizzing) { if (!quizzing) { quizzing = true; nextQuiz() } }

        val area = RectF(paper.left + 19 * u, paper.top + 14 * u, paper.right - 19 * u, paper.bottom - 3 * u)
        if (quizzing) drawQuiz(c, area) else drawLine(c, area, paper)
        if (note.isNotEmpty()) {
            val p = ink(2.6f, Sketch.RED)
            Sketch.write(c, note, paper.left + 19 * u, paper.bottom - 3.2f * u, p)
        }
    }

    private fun drawLine(c: Canvas, area: RectF, paper: RectF) {
        val lines = book.lines()
        if (lines.isEmpty()) {
            center(c, "Defter henüz boş.", area.centerY() - 4 * u, ink(4.4f, Sketch.BLUE, true))
            center(c, "Oyun oynarken altyazılar buraya cümle cümle yazılır; her kelimenin Türkçesi altında durur.", area.centerY() + 3 * u, ink(2.9f, Sketch.FAINT), area.width())
            return
        }
        index = index.coerceIn(0, lines.size - 1)
        val line = lines[index]
        val top = ink(2.6f, Sketch.FAINT)
        Sketch.write(c, "Cümle ${index + 1} / ${lines.size}" + (if (line.game.isNotEmpty()) "   ${line.game}" else ""), area.left, area.top + 2.4f * u, top)
        (dictionaryNote() ?: sourceNote())?.let { Sketch.write(c, it, area.right - Sketch.measure(top, it), area.top + 2.4f * u, top) }

        // the ‹ and › strips at the sides
        if (index > 0) arrow(c, RectF(paper.left + 1.5f * u, paper.top + 20 * u, paper.left + 13 * u, paper.bottom - 20 * u), -1)
        if (index < lines.size - 1) arrow(c, RectF(paper.right - 13 * u, paper.top + 20 * u, paper.right - 1.5f * u, paper.bottom - 20 * u), 1)

        drawWords(c, RectF(area.left, area.top + 7 * u, area.right, area.top + 52 * u), line)

        val label = ink(2.6f, Sketch.FAINT)
        Sketch.write(c, "Türkçesi", area.left, area.top + 57 * u, label)
        val tr = ink(3.6f, Sketch.PENCIL)
        var y = area.top + 62.5f * u
        TalkPainter.wrap(line.turkish, tr, area.width()).take(2).forEachIndexed { n, part ->
            Sketch.mark(c, RectF(area.left, y - 2 * u, area.left + Sketch.measure(tr, part), y + 0.9f * u), n + 3)
            Sketch.write(c, part, area.left, y, tr)
            y += tr.fontSpacing * 1.05f
        }

        val speak = RectF(area.left, area.bottom - 10 * u, area.left + 26 * u, area.bottom - 2 * u)
        button(c, speak, "Sesli oku", Color.parseColor("#dfe4f2"), 5) { say(line.english) }
        // a touched word tells what it is: its base, kind and meaning in this line
        val told = picked?.let { key -> LearnText.sense(key, book.sense(line, key), book.meaningIn(line, key)) }
        val hint = ink(if (told != null) 2.9f else 2.6f, if (told != null) Sketch.PENCIL else Sketch.FAINT, told != null)
        val parts = TalkPainter.wrap(told ?: "Bir kelimeye dokun: sesini duyarsın, ne olduğunu görürsün.  Yana kaydır: öteki cümle.",
            hint, area.right - speak.right - 3 * u).take(2)
        var hy = speak.centerY() - (hint.ascent() + hint.descent()) / 2 - (parts.size - 1) * hint.fontSpacing / 2
        for (part in parts) { Sketch.write(c, part, speak.right + 3 * u, hy, hint); hy += hint.fontSpacing }
    }

    /** The English word by word, the meaning of each word to learn in this line under it; long lines get smaller letters. */
    private fun drawWords(c: Canvas, r: RectF, line: LessonBook.Line) {
        val tokens = LessonBook.tokens(line.english)
        var size = 5.4f
        var rows: List<List<Placed>>
        while (true) {
            rows = layout(tokens, size, r.width(), line)
            if (rows.size * size * 2.5f * u <= r.height() || size < 3f) break
            size *= 0.9f
        }
        // a short line stands in the middle of its room, a long one fills it
        var y = r.top + size * u + maxOf(0f, (r.height() - rows.size * size * 2.5f * u) / 2)
        for (row in rows) {
            for (w in row) {
                val en = ink(size, if (w.token.key != null) Sketch.BLUE else Sketch.FAINT, w.token.key != null)
                val x = r.left + w.x
                if (w.token.key != null && w.token.key == picked)
                    Sketch.mark(c, RectF(x - 0.4f * u, y - size * 0.8f * u, x + w.wide + 0.4f * u, y + size * 0.2f * u), 7)
                Sketch.write(c, w.token.text, x, y, en)
                w.token.key?.let { key ->
                    val meaning = book.meaningIn(line, key)
                    val tr = ink(size * 0.55f, if (meaning != null) Sketch.PENCIL else Sketch.FAINT)
                    Sketch.write(c, meaning ?: "…", x, y + size * 0.95f * u, tr)
                    spots += RectF(x - u, y - size * u, x + w.wide + u, y + size * 1.2f * u) to { picked = key; say(w.token.text); invalidate() }
                }
            }
            y += size * 2.5f * u
        }
    }

    private class Placed(val token: LessonBook.Token, val x: Float, val wide: Float)

    private fun layout(tokens: List<LessonBook.Token>, size: Float, wide: Float, line: LessonBook.Line): List<List<Placed>> {
        val rows = mutableListOf<MutableList<Placed>>()
        var row = mutableListOf<Placed>()
        var x = 0f
        val gap = size * 0.55f * u
        for (token in tokens) {
            val en = Sketch.measure(ink(size, Sketch.BLUE, true), token.text)
            val tr = token.key?.let { book.meaningIn(line, it) }?.let { Sketch.measure(ink(size * 0.55f, Sketch.PENCIL), it) } ?: 0f
            val w = maxOf(en, tr)
            if (x > 0 && x + w > wide) { rows += row; row = mutableListOf(); x = 0f }
            row += Placed(token, x, w)
            x += w + gap
        }
        if (row.isNotEmpty()) rows += row
        return rows
    }

    private fun drawQuiz(c: Canvas, area: RectF) {
        val now = quiz
        val score = ink(2.6f, Sketch.FAINT)
        val tally = book.tally()
        if (cheer.isNotEmpty()) Sketch.write(c, cheer, area.left, area.top + 2.4f * u, ink(2.8f, Sketch.GREEN, true))
        else {
            val waiting = (match != null && matchSeconds < 0) || (now != null && chosen < 0)
            val counter = if (roundOver) "" else "Soru ${round.shown(waiting)}.   "
            Sketch.write(c, "${counter}Bu sefer $right doğru, $wrong yanlış.   Öğrenilen kelime: ${tally.learned} / ${tally.words}", area.left, area.top + 2.4f * u, score)
        }
        drawGoal(c, area)
        if (roundOver) { drawRoundEnd(c, area); return }
        match?.let { drawMatch(c, area, it); return }
        if (now == null) {
            center(c, "Sınav için en az 4 kelimenin anlamı gerekli.", area.centerY() - 4 * u, ink(4f, Sketch.BLUE, true))
            center(c, dictionaryNote() ?: "Oyun oynadıkça kelimeler gelir; anlamları telefonda bulunur.", area.centerY() + 3 * u, ink(2.9f, Sketch.FAINT), area.width())
            return
        }
        val hidden = kind == Drill.Kind.LISTEN && chosen < 0
        center(c, if (kind == Drill.Kind.LISTEN) "Dinle: bu kelime ne demek?" else "Bu kelime ne demek?", area.top + 7.5f * u, ink(3f, Sketch.FAINT))
        val big = ink(8.5f, Sketch.BLUE, true)
        val wordY = area.top + 17.5f * u
        if (hidden) {
            // only the voice: a big button that says the word again
            val ear = RectF(area.centerX() - 16 * u, wordY - 7 * u, area.centerX() + 16 * u, wordY + 2 * u)
            c.drawRoundRect(ear, 1.4f * u, 1.4f * u, Sketch.fill(Color.parseColor("#dfe4f2")))
            c.drawPath(Sketch.box(ear, 23, 0.25f * u), Sketch.pen(Sketch.PENCIL, 0.35f * u))
            speaker(c, RectF(ear.left + 5 * u, ear.top, ear.left + 13 * u, ear.bottom))
            val p = ink(4f, Sketch.BLUE, true)
            Sketch.write(c, "Dinle", ear.left + 14 * u, ear.centerY() - (p.ascent() + p.descent()) / 2, p)
            spots += ear to { say(now.word) }
        } else {
            val wordW = Sketch.measure(big, now.word)
            Sketch.write(c, now.word, area.centerX() - wordW / 2, wordY, big)
            val ear = RectF(area.centerX() + wordW / 2 + 3 * u, wordY - 6 * u, area.centerX() + wordW / 2 + 10 * u, wordY + u)
            speaker(c, ear)
            spots += ear to { say(now.word) }
        }

        // the line it came from, the word marked in it; not while the word is only heard, it would tell it
        val p = ink(3f, Sketch.PENCIL)
        val line = if (hidden) emptyList() else TalkPainter.wrap(now.line.english, p, area.width() - 10 * u).take(2)
        var y = area.top + 25.5f * u
        for (part in line) {
            val x = area.centerX() - Sketch.measure(p, part) / 2
            LessonBook.tokens(part).filter { it.key == now.word }.forEach { t ->
                val at = part.indexOf(t.text)
                if (at >= 0) {
                    val left = x + Sketch.measure(p, part.substring(0, at))
                    Sketch.mark(c, RectF(left, y - 2.2f * u, left + Sketch.measure(p, t.text), y + 0.7f * u), 2)
                }
            }
            Sketch.write(c, part, x, y, p)
            y += p.fontSpacing
        }

        val box = RectF(area.left + 12 * u, area.top + 33 * u, area.right - 12 * u, area.top + 62 * u)
        val w = (box.width() - 4 * u) / 2
        val h = (box.height() - 4 * u) / 2
        now.options.forEachIndexed { n, option ->
            val left = box.left + (n % 2) * (w + 4 * u)
            val top = box.top + (n / 2) * (h + 4 * u)
            val r = RectF(left, top, left + w, top + h)
            val fill = when {
                chosen < 0 -> Sketch.PAPER
                n == now.answer -> Color.parseColor("#c9efcf")
                n == chosen -> Color.parseColor("#ffd2cc")
                else -> Sketch.PAPER
            }
            c.drawRoundRect(r, 1.4f * u, 1.4f * u, Sketch.fill(fill))
            c.drawPath(Sketch.box(r, n + 11, 0.25f * u), Sketch.pen(if (chosen >= 0 && n == now.answer) Sketch.GREEN else Sketch.PENCIL, 0.35f * u))
            val t = ink(4f, Sketch.PENCIL, true)
            var text = option
            while (Sketch.measure(t, text) > w - 6 * u && text.length > 3) text = text.dropLast(2) + "…"
            Sketch.write(c, text, r.centerX() - Sketch.measure(t, text) / 2, r.centerY() - (t.ascent() + t.descent()) / 2, t)
            if (chosen < 0) spots += r to { choose(n) }
        }

        if (chosen >= 0) {
            val good = chosen == now.answer
            val verdict = if (good) "Doğru!" else "Doğrusu: ${now.options[now.answer]}"
            val p2 = ink(4f, if (good) Sketch.GREEN else Sketch.RED, true)
            Sketch.write(c, verdict, area.left + 12 * u, area.top + 71.5f * u, p2)
            // the teacher's word on it: its base, kind and note
            book.sense(now.line, now.word)?.let { sense ->
                val p3 = ink(2.8f, Sketch.PENCIL)
                var said = LearnText.sense(now.word, sense, null)
                while (Sketch.measure(p3, said) > area.width() - 54 * u && said.length > 3) said = said.dropLast(2) + "…"
                Sketch.write(c, said, area.left + 12 * u, area.top + 66.6f * u, p3)
            }
            val next = RectF(area.right - 40 * u, area.top + 65 * u, area.right - 12 * u, area.top + 73.5f * u)
            button(c, next, "Sıradaki", Sketch.MARKER, 3) { nextQuiz() }
        }
    }

    /** The stop after a round: how it went and today's goal, then the game or one more round. */
    private fun drawRoundEnd(c: Canvas, area: RectF) {
        center(c, round.summary(), area.top + 24 * u, ink(6f, Sketch.BLUE, true))
        val today = progress.today()
        val goal = if (today.right >= today.goal) "Bugünkü hedef tamam: ${today.right} / ${today.goal} doğru."
        else "Bugün ${today.right} / ${today.goal} doğru."
        center(c, goal, area.top + 33 * u, ink(3.4f, Sketch.PENCIL), area.width())
        val wide = 34 * u
        val gap = 4 * u
        val back = backToGame
        val left = if (back == null) area.centerX() - wide / 2 else area.centerX() - wide - gap / 2
        if (back != null) button(c, RectF(left, area.top + 42 * u, left + wide, area.top + 52 * u), "Oyuna dön", Sketch.MARKER, 5) { back() }
        val more = if (back == null) left else left + wide + gap
        button(c, RectF(more, area.top + 42 * u, more + wide, area.top + 52 * u), "Bir tur daha", Color.parseColor("#dfe4f2"), 6) { again() }
    }

    private fun again() {
        round.again()
        roundOver = false
        nextQuiz()
    }

    /** The streak and today's goal at the top right, with a bar that fills toward the goal. */
    private fun drawGoal(c: Canvas, area: RectF) {
        val today = progress.today()
        val p = ink(2.6f, Sketch.FAINT)
        val text = (if (today.streak > 0) "Seri: ${today.streak} gün   " else "") + "Bugün: ${today.right} / ${today.goal}"
        val bar = RectF(area.right - 24 * u, area.top + 0.6f * u, area.right, area.top + 2.6f * u)
        Sketch.write(c, text, bar.left - 2 * u - Sketch.measure(p, text), area.top + 2.4f * u, p)
        val full = minOf(1f, today.right.toFloat() / today.goal)
        if (full > 0) c.drawRoundRect(RectF(bar.left, bar.top, bar.left + bar.width() * full, bar.bottom), u, u,
            Sketch.fill(if (full >= 1f) Color.parseColor("#7fcf8c") else Sketch.MARKER))
        c.drawPath(Sketch.box(bar, 5, 0.15f * u), Sketch.pen(Sketch.PENCIL, 0.25f * u))
    }

    /** Five English words on the left, their meanings mixed on the right: a word, then its meaning. */
    private fun drawMatch(c: Canvas, area: RectF, pairs: List<Pair<String, String>>) {
        center(c, "Eşleştir: kelimeye, sonra Türkçesine dokun.", area.top + 7.5f * u, ink(3f, Sketch.FAINT))
        val running = matchSeconds < 0
        val seconds = if (running) ((System.currentTimeMillis() - matchStart) / 1000).toInt() else matchSeconds
        val clock = ink(3f, Sketch.PENCIL)
        Sketch.write(c, "$seconds sn", area.right - 12 * u - Sketch.measure(clock, "$seconds sn"), area.top + 7.5f * u, clock)
        if (running) postInvalidateDelayed(1000)

        val gap = 2.2f * u
        val h = 8.6f * u
        val half = (area.width() - 24 * u - 4 * u) / 2
        fun cell(r: RectF, text: String, fill: Int, line: Int, seed: Int, bold: Boolean) {
            c.drawRoundRect(r, 1.4f * u, 1.4f * u, Sketch.fill(fill))
            c.drawPath(Sketch.box(r, seed, 0.25f * u), Sketch.pen(line, 0.35f * u))
            val t = ink(3.8f, if (bold) Sketch.BLUE else Sketch.PENCIL, bold)
            var shown = text
            while (Sketch.measure(t, shown) > r.width() - 4 * u && shown.length > 3) shown = shown.dropLast(2) + "…"
            Sketch.write(c, shown, r.centerX() - Sketch.measure(t, shown) / 2, r.centerY() - (t.ascent() + t.descent()) / 2, t)
        }
        val green = Color.parseColor("#c9efcf")
        leftSide.forEachIndexed { row, n ->
            val top = area.top + 11 * u + row * (h + gap)
            val r = RectF(area.left + 12 * u, top, area.left + 12 * u + half, top + h)
            val done = n in matched
            cell(r, pairs[n].first, when { done -> green; n == selected -> Color.parseColor("#e6ecfb"); else -> Sketch.PAPER },
                if (n == selected) Sketch.RED else Sketch.PENCIL, row + 31, bold = true)
            if (!done) spots += r to { selected = n; say(pairs[n].first); invalidate() }
        }
        rightSide.forEachIndexed { row, n ->
            val top = area.top + 11 * u + row * (h + gap)
            val r = RectF(area.right - 12 * u - half, top, area.right - 12 * u, top + h)
            val done = n in matched
            cell(r, pairs[n].second, when { done -> green; n == flash -> Color.parseColor("#ffd2cc"); else -> Sketch.PAPER },
                Sketch.PENCIL, row + 41, bold = false)
            if (!done) spots += r to { pickMeaning(n) }
        }

        if (!running) {
            val first = pairs.size - missed.size
            val p2 = ink(4f, Sketch.GREEN, true)
            Sketch.write(c, "Bitti! $seconds saniye, $first / ${pairs.size} ilk seferde.", area.left + 12 * u, area.top + 71.5f * u, p2)
            val next = RectF(area.right - 40 * u, area.top + 65 * u, area.right - 12 * u, area.top + 73.5f * u)
            button(c, next, "Sıradaki", Sketch.MARKER, 3) { nextQuiz() }
        }
    }

    private fun center(c: Canvas, text: String, y: Float, p: TextPaint, wide: Float = width.toFloat()) {
        var at = y
        for (line in TalkPainter.wrap(text, p, wide)) {
            Sketch.write(c, line, width / 2f - Sketch.measure(p, line) / 2, at, p)
            at += p.fontSpacing
        }
    }

    private fun button(c: Canvas, r: RectF, text: String, color: Int, seed: Int, run: () -> Unit) {
        c.drawRoundRect(r, 1.4f * u, 1.4f * u, Sketch.fill(color))
        c.drawPath(Sketch.box(r, seed, 0.25f * u), Sketch.pen(Sketch.PENCIL, 0.35f * u))
        val p = ink(3.4f, Sketch.BLUE, true)
        Sketch.write(c, text, r.centerX() - Sketch.measure(p, text) / 2, r.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += r to run
    }

    private fun tab(c: Canvas, r: RectF, text: String, open: Boolean, run: () -> Unit) {
        c.drawRoundRect(r, 1.4f * u, 1.4f * u, Sketch.fill(if (open) Color.parseColor("#e6ecfb") else Sketch.PAPER))
        c.drawPath(Sketch.box(r, text.length, 0.2f * u), Sketch.pen(if (open) Sketch.RED else Sketch.PENCIL, (if (open) 0.45f else 0.25f) * u))
        val p = ink(3.2f, if (open) Sketch.BLUE else Sketch.PENCIL, open)
        Sketch.write(c, text, r.centerX() - Sketch.measure(p, text) / 2, r.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += r to run
    }

    private fun arrow(c: Canvas, r: RectF, way: Int) {
        val x = r.centerX()
        val y = r.centerY()
        val s = 2.6f * u
        c.drawPath(Path().apply { moveTo(x - way * s, y - 2 * s); lineTo(x + way * s, y); lineTo(x - way * s, y + 2 * s) }, Sketch.pen(Sketch.BLUE, 0.8f * u))
        spots += r to { showLine(index + way) }
    }

    private fun speaker(c: Canvas, r: RectF) {
        val pen = Sketch.pen(Sketch.BLUE, 0.45f * u)
        val mid = r.centerY()
        c.drawPath(Path().apply {
            moveTo(r.left, mid - u); lineTo(r.left + 1.6f * u, mid - u); lineTo(r.left + 3.4f * u, mid - 2.6f * u)
            lineTo(r.left + 3.4f * u, mid + 2.6f * u); lineTo(r.left + 1.6f * u, mid + u); lineTo(r.left, mid + u); close()
        }, pen)
        c.drawArc(RectF(r.left + 2.4f * u, mid - 2 * u, r.left + 5.6f * u, mid + 2 * u), -50f, 100f, false, pen)
        c.drawArc(RectF(r.left + 2.4f * u, mid - 3.4f * u, r.left + 7f * u, mid + 3.4f * u), -50f, 100f, false, pen)
    }

    private fun dictionaryNote(): String? = when (dictionary.state) {
        Dictionary.State.PREPARING -> "Sözlük hazırlanıyor…"
        Dictionary.State.FAILED -> if (dictionary.source == Dictionary.Source.TEACHER) null
            else "Sözlük açılamadı; internete bağlanınca anlamlar gelir."
        else -> null
    }

    private fun sourceNote(): String? = dictionary.source.let {
        LearnText.source(it != Dictionary.Source.PHONE, it == Dictionary.Source.TEACHER_AWAY, dictionary.teaching)
    }

    // changing ------------------------------------------------------------------------------
    private fun showLine(n: Int) {
        val lines = book.lines()
        if (lines.isEmpty()) { invalidate(); return }
        index = n.coerceIn(0, lines.size - 1)
        picked = null
        // this line first, then the ones a swipe away
        dictionary.study(listOfNotNull(lines[index], lines.getOrNull(index + 1), lines.getOrNull(index - 1),
            lines.getOrNull(index + 2), lines.getOrNull(index - 2), lines.getOrNull(index + 3)))
        invalidate()
    }

    private fun nextQuiz() {
        if (round.over) {
            roundOver = true
            quiz = null
            match = null
            chosen = -1
            invalidate()
            return
        }
        dictionary.want(book.undefined(30))
        dictionary.study(book.unchecked(TeachQueue.BATCH))
        val pairs = book.pairs(random)
        kind = Drill.kind(drills++, voiceOk, pairs != null)
        match = null
        // the card answered before must not move on by itself over the matching that follows it
        quiz = null
        chosen = -1
        if (kind == Drill.Kind.MATCH && pairs != null) { startMatch(pairs); return }
        quiz = book.quiz(random, recent.toSet())
        quiz?.let { asked ->
            recent.addLast(asked.word); while (recent.size > 3) recent.removeFirst()
            if (kind == Drill.Kind.LISTEN) postDelayed({ if (quiz === asked && chosen < 0) say(asked.word) }, 350)
        }
        invalidate()
    }

    private fun startMatch(pairs: List<Pair<String, String>>) {
        match = pairs
        leftSide = pairs.indices.shuffled(random)
        rightSide = pairs.indices.shuffled(random)
        matched.clear()
        missed.clear()
        selected = -1
        flash = -1
        matchStart = System.currentTimeMillis()
        matchSeconds = -1
        invalidate()
    }

    /** A meaning was touched: right for the chosen word, it is matched; wrong, that word counts as missed. */
    private fun pickMeaning(n: Int) {
        val pairs = match ?: return
        if (selected < 0) { note = "Önce soldan bir kelime seç."; invalidate(); return }
        note = ""
        if (n == selected) {
            matched += n
            val firstTry = n !in missed
            if (firstTry) { right++; round.rightAnswer() }
            score(book.answer(pairs[n].first, firstTry), firstTry)
            selected = -1
            if (matched.size == pairs.size) {
                matchSeconds = ((System.currentTimeMillis() - matchStart) / 1000).toInt()
                round.finish()
            }
        } else {
            missed += selected
            wrong++
            flash = n
            postDelayed({ if (flash == n) { flash = -1; invalidate() } }, 600)
        }
        invalidate()
    }

    /** Points and the day's goal; a goal met just now and a new badge are cheered. */
    private fun score(learned: Boolean, good: Boolean) {
        val before = progress.goalMetToday()
        progress.answered(good, learned)
        val goal = !before && progress.goalMetToday()
        val tally = book.tally()
        val fresh = Badges.fresh(Badges.Stats(progress.today().best, tally.learned, tally.words), progress.badges())
        if (fresh.isNotEmpty()) progress.keep(fresh.map { it.id })
        val said = listOfNotNull(
            if (goal) "Günlük hedef tamam! Seri: ${progress.today().streak} gün." else null,
            if (fresh.isNotEmpty()) LearnText.cheer(fresh) else null,
        ).joinToString("  ")
        if (said.isNotEmpty()) {
            cheer = said
            postDelayed({ if (cheer == said) { cheer = ""; invalidate() } }, 5000)
        }
        StreakWidget.update(context)
        if (goal) goalMet()
    }

    private fun choose(n: Int) {
        val now = quiz ?: return
        if (chosen >= 0) return
        chosen = n
        val good = n == now.answer
        if (good) { right++; round.rightAnswer() } else wrong++
        round.finish()
        score(book.answer(now.word, good), good)
        say(now.word)
        if (good) postDelayed({ if (quiz === now) nextQuiz() }, 1400)
        invalidate()
    }

    private fun say(text: String) {
        val tts = voice
        if (tts == null || !voiceOk) { note = "Telefonda İngilizce ses yok: Ayarlar › Metin okuma'dan İngilizce sesi açabilirsin."; invalidate(); return }
        note = ""
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "efelingo")
    }

    /** New meanings came from the dictionary. */
    fun refresh() {
        if (quizzing && quiz == null && match == null) nextQuiz() else invalidate()
    }

    override fun onDetachedFromWindow() {
        super.onDetachedFromWindow()
        voice?.shutdown()
        voice = null
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> { downX = e.x; downY = e.y }
            MotionEvent.ACTION_UP -> {
                val dx = e.x - downX
                if (!quizzing && abs(dx) > 12 * u && abs(dx) > 2 * abs(e.y - downY)) showLine(index + if (dx < 0) 1 else -1)
                else spots.lastOrNull { it.first.contains(e.x, e.y) }?.second?.invoke()
            }
        }
        return true
    }

    /** The remote control's keys; false for keys this page leaves alone. */
    fun key(event: KeyEvent): Boolean {
        val code = event.keyCode
        if (code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_ESCAPE) {
            if (event.action == KeyEvent.ACTION_UP) done()
            return true
        }
        if (code !in KEYS) return false
        if (event.action != KeyEvent.ACTION_DOWN) return true
        when {
            quizzing && roundOver -> if (code in setOf(KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER)) (backToGame ?: ::again)()
            quizzing && match != null -> if (matchSeconds >= 0 && code in setOf(KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER)) nextQuiz()
            quizzing && chosen >= 0 && code in setOf(KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER) -> nextQuiz()
            quizzing && chosen < 0 && code in KeyEvent.KEYCODE_1..KeyEvent.KEYCODE_4 -> choose(code - KeyEvent.KEYCODE_1)
            !quizzing && code == KeyEvent.KEYCODE_DPAD_LEFT -> showLine(index - 1)
            !quizzing && code == KeyEvent.KEYCODE_DPAD_RIGHT -> showLine(index + 1)
            !quizzing && code in setOf(KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER) -> book.lines().getOrNull(index)?.let { say(it.english) }
        }
        return true
    }

    private companion object {
        val KEYS = setOf(KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT, KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER,
            KeyEvent.KEYCODE_1, KeyEvent.KEYCODE_2, KeyEvent.KEYCODE_3, KeyEvent.KEYCODE_4)
    }
}
