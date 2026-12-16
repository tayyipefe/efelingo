package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.text.TextPaint
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View

/** One line of a page. */
sealed class Row(val label: String) {
    /** Asked at every drawing: a row may stand on its page only for a while, like the steps of the first run. */
    var shown: () -> Boolean = { true }
        private set

    class Choice(label: String, val options: List<Pair<String, String>>, val get: () -> String, val set: (String) -> Unit) : Row(label)
    class Action(label: String, val value: () -> String = { "" }, val run: () -> Unit) : Row(label)
    class Info(val text: () -> String) : Row("")
    /** The name of a part of a long page, as "Görünüm" on the television's Diğer ayarlar. */
    class Heading(label: String) : Row(label)
    class Pictures(label: String, val all: () -> List<Bitmap>) : Row(label)
    /** A picture drawn at every drawing, [tall] in hundredths of the screen's height: the sample of the Görünüm page. */
    class Drawing(val tall: Float, val draw: (Canvas, RectF) -> Unit) : Row("")

    fun onlyWhen(test: () -> Boolean): Row = apply { shown = test }
}

class Page(val name: String, val heading: String, private val all: List<Row>) {
    /** The rows that stand on the page right now. */
    val rows: List<Row> get() = all.filter { it.shown() }
}

/** The whole window: an open notebook that is used with the arrow keys of a remote control, or by touch. */
@SuppressLint("ViewConstructor")
class NotebookView(
    context: Context,
    private val pages: List<Page>,
    private val status: () -> String,
    private val last: () -> Pair<String, String>?,
    private val works: () -> Boolean,
    private val toggle: () -> Unit,
    /** The screen may be darkened now; [dim] darkens it. */
    private val canDim: () -> Boolean = { false },
    private val dim: () -> Unit = {},
    /** The words to learn of a line, with their Turkish meanings when known. */
    private val lastWords: (String) -> List<Pair<String, String?>> = { emptyList() },
    /** Opens the last line word by word (Öğren). */
    private val learn: (() -> Unit)? = null,
    /** The PS5's whole screen may be translated now (Ekranı çevir); [translating] while it is being done. */
    private val canTranslate: () -> Boolean = { false },
    private val translate: () -> Unit = {},
    private val translating: () -> Boolean = { false },
    /** "Sürüm 1.1", written small in the lower right corner. */
    private val version: String = "",
) : View(context) {
    private enum class Part { START, ROWS, TABS }

    private var part = Part.START
    var page = 0
        private set
    private var row = 0
    private val spots = mutableListOf<Pair<RectF, () -> Unit>>()

    // the right page scrolls when its rows are taller than it, as on a phone held sideways
    private var scroll = 0f
    private var content = 0f
    private val rowsArea = RectF()
    /** Each row's top and bottom on the scrolled page, from the last drawing. */
    private val spans = mutableListOf<Pair<Float, Float>>()
    private var followRow = false
    private var downY = 0f
    private var downScroll = 0f
    private var dragging = false
    private val slop = android.view.ViewConfiguration.get(context).scaledTouchSlop

    init {
        isFocusable = true
        isFocusableInTouchMode = true
    }

    private val u get() = height / 100f
    private fun ink(size: Float, color: Int, bold: Boolean = false) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Sketch.hand
        textSize = size * u
        this.color = color
        isFakeBoldText = bold
        // the handwriting is thin for a television across the room
        style = Paint.Style.FILL_AND_STROKE
        strokeWidth = size * u * 0.018f
    }

    private fun usable(n: Int) = pages[page].rows.getOrNull(n)?.let { it is Row.Choice || it is Row.Action } ?: false
    private fun firstUsable() = pages[page].rows.indices.firstOrNull { usable(it) } ?: 0

    fun openPage(name: String) = openPage(pages.indexOfFirst { it.name == name }.coerceAtLeast(0))

    fun openPage(n: Int) {
        page = n.coerceIn(0, pages.size - 1)
        row = firstUsable()
        scroll = 0f
        invalidate()
    }

    private fun press() {
        when (part) {
            Part.START -> toggle()
            Part.TABS -> { part = Part.ROWS; row = firstUsable() }
            Part.ROWS -> when (val it = pages[page].rows.getOrNull(row)) {
                is Row.Choice -> step(it, 1)
                is Row.Action -> it.run()
                else -> Unit
            }
        }
        invalidate()
    }

    private fun step(choice: Row.Choice, by: Int) {
        val at = choice.options.indexOfFirst { it.first == choice.get() }
        choice.set(choice.options[(at + by + choice.options.size) % choice.options.size].first)
    }

    override fun onKeyDown(code: Int, event: KeyEvent): Boolean {
        when (code) {
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_BUTTON_A -> press()
            KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN -> {
                val by = if (code == KeyEvent.KEYCODE_DPAD_UP) -1 else 1
                when (part) {
                    Part.TABS -> openPage(page + by)
                    Part.ROWS -> {
                        var n = row + by
                        while (n in pages[page].rows.indices && !usable(n)) n += by
                        if (n in pages[page].rows.indices) row = n
                        followRow = true
                    }
                    Part.START -> Unit
                }
            }
            KeyEvent.KEYCODE_DPAD_RIGHT -> part = when {
                part != Part.START -> Part.TABS
                pages[page].rows.indices.any { usable(it) } -> Part.ROWS.also { if (!usable(row)) row = firstUsable() }
                else -> Part.TABS
            }
            KeyEvent.KEYCODE_DPAD_LEFT -> part = when {
                part == Part.TABS && pages[page].rows.indices.any { usable(it) } -> Part.ROWS.also { if (!usable(row)) row = firstUsable() }
                else -> Part.START
            }
            else -> return super.onKeyDown(code, event)
        }
        followRow = true
        invalidate()
        return true
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                downY = event.y
                downScroll = scroll
                dragging = false
            }
            // a finger that moves on the right page scrolls it; one that stays presses what it is on
            MotionEvent.ACTION_MOVE -> if (content > rowsArea.height() && rowsArea.contains(event.x, downY)) {
                if (!dragging && kotlin.math.abs(event.y - downY) > slop) dragging = true
                if (dragging) {
                    scroll = PageScroll.clamp(downScroll + downY - event.y, content, rowsArea.height())
                    invalidate()
                }
            }
            MotionEvent.ACTION_UP -> {
                if (!dragging) spots.lastOrNull { it.first.contains(event.x, event.y) }?.second?.invoke()
                dragging = false
                invalidate()
            }
            MotionEvent.ACTION_CANCEL -> dragging = false
        }
        return true
    }

    // drawing -----------------------------------------------------------------------------
    override fun onDraw(c: Canvas) {
        spots.clear()
        c.drawColor(Color.parseColor("#39404a"))
        val book = RectF(5 * u, 4 * u, width - 25 * u, height - 4 * u)
        drawTabs(c, book)
        c.drawRoundRect(book, 2.4f * u, 2.4f * u, Sketch.fill(Sketch.COVER).apply { setShadowLayer(2.5f * u, 0f, 0.8f * u, Color.argb(130, 0, 0, 0)) })
        val paper = RectF(book.left + 1.2f * u, book.top + 1.2f * u, book.right - 1.2f * u, book.bottom - 1.2f * u)
        c.drawRoundRect(paper, u, u, Sketch.fill(Sketch.PAPER))
        Sketch.squares(c, paper, 4.2f * u)
        val spine = paper.left + paper.width() * 0.36f
        drawLeft(c, RectF(paper.left + 4 * u, paper.top + 3 * u, spine - 6 * u, paper.bottom - 3 * u))
        drawWire(c, spine, paper)
        c.drawLine(spine + 5.4f * u, paper.top, spine + 5.4f * u, paper.bottom, Sketch.pen(Color.parseColor("#f0a6a0"), 0.25f * u))
        drawRight(c, RectF(spine + 8 * u, paper.top + 3 * u, paper.right - 4 * u, paper.bottom - 2 * u))
        if (version.isNotEmpty()) {
            // a plain face: the hand's dot is too faint for "1.1"
            val small = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 2.4f * u; color = Color.parseColor("#b9c1cf") }
            Sketch.write(c, version, width - 2.5f * u - Sketch.measure(small, version), book.bottom - 0.6f * u, small)
        }
    }

    private fun drawWire(c: Canvas, x: Float, paper: RectF) {
        var y = paper.top + 4 * u
        while (y < paper.bottom - 3 * u) {
            c.drawCircle(x - 2.6f * u, y, 0.8f * u, Sketch.fill(Color.parseColor("#4b5362")))
            c.drawCircle(x + 2.6f * u, y, 0.8f * u, Sketch.fill(Color.parseColor("#4b5362")))
            val arc = RectF(x - 2.8f * u, y - 2.2f * u, x + 2.8f * u, y + 1.2f * u)
            c.drawArc(arc, 180f, 180f, false, Sketch.pen(Color.parseColor("#2c3350"), 0.75f * u))
            c.drawArc(arc, 190f, 120f, false, Sketch.pen(Color.parseColor("#c6cede"), 0.28f * u))
            y += 5.2f * u
        }
    }

    private fun drawTabs(c: Canvas, book: RectF) {
        pages.forEachIndexed { n, it ->
            val open = n == page
            val y = book.top + 7 * u + n * 12 * u
            val r = RectF(book.right - 3 * u, y, book.right + (if (open) 20 else 18) * u, y + 9 * u)
            c.drawRoundRect(r, 1.4f * u, 1.4f * u, Sketch.fill(Sketch.TABS[n % Sketch.TABS.size]).apply { setShadowLayer(u, 0.2f * u, 0.4f * u, Color.argb(100, 0, 0, 0)) })
            if (part == Part.TABS && open) c.drawPath(Sketch.box(RectF(r.left + 2 * u, r.top + 0.8f * u, r.right - 0.8f * u, r.bottom - 0.8f * u), n, 0.2f * u), Sketch.pen(Sketch.RED, 0.45f * u))
            val p = ink(3.2f, if (open) Sketch.BLUE else Color.parseColor("#4a4320"), open)
            Sketch.write(c, it.name, r.left + 5 * u, r.centerY() - (p.ascent() + p.descent()) / 2, p)
            spots += r to { part = Part.TABS; openPage(n) }
        }
    }

    private fun drawLeft(c: Canvas, r: RectF) {
        val logo = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.title; textSize = 11 * u; color = Sketch.BLUE }
        Sketch.mark(c, RectF(r.left, r.top + 7.2f * u, r.left + Sketch.measure(logo, "Efelingo"), r.top + 11 * u), 4)
        Sketch.write(c, "Efelingo", r.left, r.top + 10 * u, logo)
        Sketch.write(c, "Efe'nin İngilizce defteri", r.left + 0.5f * u, r.top + 15.4f * u, ink(2.9f, Sketch.FAINT))

        val on = works()
        val tools = canTranslate()
        val button = RectF(r.left, r.top + 20 * u, r.right, r.top + (if (tools) 30.5f else 33f) * u)
        c.drawRoundRect(button, 2 * u, 2 * u, Sketch.fill(if (on) Color.parseColor("#ffd9d4") else Sketch.MARKER))
        c.drawPath(Sketch.box(button, 7, 0.3f * u), Sketch.pen(if (part == Part.START) Sketch.RED else Sketch.PENCIL, (if (part == Part.START) 0.75f else 0.35f) * u))
        if (part == Part.START) c.drawPath(Sketch.box(RectF(button.left - 0.8f * u, button.top - 0.8f * u, button.right + 0.8f * u, button.bottom + 0.8f * u), 17, 0.35f * u), Sketch.pen(Sketch.RED, 0.4f * u))
        val big = ink(6f, Sketch.BLUE, true)
        val word = if (on) "DURDUR" else "BAŞLAT"
        val wide = Sketch.measure(big, word)
        val x = button.centerX() - wide / 2 + 3.5f * u
        Sketch.write(c, word, x, button.centerY() - (big.ascent() + big.descent()) / 2, big)
        val sign = RectF(x - 8 * u, button.centerY() - 2.6f * u, x - 2.8f * u, button.centerY() + 2.6f * u)
        if (on) c.drawPath(Sketch.box(sign, 3, 0.2f * u), Sketch.pen(Sketch.RED, 0.8f * u))
        else c.drawPath(Path().apply { moveTo(sign.left, sign.top); lineTo(sign.right, sign.centerY()); lineTo(sign.left, sign.bottom); close() }, Sketch.pen(Sketch.GREEN, 0.8f * u))
        spots += button to { part = Part.START; toggle() }

        // while the PS5 is read: its whole screen translated, and the screen darkened, under the big button
        if (tools) {
            val row = RectF(r.left, r.top + 31.8f * u, r.right, r.top + 37.4f * u)
            val dims = canDim()
            drawTranslate(c, RectF(row.left, row.top, if (dims) row.centerX() - 0.8f * u else row.right, row.bottom))
            if (dims) drawDim(c, RectF(row.centerX() + 0.8f * u, row.top, row.right, row.bottom))
        }
        Sketch.write(c, "Son konuşma", r.left, r.top + 41.6f * u, ink(3f, Sketch.RED, true))
        c.drawPath(Sketch.line(r.left, r.top + 42.8f * u, r.left + 20 * u, r.top + 42.8f * u, 3, 0.2f * u), Sketch.pen(Sketch.RED, 0.25f * u))
        val talk = last()
        val note = RectF(r.left + u, r.bottom - 17 * u, r.right - u, r.bottom - 1.5f * u)
        var y = r.top + 45.8f * u
        if (talk == null) y = text(c, "Oyunda biri konuşunca sözü buraya yazılır, kelimeleri de Türkçesiyle altında.", r.left, y, r.width(), ink(2.9f, Sketch.FAINT), 3)
        else {
            y = text(c, talk.first, r.left, y, r.width(), ink(2.6f, Sketch.BLUE), 2) + 0.6f * u
            y = text(c, talk.second, r.left, y, r.width(), ink(2.6f, Sketch.PENCIL), 2, true)
            drawWords(c, r.left, y - 0.6f * u, r.right, note.top - 2.4f * u, lastWords(talk.first))
            learn?.let { spots += RectF(r.left, r.top + 38.4f * u, r.right, note.top - u) to it }
        }
        c.save()
        c.rotate(-1.4f, note.centerX(), note.centerY())
        c.drawRect(note, Sketch.fill(Color.parseColor("#ffec8a")).apply { setShadowLayer(u, 0.3f * u, 0.5f * u, Color.argb(90, 0, 0, 0)) })
        c.drawRect(note.centerX() - 7 * u, note.top - 1.4f * u, note.centerX() + 7 * u, note.top + 1.6f * u, Sketch.fill(Color.argb(150, 226, 222, 196)))
        c.drawPath(Sketch.ring(RectF(note.left + 2 * u, note.top + 4 * u, note.left + 4.4f * u, note.top + 6.4f * u), 2), Sketch.pen(if (on) Sketch.GREEN else Sketch.RED, 0.8f * u))
        text(c, status(), note.left + 6.5f * u, note.top + 6.4f * u, note.width() - 8.5f * u, ink(2.8f, Color.parseColor("#4a4320")), 3)
        c.restore()
    }

    /** The last line's words as small cards, "word anlam", in at most two rows above the sticky note. */
    private fun drawWords(c: Canvas, left: Float, top: Float, right: Float, bottom: Float, words: List<Pair<String, String?>>) {
        if (words.isEmpty()) return
        val en = ink(2.3f, Sketch.BLUE, true)
        val tr = ink(2.3f, Sketch.PENCIL)
        val tall = 4.2f * u
        var x = left
        var y = top
        for ((word, meaning) in words) {
            val shown = meaning ?: "…"
            val wide = Sketch.measure(en, word) + Sketch.measure(tr, shown) + 3.4f * u
            if (x > left && x + wide > right) { x = left; y += tall + 1.2f * u }
            if (y + tall > bottom) break
            val card = RectF(x, y, x + wide, y + tall)
            c.drawRoundRect(card, 0.8f * u, 0.8f * u, Sketch.fill(Color.parseColor("#e6ecfb")))
            c.drawPath(Sketch.box(card, word.length, 0.15f * u), Sketch.pen(Sketch.FAINT, 0.2f * u))
            val base = card.centerY() - (en.ascent() + en.descent()) / 2
            Sketch.write(c, word, x + 1.2f * u, base, en)
            Sketch.write(c, shown, x + 2.2f * u + Sketch.measure(en, word), base, tr)
            x += wide + 1.2f * u
        }
    }

    /** A small pencil box with a little screen: every English text of the PS5's picture is translated. */
    private fun drawTranslate(c: Canvas, area: RectF) {
        val busy = translating()
        c.drawRoundRect(area, u, u, Sketch.fill(if (busy) Sketch.MARKER else Color.parseColor("#dff2e2")))
        c.drawPath(Sketch.box(area, 13, 0.2f * u), Sketch.pen(Sketch.PENCIL, 0.3f * u))
        val tv = RectF(area.left + 1.2f * u, area.centerY() - 1.5f * u, area.left + 5f * u, area.centerY() + 1.3f * u)
        c.drawRoundRect(tv, 0.3f * u, 0.3f * u, Sketch.pen(Sketch.GREEN, 0.35f * u))
        c.drawLine(tv.left + 0.7f * u, tv.centerY(), tv.right - 0.7f * u, tv.centerY(), Sketch.pen(Sketch.GREEN, 0.3f * u))
        val p = ink(2.5f, Sketch.BLUE)
        Sketch.write(c, if (busy) "Çevriliyor…" else "Ekranı çevir", area.left + 6.2f * u, area.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += area to translate
    }

    /** A small pencil box with a moon: the screen turns black, the reading goes on. */
    private fun drawDim(c: Canvas, area: RectF) {
        c.drawRoundRect(area, u, u, Sketch.fill(Color.parseColor("#dfe4f2")))
        c.drawPath(Sketch.box(area, 11, 0.2f * u), Sketch.pen(Sketch.PENCIL, 0.3f * u))
        val moon = RectF(area.left + 1.4f * u, area.centerY() - 1.6f * u, area.left + 4.6f * u, area.centerY() + 1.6f * u)
        c.drawOval(moon, Sketch.fill(Sketch.BLUE))
        c.drawOval(RectF(moon.left + 1.1f * u, moon.top - 0.4f * u, moon.right + 1.1f * u, moon.bottom - 0.4f * u), Sketch.fill(Color.parseColor("#dfe4f2")))
        val p = ink(2.5f, Sketch.BLUE)
        Sketch.write(c, "Ekranı karart", area.left + 5.6f * u, area.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += area to dim
    }

    private fun drawRight(c: Canvas, r: RectF) {
        val it = pages[page]
        val head = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.title; textSize = 7.6f * u; color = Sketch.RED }
        Sketch.write(c, it.heading, r.left + u, r.top + 7 * u, head)
        val under = r.left + u + Sketch.measure(head, it.heading) + u
        c.drawPath(Sketch.line(r.left, r.top + 9 * u, under, r.top + 9 * u, 4, 0.25f * u), Sketch.pen(Sketch.RED, 0.35f * u))
        c.drawPath(Sketch.line(r.left, r.top + 10 * u, under, r.top + 10 * u, 5, 0.25f * u), Sketch.pen(Sketch.RED, 0.25f * u))
        // the rows stand under the heading; the pencil that points at a row is left of it
        val top = r.top + 12 * u
        rowsArea.set(r.left - 6 * u, top, r.right + 3.5f * u, r.bottom)
        val view = rowsArea.height()
        val first = spots.size
        spans.clear()
        c.save()
        c.clipRect(rowsArea)
        c.translate(0f, -scroll)
        var y = r.top + 13.5f * u
        it.rows.forEachIndexed { n, row ->
            val chosen = part == Part.ROWS && n == this.row
            val start = y
            y = when (row) {
                // an empty note takes no room
                is Row.Info -> row.text().let { said ->
                    if (said.isEmpty()) y else text(c, said, r.left + 1.5f * u, y + 3 * u, r.width() - 3 * u, ink(2.75f, Sketch.FAINT), 9) + 0.5f * u
                }
                is Row.Heading -> {
                    val p = ink(3.4f, Sketch.BLUE, true)
                    Sketch.write(c, row.label, r.left + 1.5f * u, y + 5.4f * u, p)
                    c.drawPath(Sketch.line(r.left + 1.5f * u, y + 6.6f * u, r.left + 2.5f * u + Sketch.measure(p, row.label), y + 6.6f * u, n, 0.2f * u),
                        Sketch.pen(Sketch.BLUE, 0.25f * u))
                    y + 8 * u
                }
                is Row.Choice -> drawChoice(c, row, r, y, n, chosen)
                is Row.Action -> drawAction(c, row, r, y, n, chosen)
                is Row.Pictures -> drawPictures(c, row, r, y)
                is Row.Drawing -> drawDrawing(c, row, r, y)
            }
            spans += start - top to y - top
        }
        c.restore()
        content = y - top + u

        // the places to press were found on the scrolled page; only the part that shows can be pressed
        val made = spots.drop(first)
        while (spots.size > first) spots.removeAt(spots.size - 1)
        for ((area, run) in made) {
            val shown = RectF(area).apply { offset(0f, -scroll) }
            if (shown.intersect(rowsArea)) spots += shown to run
        }

        var wanted = PageScroll.clamp(scroll, content, view)
        if (followRow) {
            followRow = false
            if (part == Part.ROWS) spans.getOrNull(row)?.let { (from, to) -> wanted = PageScroll.clamp(PageScroll.follow(wanted, from, to, view), content, view) }
        }
        if (wanted != scroll) {
            scroll = wanted
            invalidate()
        }
        // a pencil line at the page's edge: the thick part shows where on the page the rows are
        PageScroll.thumb(scroll, content, view)?.let { (at, length) ->
            val x = r.right + 2f * u
            val from = rowsArea.top + u
            val track = view - 2 * u
            c.drawLine(x, from, x, from + track, Sketch.pen(Sketch.FAINT, 0.25f * u))
            val bar = Sketch.pen(Sketch.BLUE, 0.9f * u).apply { strokeCap = Paint.Cap.ROUND }
            c.drawLine(x, from + at / view * track, x, from + (at + length) / view * track, bar)
        }
    }

    private fun drawPictures(c: Canvas, row: Row.Pictures, r: RectF, top: Float): Float {
        val all = row.all()
        if (all.isEmpty()) return top
        Sketch.write(c, row.label, r.left + 1.5f * u, top + 3.4f * u, ink(2.6f, Sketch.FAINT))
        val wide = (r.width() - 6 * u) / 4
        val tall = wide * all[0].height / all[0].width
        all.forEachIndexed { n, picture ->
            val x = r.left + 1.5f * u + n * (wide + u)
            val area = RectF(x, top + 5 * u, x + wide, top + 5 * u + tall)
            c.drawRect(RectF(area.left - 0.5f * u, area.top - 0.5f * u, area.right + 0.5f * u, area.bottom + 0.5f * u), Sketch.fill(Color.WHITE).apply { setShadowLayer(0.8f * u, 0f, 0.3f * u, Color.argb(90, 0, 0, 0)) })
            c.drawBitmap(picture, null, area, Paint(Paint.FILTER_BITMAP_FLAG))
            c.drawPath(Sketch.box(area, n, 0.2f * u), Sketch.pen(Sketch.PENCIL, 0.25f * u))
        }
        return top + tall + 7.5f * u
    }

    private fun drawDrawing(c: Canvas, row: Row.Drawing, r: RectF, top: Float): Float {
        val area = RectF(r.left + 1.5f * u, top + 1.5f * u, r.left + 1.5f * u + minOf(r.width() - 3 * u, 120 * u), top + 1.5f * u + row.tall * u)
        c.save()
        c.clipRect(area)
        row.draw(c, area)
        c.restore()
        c.drawPath(Sketch.box(area, 7, 0.2f * u), Sketch.pen(Sketch.PENCIL, 0.25f * u))
        return area.bottom + 2 * u
    }

    private fun mark(c: Canvas, area: RectF, n: Int) {
        c.drawPath(Sketch.box(area, 30 + n, 0.25f * u), Sketch.pen(Sketch.RED, 0.4f * u))
        val y = area.centerY()      // a pencil that points at the line
        val x = area.left - 1.2f * u
        c.drawPath(Path().apply { moveTo(x - 4.4f * u, y - 1.1f * u); lineTo(x - 1.6f * u, y - 1.1f * u); lineTo(x, y); lineTo(x - 1.6f * u, y + 1.1f * u); lineTo(x - 4.4f * u, y + 1.1f * u); close() }, Sketch.fill(Sketch.GOLD))
        c.drawPath(Path().apply { moveTo(x - 4.4f * u, y - 1.1f * u); lineTo(x - 1.6f * u, y - 1.1f * u); lineTo(x, y); lineTo(x - 1.6f * u, y + 1.1f * u); lineTo(x - 4.4f * u, y + 1.1f * u); close() }, Sketch.pen(Sketch.PENCIL, 0.2f * u))
    }

    private fun drawChoice(c: Canvas, row: Row.Choice, r: RectF, top: Float, n: Int, chosen: Boolean): Float {
        val label = ink(3f, Sketch.PENCIL)
        val p = ink(3f, Sketch.PENCIL)
        val on = ink(3f, Sketch.BLUE)
        Sketch.write(c, row.label, r.left + 1.5f * u, top + 4.6f * u, label)
        val now = row.get()
        val start = r.left + maxOf(24 * u, Sketch.measure(label, row.label) + 4.5f * u)
        // options that do not fit on one line go on the next ones, under the first option
        var x = start
        var line = 0
        val cells = mutableListOf<Pair<RectF, String>>()
        for ((key, text) in row.options) {
            val wide = Sketch.measure(p, text)
            if (x > start && x + wide > r.right + 3 * u) { line++; x = start }
            val y = top + line * LINE * u
            val cell = RectF(x - 1.6f * u, y + 0.9f * u, x + wide + 1.6f * u, y + 6.6f * u)
            cells += RectF(cell.left - 0.8f * u, y + 0.2f * u, cell.right + 0.8f * u, y + 7.2f * u) to key
            Sketch.write(c, text, x, y + 4.6f * u, if (key == now) on else p)
            if (key == now) c.drawPath(Sketch.ring(cell, n + text.length), Sketch.pen(Sketch.RED, 0.4f * u))
            x += wide + 5 * u
        }
        val area = RectF(r.left, top + 0.2f * u, r.right + u, top + line * LINE * u + 7.2f * u)
        if (chosen) mark(c, area, n)
        spots += area to { part = Part.ROWS; this.row = n; step(row, 1) }
        // a tap on an option picks that one; the rest of the row steps to the next
        for ((cell, key) in cells) spots += cell to { part = Part.ROWS; this.row = n; row.set(key) }
        return top + 8 * u + line * LINE * u
    }

    private fun drawAction(c: Canvas, row: Row.Action, r: RectF, top: Float, n: Int, chosen: Boolean): Float {
        val p = ink(3f, Sketch.BLUE)
        val area = RectF(r.left, top + 0.2f * u, r.right + u, top + 7.2f * u)
        Sketch.mark(c, RectF(r.left + 1.2f * u, top + 3.4f * u, r.left + 1.8f * u + Sketch.measure(p, row.label), top + 5.4f * u), n)
        Sketch.write(c, row.label, r.left + 1.5f * u, top + 4.6f * u, p)
        val value = row.value()
        if (value.isNotEmpty()) Sketch.write(c, value, r.left + maxOf(26 * u, Sketch.measure(p, row.label) + 4.5f * u), top + 4.6f * u, ink(3f, Sketch.PENCIL))
        if (chosen) mark(c, area, n)
        spots += area to { part = Part.ROWS; this.row = n; row.run() }
        return top + 8 * u
    }

    /** Writes a text in several lines; returns where the next one may begin. */
    private fun text(c: Canvas, text: String, x: Float, top: Float, wide: Float, p: TextPaint, most: Int, marked: Boolean = false): Float {
        var y = top
        var count = 0
        for (part in text.split('\n')) {
            var line = ""
            fun flush() {
                if (count++ < most) {
                    if (marked) Sketch.mark(c, RectF(x, y - 1.4f * u, x + Sketch.measure(p, line), y + 0.7f * u), count)
                    Sketch.write(c, line, x, y, p)
                    y += p.fontSpacing * 1.06f
                }
            }
            for (word in part.split(' ')) {
                val longer = if (line.isEmpty()) word else "$line $word"
                if (line.isNotEmpty() && Sketch.measure(p, longer) > wide) { flush(); line = word } else line = longer
            }
            flush()
        }
        return y
    }
}

/** The height of one more line of options in a choice row, in the page's units. */
private const val LINE = 7f
