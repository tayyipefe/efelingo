package com.efe.altyazitr

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ComposeShader
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.text.TextPaint
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/** A picture of the PS5 translated as a whole: [found] texts were read on it, [patches] are their Turkish. */
class GameScreen(val picture: Bitmap, val patches: List<Patch>, val found: Int)

/** The translated texts of a whole screen as they travel from the phone to the television; the English stays behind. */
object Patches {
    const val MOST = 60
    const val LONGEST = 300
    private const val EDGES = 2 * Backdrop.STEPS

    fun toJson(patches: List<Patch>): JSONArray = JSONArray().apply {
        for (p in patches) put(JSONObject().put("turkish", p.turkish).put("bg", p.background)
            .put("box", JSONArray(listOf(p.box.x, p.box.y, p.box.w, p.box.h).map { it.toDouble() })).apply {
                if (p.top.isNotEmpty() && p.top.size == p.bottom.size) put("top", JSONArray(p.top)).put("bot", JSONArray(p.bottom))
                p.ink?.let { put("ink", it) }
                if (p.lineHeight > 0f) put("lh", p.lineHeight.toDouble())
                p.blur?.let { put("blur", it.encode()).put("bw", it.width) }
            })
    }

    /** At most [EDGES] colours a side, the same number on both. */
    private fun edges(o: JSONObject): Pair<List<Int>, List<Int>> {
        val top = o.optJSONArray("top")
        val bottom = o.optJSONArray("bot")
        if (top == null || bottom == null || top.length() != bottom.length() || top.length() !in 2..EDGES) return emptyList<Int>() to emptyList()
        return List(top.length()) { top.optInt(it) } to List(bottom.length()) { bottom.optInt(it) }
    }

    fun from(json: JSONArray?): List<Patch> {
        if (json == null) return emptyList()
        val out = ArrayList<Patch>()
        for (i in 0 until json.length()) {
            if (out.size == MOST) break
            val o = json.optJSONObject(i) ?: continue
            val turkish = o.optString("turkish").take(LONGEST)
            val box = Shelf.box(o.optJSONArray("box")) ?: continue
            if (turkish.isBlank()) continue
            val (top, bottom) = edges(o)
            val ink = if (o.has("ink")) o.optInt("ink") else null
            val line = o.optDouble("lh", 0.0).toFloat().takeIf { it > 0f && it < 0.5f } ?: 0f
            val blur = Blur.decode(o.optInt("bw"), o.optString("blur").takeIf { o.has("blur") })
            out += Patch(turkish, box, o.optInt("bg"), "", top, bottom, ink, line, blur)
        }
        return out
    }
}

