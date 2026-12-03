package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.RectF
import android.graphics.Typeface
import android.hardware.input.InputManager
import android.os.Build
import android.text.TextPaint
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import kotlin.math.max
import kotlin.math.min

/** One Turkish text in its place, for the translation of the whole screen. */
data class Patch(val turkish: String, val box: Box, val background: Int)

/** Writes the Turkish over whatever is on the screen; it never takes a key or a touch. */
@SuppressLint("ViewConstructor")
class Overlay(context: Context, private val settings: Settings) : View(context) {
    private var turkish = ""
    private var english = ""
    private var where: Box? = null
    private var place: Place? = null        // chosen on the laptop for this game
    private var ceiling: Float? = null      // highest English seen lately, so the Turkish does not jump
    private var patches: List<Patch> = emptyList()
    private var pieces: List<Piece<Bitmap>> = emptyList()       // from the laptop
    private val smooth = Paint(Paint.FILTER_BITMAP_FLAG)
    private var debug = ""
    private var note = ""
    /** Where the Turkish stands, as a share of the screen. */
    @Volatile var covered: Box? = null
        private set

    fun show(turkish: String, english: String = "", where: Box? = null, place: Place? = null) {
        if (turkish == this.turkish && where == this.where && english == this.english && place == this.place) return
        this.place = place
        this.turkish = turkish
        this.english = english
        this.where = where
        if (turkish.isEmpty()) covered = null
        invalidate()
    }

    fun showPieces(pieces: List<Piece<Bitmap>>) { if (pieces != this.pieces) { this.pieces = pieces; invalidate() } }
    fun showPatches(patches: List<Patch>) { this.patches = patches; invalidate() }
    fun showDebug(text: String) { if (text != debug) { debug = text; invalidate() } }
    fun showNote(text: String) { if (text != note) { note = text; invalidate() } }
    fun setCeiling(y: Float?) { if (y != ceiling) { ceiling = y; invalidate() } }

    /** Lines that fit, broken between words. */
    private fun wrap(text: String, paint: Paint, wide: Float): List<String> = text.split('\n').flatMap { part ->
        val out = mutableListOf<String>()
        var line = ""
        for (word in part.split(' ')) {
            val longer = if (line.isEmpty()) word else "$line $word"
            if (line.isNotEmpty() && Sketch.measure(paint, longer) > wide) { out += line; line = word } else line = longer
        }
        out + line
    }

    override fun onDraw(c: Canvas) {
        for (piece in pieces) with(piece.box) {
            c.drawBitmap(piece.picture, null, RectF(x * width, y * height, right * width, bottom * height), smooth)
        }
        for (patch in patches) drawPatch(c, patch)
        if (turkish.isNotEmpty() && patches.isEmpty()) drawTalk(c)
        if (note.isNotEmpty()) drawNote(c)
        if (debug.isNotEmpty()) drawDebug(c)
    }

    /** Makes the letters a little smaller before the Turkish gives up its place under the English. */
    private fun drawTalk(c: Canvas) {
        val place = place ?: Place(settings.place)
        if (place.kind == "below") {
            for (size in listOf(0.040f, 0.037f, 0.034f, 0.031f)) if (drawTalk(c, place, size, 0.88f)) return
            drawTalk(c, Place("above"), 0.040f, 0.66f)
        } else drawTalk(c, place, 0.040f, 0.66f)
    }

