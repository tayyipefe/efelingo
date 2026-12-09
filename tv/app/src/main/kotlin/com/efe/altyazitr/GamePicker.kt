package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.text.TextPaint
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import kotlin.math.abs
import kotlin.math.max

/**
 * The game picker on the whole screen: a card for every game the phone knows, "Her oyun" first. The chosen game's
 * names stay as they are written in the Turkish and its terms take their given Turkish; only names, never a script.
 */
@SuppressLint("ViewConstructor")
class GamePicker(
    context: Context,
    packs: List<GamePack>,
    private val chosen: String,
    remote: Boolean,
    private val pick: (String) -> Unit,
    private val done: () -> Unit,
) : View(context) {
    private val cards: List<GamePack> = listOf(GamePack()) + packs.filter { it.game.isNotBlank() }
    private var focus = cards.indexOfFirst { it.game == chosen }.coerceAtLeast(0)
    private var keyed = remote          // a television shows where the remote control stands from the start
    private var okDown = false          // the OK that opened this page lets go here; only a whole press picks
    private var scroll = 0f
    private var placed = false
    private val spots = mutableListOf<Pair<RectF, () -> Unit>>()
    private var downY = 0f
    private var downScroll = 0f
    private var dragging = false
    private var grid = PickerGrid(cards.size, 1)
    private val area = RectF()
    private var pitch = 1f

    init {
        setBackgroundColor(FilmView.DESK)
        isFocusable = true
        isFocusableInTouchMode = true
    }

    private val u get() = height / 100f
    private fun ink(size: Float, color: Int, bold: Boolean = false) = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Sketch.hand
        textSize = size * u
        this.color = color
        isFakeBoldText = bold
    }

    override fun onDraw(c: Canvas) {
        spots.clear()
        if (width == 0 || height == 0) return
        val paper = RectF(3 * u, 3 * u, width - 3 * u, height - 3 * u)
        c.drawRoundRect(paper, 1.6f * u, 1.6f * u, Sketch.fill(Sketch.PAPER).apply { setShadowLayer(2 * u, 0f, 0.8f * u, Color.argb(130, 0, 0, 0)) })
        Sketch.squares(c, RectF(paper.left + 0.6f * u, paper.top + 0.6f * u, paper.right - 0.6f * u, paper.bottom - 0.6f * u), 4.2f * u)
        c.drawLine(paper.left + 15 * u, paper.top, paper.left + 15 * u, paper.bottom, Sketch.pen(Color.parseColor("#f0a6a0"), 0.25f * u))

        val head = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.title; textSize = 6.4f * u; color = Sketch.RED }
        val title = "Oyun seç"
        Sketch.write(c, title, paper.left + 19 * u, paper.top + 9 * u, head)
        c.drawPath(Sketch.line(paper.left + 19 * u, paper.top + 10.8f * u, paper.left + 19 * u + Sketch.measure(head, title), paper.top + 10.8f * u, 4, 0.25f * u),
            Sketch.pen(Sketch.RED, 0.35f * u))
        val close = RectF(paper.right - 22 * u, paper.top + 2.5f * u, paper.right - 3 * u, paper.top + 10.5f * u)
        c.drawRoundRect(close, 1.4f * u, 1.4f * u, Sketch.fill(Sketch.MARKER))
        c.drawPath(Sketch.box(close, 9, 0.25f * u), Sketch.pen(Sketch.PENCIL, 0.35f * u))
        val shut = ink(3.4f, Sketch.BLUE, true)
        Sketch.write(c, "Kapat", close.centerX() - Sketch.measure(shut, "Kapat") / 2, close.centerY() - (shut.ascent() + shut.descent()) / 2, shut)
        spots += close to done

        val say = ink(2.7f, Sketch.PENCIL)
        val room = close.left - paper.left - 21 * u
        Sketch.write(c, fit("${cards.size - 1} oyun. Seçtiğin oyunun kişi ve yer adları çevrilmez, terimleri doğru çevrilir.", say, room),
            paper.left + 19 * u, paper.top + 15 * u, say)
        Sketch.write(c, fit("Oyunun burada yoksa \"Her oyun\" ile de çalışır; laptoptaki Efelingo da oyun gönderebilir.", say, room),
            paper.left + 19 * u, paper.top + 18.6f * u, say)

        // the cards
        area.set(paper.left + 19 * u, paper.top + 21.5f * u, paper.right - 5 * u, paper.bottom - 2 * u)
        val gap = 2 * u
        val columns = max(1, ((area.width() + gap) / (34 * u + gap)).toInt())
        grid = PickerGrid(cards.size, columns)
        val cardWide = (area.width() - gap * (columns - 1)) / columns
        val cardTall = 15 * u
        pitch = cardTall + gap
        if (!placed) { scroll = grid.reveal(focus, 0f, pitch, area.height()); placed = true }
        scroll = grid.clamp(scroll, pitch, area.height())

        c.save()
        c.clipRect(area)
        for ((index, pack) in cards.withIndex()) {
            val top = area.top + (index / columns) * pitch - scroll
            if (top > area.bottom || top + cardTall < area.top) continue
            val left = area.left + (index % columns) * (cardWide + gap)
            val card = RectF(left, top, left + cardWide, top + cardTall)
            drawCard(c, card, index, pack)
            val hit = RectF(card)
            if (hit.intersect(area)) spots += hit to { choose(index) }
        }
        c.restore()

        // a thin bar shows where in the list this is
        val whole = grid.rows * pitch
        if (whole > area.height() + 1) {
            val track = RectF(area.right + 1.6f * u, area.top, area.right + 2.4f * u, area.bottom)
            c.drawRoundRect(track, 0.4f * u, 0.4f * u, Sketch.fill(Color.argb(40, 0, 0, 0)))
            val knob = max(4 * u, track.height() * area.height() / whole)
            val y = track.top + (track.height() - knob) * (scroll / (whole - area.height()))
            c.drawRoundRect(RectF(track.left, y, track.right, y + knob), 0.4f * u, 0.4f * u, Sketch.fill(Sketch.BLUE))
        }
    }

    private fun drawCard(c: Canvas, card: RectF, index: Int, pack: GamePack) {
        val any = index == 0
        val picked = pack.game == chosen
        val tint = if (any) Color.parseColor("#e6ecfb") else Sketch.TABS[Math.floorMod(pack.game.hashCode(), Sketch.TABS.size)]
        c.drawRoundRect(card, 1.2f * u, 1.2f * u, Sketch.fill(tint).apply { if (!any) alpha = 90 })
        c.drawRoundRect(card, 1.2f * u, 1.2f * u, Sketch.fill(Color.argb(if (picked) 0 else 70, 255, 255, 255)))
        val outline = when {
            keyed && index == focus -> Sketch.pen(Sketch.RED, 0.55f * u)
            picked -> Sketch.pen(Sketch.GREEN, 0.5f * u)
            else -> Sketch.pen(Sketch.PENCIL, 0.22f * u)
        }
        c.drawPath(Sketch.box(card, index + 3, 0.2f * u), outline)

        val pad = 1.6f * u
        val tick = if (picked) 4.4f * u else 0f
        val name = ink(2.9f, Sketch.BLUE, true)
        val wide = card.width() - 2 * pad - tick
        var lines = TalkPainter.wrap(if (any) "Her oyun" else pack.game, name, wide)
        if (lines.size > 2) lines = listOf(lines[0], fit(lines.drop(1).joinToString(" "), name, wide))
        var y = card.top + pad - name.ascent()
        for (line in lines) { Sketch.write(c, fit(line, name, wide), card.left + pad, y, name); y += name.fontSpacing * 0.92f }
        val small = ink(2.3f, Sketch.PENCIL)
        val about = when {
            any -> "Oyun bilgisi kullanılmaz"
            pack.size > 0 -> "${pack.names.size} isim, ${pack.size} hazır çeviri"
            pack.terms.isNotEmpty() -> "${pack.names.size} isim, ${pack.terms.size} terim"
            else -> "${pack.names.size} isim"
        }
        Sketch.write(c, fit(about, small, card.width() - 2 * pad), card.left + pad, card.bottom - pad * 0.8f, small)
        if (picked) {
            val x = card.right - pad - 2.6f * u
            val m = card.top + pad + 1.6f * u
            c.drawPath(Path().apply { moveTo(x - 1.4f * u, m); lineTo(x, m + 1.4f * u); lineTo(x + 2.4f * u, m - 1.6f * u) }, Sketch.pen(Sketch.GREEN, 0.7f * u))
        }
    }

    private fun fit(text: String, p: Paint, wide: Float): String {
        if (Sketch.measure(p, text) <= wide) return text
        var cut = text
        while (cut.length > 1 && Sketch.measure(p, "$cut…") > wide) cut = cut.dropLast(1)
        return cut.trimEnd() + "…"
    }

    private fun choose(index: Int) {
        val game = cards.getOrNull(index)?.game ?: return
        pick(game)
        done()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> { downY = e.y; downScroll = scroll; dragging = false }
            MotionEvent.ACTION_MOVE -> {
                val dy = e.y - downY
                if (!dragging && abs(dy) > 2.5f * u) dragging = true
                if (dragging) { scroll = grid.clamp(downScroll - dy, pitch, area.height()); invalidate() }
            }
            MotionEvent.ACTION_UP -> if (!dragging) spots.lastOrNull { it.first.contains(e.x, e.y) }?.second?.invoke()
        }
        return true
    }

    /** The remote control: the arrows walk the cards, OK picks one, back closes. */
    fun key(event: KeyEvent): Boolean {
        val way = when (event.keyCode) {
            KeyEvent.KEYCODE_BACK, KeyEvent.KEYCODE_ESCAPE -> { if (event.action == KeyEvent.ACTION_UP) done(); return true }
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_NUMPAD_ENTER -> {
                if (event.action == KeyEvent.ACTION_DOWN) okDown = true
                else if (event.action == KeyEvent.ACTION_UP && okDown) {
                    okDown = false
                    if (keyed) choose(focus) else { keyed = true; invalidate() }
                }
                return true
            }
            KeyEvent.KEYCODE_DPAD_LEFT -> PickerGrid.LEFT
            KeyEvent.KEYCODE_DPAD_RIGHT -> PickerGrid.RIGHT
            KeyEvent.KEYCODE_DPAD_UP -> PickerGrid.UP
            KeyEvent.KEYCODE_DPAD_DOWN -> PickerGrid.DOWN
            else -> return false
        }
        if (event.action != KeyEvent.ACTION_DOWN) return true
        if (keyed) focus = grid.move(focus, way)
        keyed = true
        scroll = grid.reveal(focus, scroll, pitch, area.height())
        invalidate()
        return true
    }
}