/** Draws one translated text where its English stood, on a piece of its own background colour. */
object PatchPainter {
    /** [frame]: where the picture the box is measured on stands; [english]: the original text instead. */
    fun draw(c: Canvas, frame: RectF, patch: Patch, english: Boolean = false) {
        val text = if (english && patch.english.isNotEmpty()) patch.english else patch.turkish
        val area = RectF(frame.left + patch.box.x * frame.width(), frame.top + patch.box.y * frame.height(),
            frame.left + patch.box.right * frame.width(), frame.top + patch.box.bottom * frame.height())
        val blur = patch.blur.takeIf { !english }
        val wipe = blur == null && !english && patch.top.size >= 2 && patch.top.size == patch.bottom.size
        val behind = blur?.average() ?: if (wipe) Backdrop.middle(patch.top + patch.bottom) else patch.background
        val dark = Color.luminance(behind or OPAQUE) < 0.4f
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            color = letters(patch.ink.takeIf { wipe }, behind, dark)
            textSize = if (patch.lineHeight > 0f) min(patch.lineHeight * frame.height() * 0.88f, frame.height() * 0.06f)
                else min(area.height(), frame.height() * 0.05f)
        }
        val widest = max(area.width() * 1.15f, frame.height() * 0.12f)
        var lines = TalkPainter.wrap(text, paint, widest)
        while ((lines.size * paint.fontSpacing > area.height() * 1.4f || lines.any { Sketch.measure(paint, it) > widest }) && paint.textSize > frame.height() * 0.018f) {
            paint.textSize *= 0.93f
            lines = TalkPainter.wrap(text, paint, widest)
        }
        val wide = lines.maxOf { Sketch.measure(paint, it) }
        val tall = lines.size * paint.fontSpacing
        val box = RectF(area.left - 6, area.centerY() - max(area.height(), tall) / 2 - 2,
            area.left + max(area.width(), wide) + 8, area.centerY() + max(area.height(), tall) / 2 + 2)
        when {
            blur != null -> {
                val around = Blur.around(patch.box, patch.lineHeight)
                val place = RectF(frame.left + around.x * frame.width(), frame.top + around.y * frame.height(),
                    frame.left + around.right * frame.width(), frame.top + around.bottom * frame.height())
                BlurPainter.draw(c, Behind(blur, place), box, 6f)
                // a veil under light letters, a light one under dark letters, and a soft edge round each letter
                val light = Color.luminance(paint.color) > 0.5f
                c.drawRoundRect(box, 6f, 6f, Sketch.fill(if (light) Color.argb(70, 0, 0, 0) else Color.argb(80, 255, 255, 255)))
                paint.setShadowLayer(paint.textSize * 0.12f, 0f, 0f, if (light) Color.argb(200, 0, 0, 0) else Color.argb(200, 255, 255, 255))
            }
            wipe -> wipe(c, box, area, patch)
            else -> c.drawRoundRect(box, 6f, 6f, Sketch.fill(patch.background))
        }
        if (english) c.drawRoundRect(box, 6f, 6f, Sketch.pen(Sketch.GOLD, 3f))
        var y = area.centerY() - tall / 2 - paint.fontMetrics.ascent
        // the controller's buttons stand out: amber on light letters, a deep amber on dark ones
        val button = if (Color.luminance(paint.color) > 0.5f) BUTTON_LIGHT else BUTTON_DARK
        for (line in lines) { TalkPainter.writeButtons(c, line, area.left, y, paint, button); y += paint.fontSpacing }
    }

    /**
     * The English goes under the game's own background: the colours over it, from left to right, fading into the
     * colours under it. Colours past the ends of the English go on as the last ones.
     */
    private fun wipe(c: Canvas, box: RectF, area: RectF, patch: Patch) {
        val x0 = area.left
        val x1 = max(area.right, area.left + 1f)
        val stops = FloatArray(patch.top.size) { (it + 0.5f) / patch.top.size }
        val over = LinearGradient(x0, 0f, x1, 0f, patch.top.map { it or OPAQUE }.toIntArray(), stops, Shader.TileMode.CLAMP)
        c.drawRoundRect(box, 4f, 4f, Paint(Paint.ANTI_ALIAS_FLAG).apply { shader = over })
        val under = LinearGradient(x0, 0f, x1, 0f, patch.bottom.map { it or OPAQUE }.toIntArray(), stops, Shader.TileMode.CLAMP)
        val fade = LinearGradient(0f, box.top, 0f, box.bottom, Color.TRANSPARENT, Color.BLACK, Shader.TileMode.CLAMP)
        c.drawRoundRect(box, 4f, 4f, Paint(Paint.ANTI_ALIAS_FLAG).apply { shader = ComposeShader(under, fade, PorterDuff.Mode.DST_IN) })
    }

    /** The game's own letter colour when it reads on the background; otherwise white or near black. */
    private fun letters(ink: Int?, behind: Int, dark: Boolean): Int {
        if (ink != null && abs(Color.luminance(ink or OPAQUE) - Color.luminance(behind or OPAQUE)) >= 0.3f) return ink or OPAQUE
        return if (dark) Color.WHITE else Color.parseColor("#14161a")
    }

    private const val OPAQUE = 0xFF shl 24
    private const val BUTTON_LIGHT = 0xFFFFB230.toInt()
    private const val BUTTON_DARK = 0xFFA3480A.toInt()

    /** Where [patch] was drawn on [frame], roughly: for a finger. */
    fun spot(frame: RectF, patch: Patch) = RectF(frame.left + patch.box.x * frame.width() - 8, frame.top + patch.box.y * frame.height() - 8,
        frame.left + patch.box.right * frame.width() + 8, frame.top + patch.box.bottom * frame.height() + 8)
}