    private fun drawTalk(c: Canvas, place: Place, letters: Float, room: Float): Boolean {
        val paper = settings.style == "paper"
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = if (paper) Sketch.hand else Typeface.create("sans-serif", Typeface.BOLD)
            textSize = height * letters * settings.size / 100f
            isFakeBoldText = paper          // the pen of the handwriting is too thin for a room
        }
        var lines = wrap(turkish, paint, width * room)
        while (lines.size > 3 && paint.textSize > height * 0.026f) {
            paint.textSize *= 0.92f
            lines = wrap(turkish, paint, width * room)
        }
        val small = TextPaint(paint).apply { isFakeBoldText = false; textSize = paint.textSize * 0.62f; typeface = Typeface.create("sans-serif", Typeface.NORMAL) }
        val extra = if (settings.english && english.isNotEmpty()) wrap(english, small, width * room) else emptyList()
        val step = paint.fontSpacing
        val tall = lines.size * step + extra.size * small.fontSpacing + (if (extra.isEmpty()) 0f else step * 0.12f)
        val wide = max(lines.maxOf { Sketch.measure(paint, it) }, extra.maxOfOrNull { Sketch.measure(small, it) } ?: 0f)
        val padX = step * 0.45f
        val padY = step * 0.16f
        val middle = where?.let { it.centerX * width } ?: (width / 2f)
        val top = place.top(where, ceiling, (tall + 2 * padY) / height) ?: return false
        val bottom = top * height + tall + 2 * padY
        val left = (middle - wide / 2).coerceIn(padX + 4, max(padX + 4, width - wide - padX - 4))
        val box = RectF(left - padX, bottom - tall - 2 * padY, left + wide + padX, bottom)
        covered = Box(box.left / width, box.top / height, box.width() / width, box.height() / height)
        if (paper) {
            val sheet = Sketch.torn(box, turkish.length, step * 0.05f)
            c.drawPath(sheet, Sketch.fill(Color.argb(70, 0, 0, 0)).apply { setShadowLayer(8f, 2f, 3f, Color.argb(120, 0, 0, 0)) })
            c.drawPath(sheet, Sketch.fill(Sketch.PAPER))
            var y = box.top + padY + step
            while (y < box.bottom) { c.drawLine(box.left, y, box.right, y, Sketch.pen(Sketch.GRID, 1.5f)); y += step }
        } else {
            c.drawRoundRect(box, step * 0.3f, step * 0.3f, Sketch.fill(Color.argb(178, 12, 14, 18)))
        }
        var y = box.top + padY - paint.fontMetrics.ascent - (paint.fontMetrics.descent - paint.fontMetrics.ascent - step) / 2
        val name = splitSpeaker(turkish).first
        lines.forEachIndexed { n, text ->
            val x = left + (wide - Sketch.measure(paint, text)) / 2
            val head = if (n == 0 && name != null && text.startsWith("$name:")) "$name:" else ""
            if (!paper) paint.setShadowLayer(step * 0.07f, 0f, step * 0.03f, Color.argb(220, 0, 0, 0))
            if (head.isNotEmpty()) {
                paint.color = if (paper) Sketch.RED else Color.parseColor("#ffd166")
                Sketch.write(c, head, x, y, paint)
            }
            paint.color = if (paper) Sketch.BLUE else Color.WHITE
            Sketch.write(c, text.substring(head.length), x + Sketch.measure(paint, head), y, paint)
            y += step
        }
        small.color = if (paper) Sketch.FAINT else Color.argb(215, 230, 232, 238)
        y += paint.fontMetrics.descent - step - small.fontMetrics.ascent
        for (text in extra) {
            Sketch.write(c, text, left + (wide - Sketch.measure(small, text)) / 2, y, small)
            y += small.fontSpacing
        }
        return true
    }

    private fun drawPatch(c: Canvas, patch: Patch) {
        val area = RectF(patch.box.x * width, patch.box.y * height, patch.box.right * width, patch.box.bottom * height)
        val dark = Color.luminance(patch.background) < 0.4f
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            color = if (dark) Color.WHITE else Color.parseColor("#14161a")
            textSize = min(area.height(), height * 0.05f)
        }
        val widest = max(area.width() * 1.15f, height * 0.12f)
        var lines = wrap(patch.turkish, paint, widest)
        while ((lines.size * paint.fontSpacing > area.height() * 1.4f || lines.any { Sketch.measure(paint, it) > widest }) && paint.textSize > height * 0.018f) {
            paint.textSize *= 0.93f
            lines = wrap(patch.turkish, paint, widest)
        }
        val wide = lines.maxOf { Sketch.measure(paint, it) }
        val tall = lines.size * paint.fontSpacing
        val box = RectF(area.left - 6, area.centerY() - max(area.height(), tall) / 2 - 2,
            area.left + max(area.width(), wide) + 8, area.centerY() + max(area.height(), tall) / 2 + 2)
        c.drawRoundRect(box, 6f, 6f, Sketch.fill(patch.background))
        var y = area.centerY() - tall / 2 - paint.fontMetrics.ascent
        for (text in lines) { Sketch.write(c, text, area.left, y, paint); y += paint.fontSpacing }
    }

    /** A small sheet at the top right that tells what is going on. */
    private fun drawNote(c: Canvas) {
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.hand; textSize = height * 0.026f; color = Sketch.PENCIL }
        val lines = wrap(note, paint, width * 0.3f)
        val wide = lines.maxOf { Sketch.measure(paint, it) }
        val box = RectF(width - wide - height * 0.08f, height * 0.04f, width - height * 0.03f, height * 0.07f + lines.size * paint.fontSpacing)
        c.drawPath(Sketch.torn(box, 5, 3f), Sketch.fill(Color.parseColor("#ffec8a")).apply { setShadowLayer(8f, 2f, 3f, Color.argb(110, 0, 0, 0)) })
        var y = box.top + height * 0.015f - paint.fontMetrics.ascent
        for (text in lines) { Sketch.write(c, text, box.left + height * 0.025f, y, paint); y += paint.fontSpacing }
    }

    private fun drawDebug(c: Canvas) {
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { typeface = Typeface.MONOSPACE; textSize = height * 0.02f; color = Color.WHITE }
        val lines = wrap(debug, paint, width * 0.4f)
        c.drawRect(8f, 8f, width * 0.42f, 16f + lines.size * paint.fontSpacing, Sketch.fill(Color.argb(170, 0, 0, 0)))
        var y = 12f - paint.fontMetrics.ascent
        for (text in lines) { Sketch.write(c, text, 14f, y, paint); y += paint.fontSpacing }
    }

    fun attach() {
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
                WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,
            PixelFormat.TRANSLUCENT)
        params.gravity = Gravity.TOP or Gravity.START
        if (Build.VERSION.SDK_INT >= 28) {
            params.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
        }
        // on a phone a darker overlay would keep touches from the game below
        if (Build.VERSION.SDK_INT >= 31 && context.packageManager.hasSystemFeature(PackageManager.FEATURE_TOUCHSCREEN)) {
            params.alpha = context.getSystemService(InputManager::class.java).maximumObscuringOpacityForTouch
        }
        if (Build.VERSION.SDK_INT >= 30) params.fitInsetsTypes = 0
        context.getSystemService(WindowManager::class.java).addView(this, params)
    }

    fun detach() { runCatching { context.getSystemService(WindowManager::class.java).removeView(this) } }
}
