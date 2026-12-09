package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.text.TextPaint
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import kotlin.math.min

/**
 * Ekranı çevir on the phone: the PS5's picture as it was when asked, every English text on it covered by its Turkish.
 * A finger on a text shows its English for a while, to learn from it.
 */
@SuppressLint("ViewConstructor")
class ScreenView(
    context: Context,
    private var screen: GameScreen,
    private val again: () -> Unit,
    private val done: () -> Unit,
) : View(context) {
    private val frame = RectF()
    private val spots = mutableListOf<Pair<RectF, () -> Unit>>()
    private var english: Patch? = null
    private var asking = false

    init {
        setBackgroundColor(Color.BLACK)
        isFocusable = true
        isFocusableInTouchMode = true
    }

    /** A newer translation of the screen came. */
    fun show(next: GameScreen) {
        screen = next
        english = null
        asking = false
        invalidate()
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
        val picture = screen.picture
        val bar = 11 * u
        val room = RectF(0f, 0f, width.toFloat(), height - bar)
        val scale = min(room.width() / picture.width, room.height() / picture.height)
        val w = picture.width * scale
        val h = picture.height * scale
        frame.set(room.centerX() - w / 2, room.top, room.centerX() + w / 2, room.top + h)
        c.drawBitmap(picture, null, frame, Paint(Paint.FILTER_BITMAP_FLAG))
        for (patch in screen.patches) {
            PatchPainter.draw(c, frame, patch, english === patch)
            spots += PatchPainter.spot(frame, patch) to { english = if (english === patch) null else patch; invalidate() }
        }

        // the bar under the picture: what this is, and its two buttons
        val strip = RectF(0f, height - bar, width.toFloat(), height.toFloat())
        c.drawRect(strip, Sketch.fill(FilmView.DESK))
        val say = when {
            asking -> "Ekran yeniden çevriliyor..."
            screen.patches.isEmpty() -> "Bu ekranda çevrilecek İngilizce yazı bulunamadı."
            english != null -> "İngilizcesi: ${english?.english}"
            else -> "${screen.patches.size} yazı çevrildi. Bir yazıya dokun: İngilizcesi görünür."
        }
        val p = ink(3.2f, Color.parseColor("#e6e9ef"))
        var text = say
        val room2 = width - 62 * u
        while (Sketch.measure(p, text) > room2 && text.length > 4) text = text.dropLast(2) + "…"
        Sketch.write(c, text, 3 * u, strip.centerY() - (p.ascent() + p.descent()) / 2, p)
        button(c, RectF(width - 56 * u, strip.top + 1.6f * u, width - 29 * u, strip.bottom - 1.6f * u), "Yeniden çevir", Color.parseColor("#dfe4f2")) {
            if (!asking) { asking = true; invalidate(); again() }
        }
        button(c, RectF(width - 26 * u, strip.top + 1.6f * u, width - 3 * u, strip.bottom - 1.6f * u), "Kapat", Sketch.MARKER, done)
    }

    private fun button(c: Canvas, r: RectF, text: String, color: Int, run: () -> Unit) {
        c.drawRoundRect(r, 1.2f * u, 1.2f * u, Sketch.fill(color))
        c.drawPath(Sketch.box(r, text.length, 0.2f * u), Sketch.pen(Sketch.PENCIL, 0.3f * u))
        val p = ink(3.4f, Sketch.BLUE, true)
        Sketch.write(c, text, r.centerX() - Sketch.measure(p, text) / 2, r.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += r to run
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (e.actionMasked == MotionEvent.ACTION_UP) {
            val hit = spots.lastOrNull { it.first.contains(e.x, e.y) }
            if (hit != null) hit.second() else if (english != null) { english = null; invalidate() }
        }
        return true
    }

    /** The remote control's keys: back closes, OK translates again. */
    fun key(event: KeyEvent): Boolean {
        when (event.keyCode) {
            KeyEvent.KEYCODE_BACK, KeyEvent.KEYCODE_ESCAPE -> { if (event.action == KeyEvent.ACTION_UP) done(); return true }
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> {
                if (event.action == KeyEvent.ACTION_UP && !asking) { asking = true; invalidate(); again() }
                return true
            }
        }
        return false
    }
}
