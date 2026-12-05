package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.text.TextPaint
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import java.util.Locale
import kotlin.math.hypot
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * The Görünüm page on the whole screen: a drawn television with a game's English on it, where the Turkish is
 * dragged to its place and made bigger with two fingers; on a television the arrow keys do it.
 */
@SuppressLint("ViewConstructor")
class Placer(
    context: Context,
    private val settings: Settings,
    private val television: Boolean,
    private val changed: () -> Unit,
    private val done: () -> Unit,
) : View(context) {
    private var place = settings.placeNow
    private var size = Placing.sized(settings.size)
    private val follow get() = place.kind == "below" || place.kind == "above"
    private val screen = RectF()
    private var talk: RectF? = null
    private val spots = mutableListOf<Pair<RectF, () -> Unit>>()
    private var grab = -1f          // the finger's distance under the top of the Turkish while it is dragged
    private var pinchFrom = 0f
    private var sizeFrom = size
    private var moved = false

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
        style = Paint.Style.FILL_AND_STROKE
        strokeWidth = size * u * 0.018f
    }

    override fun onDraw(c: Canvas) {
        spots.clear()
        val card = RectF(width - 50 * u, 4 * u, width - 4 * u, 96 * u)
        drawTelevision(c, RectF(4 * u, 3 * u, card.left - 5 * u, 86 * u))
        val hint = if (television) "Yukarı ve aşağı ok: yeri.  Sağ ve sol ok: boyu.  OK: takip et ya da sabit.  Geri: bitti."
        else "Türkçe yazıyı parmağınla tut ve kaydır. İki parmakla büyüt ya da küçült."
        val p = ink(2.9f, Color.parseColor("#c9d1e0"))
        var y = 91.5f * u
        for (line in TalkPainter.wrap(hint, p, card.left - 12 * u)) {
            Sketch.write(c, line, (card.left - Sketch.measure(p, line)) / 2, y, p)
            y += p.fontSpacing
        }
        drawCard(c, card)
    }

    private fun drawTelevision(c: Canvas, area: RectF) {
        val stand = 5 * u
        val bezel = 1.8f * u
        val wide = min(area.width() - 2 * bezel, (area.height() - stand - 2 * bezel) * 16 / 9)
        val tall = wide * 9 / 16
        screen.set(area.centerX() - wide / 2, area.top + bezel, area.centerX() + wide / 2, area.top + bezel + tall)
        val frame = RectF(screen.left - bezel, screen.top - bezel, screen.right + bezel, screen.bottom + bezel)
        c.drawPath(Path().apply {
            moveTo(frame.centerX() - 8 * u, frame.bottom); lineTo(frame.centerX() + 8 * u, frame.bottom)
            lineTo(frame.centerX() + 13 * u, frame.bottom + stand); lineTo(frame.centerX() - 13 * u, frame.bottom + stand); close()
        }, Sketch.fill(Color.parseColor("#1d2027")))
        c.drawRoundRect(frame, 1.4f * u, 1.4f * u, Sketch.fill(Color.parseColor("#111317")).apply { setShadowLayer(2 * u, 0f, 0.8f * u, Color.argb(140, 0, 0, 0)) })
        c.drawPath(Sketch.box(frame, 5, 0.25f * u), Sketch.pen(Color.parseColor("#5b6474"), 0.3f * u))

        // a night in a game, with its English where English usually stands
        c.save()
        c.clipRect(screen)
        night(c, screen)
        val english = Placing.SAMPLE_ENGLISH
        val style = TalkPainter.Style(size, settings.style == "paper", settings.english, settings.textColor, settings.nameColor, settings.boxColor)
        val behind = if (settings.boxColor == TalkColors.BLUR && settings.style != "paper") Behind(nightBlur, screen) else null
        talk = TalkPainter.draw(c, screen, Placing.SAMPLE_TURKISH, Placing.SAMPLE_ENGLISH_TEXT, english, place, null, style, behind)
        c.restore()

        // a dashed pencil line round the Turkish, with arrows: it can be moved
        talk?.let { box ->
            val line = RectF(box.left - 0.8f * u, box.top - 0.8f * u, box.right + 0.8f * u, box.bottom + 0.8f * u)
            c.drawRoundRect(line, u, u, Sketch.pen(Sketch.RED, 0.3f * u).apply { pathEffect = DashPathEffect(floatArrayOf(1.4f * u, 0.9f * u), 0f) })
            val x = line.right + 2.2f * u
            val arrow = Sketch.fill(Sketch.RED)
            c.drawPath(Path().apply { moveTo(x, line.top - 0.4f * u); lineTo(x - 1.2f * u, line.top + 1.4f * u); lineTo(x + 1.2f * u, line.top + 1.4f * u); close() }, arrow)
            c.drawPath(Path().apply { moveTo(x, line.bottom + 0.4f * u); lineTo(x - 1.2f * u, line.bottom - 1.4f * u); lineTo(x + 1.2f * u, line.bottom - 1.4f * u); close() }, arrow)
        }
    }

    /** A night in a game on the drawn television [s], with its English where English usually stands. */
    private fun night(c: Canvas, s: RectF) {
        val wide = s.width()
        val tall = s.height()
        c.drawRect(s, Paint().apply { shader = LinearGradient(0f, s.top, 0f, s.bottom, Color.parseColor("#2c4260"), Color.parseColor("#0c1017"), Shader.TileMode.CLAMP) })
        c.drawCircle(s.left + wide * 0.8f, s.top + tall * 0.2f, tall * 0.065f, Sketch.fill(Color.argb(210, 236, 231, 210)))
        hills(c, s, 0.58f, Color.parseColor("#1a2332"), 1)
        hills(c, s, 0.7f, Color.parseColor("#0d1219"), 2)
        val english = Placing.SAMPLE_ENGLISH
        val en = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = Typeface.create("sans-serif", Typeface.NORMAL)
            textSize = tall * 0.036f
            color = Color.WHITE
            setShadowLayer(tall * 0.004f, 0f, tall * 0.002f, Color.BLACK)
        }
        while (en.measureText(Placing.SAMPLE_ENGLISH_TEXT) > wide * english.w && en.textSize > tall * 0.02f) en.textSize *= 0.94f
        c.drawText(Placing.SAMPLE_ENGLISH_TEXT, s.left + english.centerX * wide - en.measureText(Placing.SAMPLE_ENGLISH_TEXT) / 2,
            s.top + english.bottom * tall - en.descent(), en)
    }

    /** The same night, small and blurred: what Bulanık shows behind the Turkish. */
    private val nightBlur: Blur by lazy {
        val wide = 320
        val tall = 180
        val picture = Bitmap.createBitmap(wide, tall, Bitmap.Config.ARGB_8888)
        night(Canvas(picture), RectF(0f, 0f, wide.toFloat(), tall.toFloat()))
        val pixels = IntArray(wide * tall).also { picture.getPixels(it, 0, wide, 0, 0, wide, tall) }
        picture.recycle()
        Blur.of(pixels, wide, tall, Box(0f, 0f, 1f, 1f), Blur.SHEET_WIDE, Blur.SHEET_TALL)
    }

    private fun hills(c: Canvas, s: RectF, at: Float, color: Int, seed: Int) {
        val path = Path().apply {
            moveTo(s.left, s.bottom)
            var x = s.left
            lineTo(x, s.top + s.height() * at)
            var n = seed
            while (x < s.right) {
                val step = s.width() * (0.12f + 0.05f * (n % 3))
                val rise = s.height() * (if (n % 2 == 0) -0.06f else 0.05f)
                quadTo(x + step / 2, s.top + s.height() * at + rise, x + step, s.top + s.height() * at)
                x += step
                n++
            }
            lineTo(s.right, s.bottom)
            close()
        }
        c.drawPath(path, Sketch.fill(color))
    }

    private fun drawCard(c: Canvas, card: RectF) {
        c.drawRoundRect(card, 1.6f * u, 1.6f * u, Sketch.fill(Sketch.PAPER).apply { setShadowLayer(2 * u, 0f, 0.8f * u, Color.argb(130, 0, 0, 0)) })
        Sketch.squares(c, RectF(card.left + 0.6f * u, card.top + 0.6f * u, card.right - 0.6f * u, card.bottom - 0.6f * u), 4.2f * u)
        val left = card.left + 3.5f * u
        val inner = card.right - 3.5f * u
        val head = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.title; textSize = 7 * u; color = Sketch.RED }
        Sketch.write(c, "Yazının yeri", left, card.top + 9.5f * u, head)
        c.drawPath(Sketch.line(left, card.top + 11.5f * u, left + Sketch.measure(head, "Yazının yeri"), card.top + 11.5f * u, 4, 0.25f * u), Sketch.pen(Sketch.RED, 0.35f * u))

        Sketch.write(c, "Nerede dursun?", left, card.top + 18 * u, ink(2.8f, Sketch.FAINT))
        option(c, RectF(left, card.top + 20 * u, inner, card.top + 28 * u), "İngilizceyi takip et", follow, 1) { choose(true) }
        option(c, RectF(left, card.top + 29.5f * u, inner, card.top + 37.5f * u), "Sabit yer", !follow, 2) { choose(false) }
        val about = if (follow) "İngilizce nereye giderse Türkçe onun altında ya da üstünde, aynı uzaklıkta durur."
        else "Türkçe hep burada durur, İngilizce nerede olursa olsun."
        var y = card.top + 42 * u
        val faint = ink(2.6f, Sketch.FAINT)
        for (line in TalkPainter.wrap(about, faint, inner - left).take(3)) { Sketch.write(c, line, left, y, faint); y += faint.fontSpacing }

        Sketch.write(c, "Yazı boyu", left, card.top + 58 * u, ink(2.8f, Sketch.FAINT))
        val row = card.top + 60 * u
        sign(c, RectF(left, row, left + 9 * u, row + 9 * u), "−") { resize(-10) }
        sign(c, RectF(inner - 9 * u, row, inner, row + 9 * u), "+") { resize(10) }
        val big = ink(3.6f, Sketch.BLUE, true)
        val name = Placing.sizeName(size).replaceFirstChar { it.titlecase(Locale.forLanguageTag("tr")) }
        Sketch.write(c, name, (left + inner) / 2 - Sketch.measure(big, name) / 2, row + 5.8f * u, big)

        val finish = RectF(left, card.bottom - 15 * u, inner, card.bottom - 4 * u)
        c.drawRoundRect(finish, 1.6f * u, 1.6f * u, Sketch.fill(Sketch.MARKER))
        c.drawPath(Sketch.box(finish, 7, 0.3f * u), Sketch.pen(Sketch.PENCIL, 0.35f * u))
        val word = ink(4.6f, Sketch.BLUE, true)
        val x = finish.centerX() - Sketch.measure(word, "Bitti") / 2 + 2.4f * u
        Sketch.write(c, "Bitti", x, finish.centerY() - (word.ascent() + word.descent()) / 2, word)
        c.drawPath(Path().apply {
            moveTo(x - 6.4f * u, finish.centerY()); lineTo(x - 4.6f * u, finish.centerY() + 1.8f * u); lineTo(x - 1.6f * u, finish.centerY() - 2 * u)
        }, Sketch.pen(Sketch.GREEN, 0.7f * u))
        spots += finish to done
    }

    private fun option(c: Canvas, r: RectF, text: String, chosen: Boolean, seed: Int, run: () -> Unit) {
        c.drawRoundRect(r, u, u, Sketch.fill(if (chosen) Color.parseColor("#e6ecfb") else Sketch.PAPER))
        c.drawPath(Sketch.box(r, seed, 0.2f * u), Sketch.pen(if (chosen) Sketch.RED else Sketch.PENCIL, (if (chosen) 0.45f else 0.25f) * u))
        val dot = RectF(r.left + 1.6f * u, r.centerY() - 1.4f * u, r.left + 4.4f * u, r.centerY() + 1.4f * u)
        c.drawOval(dot, Sketch.pen(Sketch.PENCIL, 0.25f * u))
        if (chosen) c.drawOval(RectF(dot.left + 0.6f * u, dot.top + 0.6f * u, dot.right - 0.6f * u, dot.bottom - 0.6f * u), Sketch.fill(Sketch.BLUE))
        val p = ink(3f, if (chosen) Sketch.BLUE else Sketch.PENCIL, chosen)
        Sketch.write(c, text, r.left + 6 * u, r.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += r to run
    }

    private fun sign(c: Canvas, r: RectF, text: String, run: () -> Unit) {
        c.drawRoundRect(r, u, u, Sketch.fill(Color.parseColor("#dfe4f2")))
        c.drawPath(Sketch.box(r, text.length + 3, 0.2f * u), Sketch.pen(Sketch.PENCIL, 0.3f * u))
        val p = ink(6f, Sketch.BLUE, true)
        Sketch.write(c, text, r.centerX() - Sketch.measure(p, text) / 2, r.centerY() - (p.ascent() + p.descent()) / 2, p)
        spots += r to run
    }

    // changing ------------------------------------------------------------------------------
    private fun tallNow() = talk?.let { it.height() / screen.height() }
    private fun topNow() = talk?.let { (it.top - screen.top) / screen.height() }

    private fun choose(followNow: Boolean) {
        if (follow == followNow) return
        val top = topNow() ?: return
        place = Placing.dragged(followNow, top, tallNow() ?: return, Placing.SAMPLE_ENGLISH)
        save()
    }

    private fun resize(by: Int) {
        size = Placing.sized(size + by)
        save()
    }

    private fun nudge(by: Float) {
        val top = topNow() ?: return
        place = Placing.nudged(place, follow, top, tallNow() ?: return, by, Placing.SAMPLE_ENGLISH)
        save()
    }

    private fun dragTo(y: Float) {
        val tall = tallNow() ?: return
        place = Placing.dragged(follow, (y - grab - screen.top) / screen.height(), tall, Placing.SAMPLE_ENGLISH)
        moved = true
        invalidate()
    }

    private fun save() {
        settings.place = place.kind
        settings.move = place.move
        settings.size = size
        invalidate()
        changed()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                moved = false
                grab = -1f
                if (screen.contains(e.x, e.y)) talk?.let { box ->
                    // held on the Turkish it moves with the finger; elsewhere on the television it jumps under it
                    grab = if (e.y in box.top - 3 * u..box.bottom + 3 * u) (e.y - box.top).coerceIn(0f, box.height()) else box.height() / 2
                    dragTo(e.y)
                }
            }
            MotionEvent.ACTION_POINTER_DOWN -> if (e.pointerCount == 2) {
                grab = -1f
                pinchFrom = spread(e)
                sizeFrom = size
            }
            MotionEvent.ACTION_MOVE -> when {
                e.pointerCount >= 2 && pinchFrom > 0f -> {
                    val now = Placing.sized((sizeFrom * spread(e) / pinchFrom).roundToInt())
                    if (now != size) { size = now; invalidate() }
                    moved = true
                }
                grab >= 0f -> dragTo(e.y)
            }
            MotionEvent.ACTION_POINTER_UP -> pinchFrom = 0f
            MotionEvent.ACTION_UP -> {
                if (moved) save() else spots.lastOrNull { it.first.contains(e.x, e.y) }?.second?.invoke()
                grab = -1f
                pinchFrom = 0f
                moved = false
            }
            MotionEvent.ACTION_CANCEL -> { grab = -1f; pinchFrom = 0f; if (moved) save(); moved = false }
        }
        return true
    }

    private fun spread(e: MotionEvent) = hypot(e.getX(0) - e.getX(1), e.getY(0) - e.getY(1)).coerceAtLeast(1f)

    /** The remote control's keys; false for keys this page leaves alone. */
    fun key(event: KeyEvent): Boolean {
        val code = event.keyCode
        if (code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_ESCAPE) {
            if (event.action == KeyEvent.ACTION_UP) done()
            return true
        }
        if (code !in KEYS) return false
        if (event.action != KeyEvent.ACTION_DOWN) return true
        when (code) {
            KeyEvent.KEYCODE_DPAD_UP -> nudge(-STEP)
            KeyEvent.KEYCODE_DPAD_DOWN -> nudge(STEP)
            KeyEvent.KEYCODE_DPAD_LEFT -> resize(-10)
            KeyEvent.KEYCODE_DPAD_RIGHT -> resize(10)
            else -> choose(!follow)
        }
        return true
    }

    private companion object {
        const val STEP = 0.02f
        val KEYS = setOf(KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT,
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_BUTTON_A)
    }
}
