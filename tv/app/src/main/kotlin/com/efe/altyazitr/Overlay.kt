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
    private var look = Look()               // chosen on the phone that reads for this screen
    private var ceiling: Float? = null      // highest English seen lately, so the Turkish does not jump
    private var patches: List<Patch> = emptyList()
    private var pieces: List<Piece<Bitmap>> = emptyList()       // from the laptop
    private val smooth = Paint(Paint.FILTER_BITMAP_FLAG)
    private var debug = ""
    private var note = ""
    /** Where the Turkish stands, as a share of the screen. */
    @Volatile var covered: Box? = null
        private set

    fun show(turkish: String, english: String = "", where: Box? = null, place: Place? = null, look: Look = Look()) {
        if (turkish == this.turkish && where == this.where && english == this.english && place == this.place && look == this.look) return
        this.place = place
        this.look = look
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

    private fun wrap(text: String, paint: Paint, wide: Float) = TalkPainter.wrap(text, paint, wide)

    override fun onDraw(c: Canvas) {
        for (piece in pieces) with(piece.box) {
            c.drawBitmap(piece.picture, null, RectF(x * width, y * height, right * width, bottom * height), smooth)
        }
        for (patch in patches) drawPatch(c, patch)
        if (turkish.isNotEmpty() && patches.isEmpty()) drawTalk(c)
        if (note.isNotEmpty()) drawNote(c)
        if (debug.isNotEmpty()) drawDebug(c)
    }

    private fun drawTalk(c: Canvas) {
        val style = TalkPainter.Style(look.size ?: settings.size, (look.style ?: settings.style) == "paper", look.english ?: settings.english)
        val box = TalkPainter.draw(c, RectF(0f, 0f, width.toFloat(), height.toFloat()), turkish, english, where,
            place ?: settings.placeNow, ceiling, style) ?: return
        covered = Box(box.left / width, box.top / height, box.width() / width, box.height() / height)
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
