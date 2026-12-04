package com.efe.altyazitr

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.text.TextPaint
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.max
import kotlin.math.min

/** A picture of the PS5 translated as a whole: [found] texts were read on it, [patches] are their Turkish. */
class GameScreen(val picture: Bitmap, val patches: List<Patch>, val found: Int)

/** The translated texts of a whole screen as they travel from the phone to the television; the English stays behind. */
object Patches {
    const val MOST = 60
    const val LONGEST = 300

    fun toJson(patches: List<Patch>): JSONArray = JSONArray().apply {
        for (p in patches) put(JSONObject().put("turkish", p.turkish).put("bg", p.background)
            .put("box", JSONArray(listOf(p.box.x, p.box.y, p.box.w, p.box.h).map { it.toDouble() })))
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
            out += Patch(turkish, box, o.optInt("bg"))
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
        val dark = Color.luminance(patch.background) < 0.4f
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            color = if (dark) Color.WHITE else Color.parseColor("#14161a")
            textSize = min(area.height(), frame.height() * 0.05f)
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
        c.drawRoundRect(box, 6f, 6f, Sketch.fill(patch.background))
        if (english) c.drawRoundRect(box, 6f, 6f, Sketch.pen(Sketch.GOLD, 3f))
        var y = area.centerY() - tall / 2 - paint.fontMetrics.ascent
        for (line in lines) { Sketch.write(c, line, area.left, y, paint); y += paint.fontSpacing }
    }

    /** Where [patch] was drawn on [frame], roughly: for a finger. */
    fun spot(frame: RectF, patch: Patch) = RectF(frame.left + patch.box.x * frame.width() - 8, frame.top + patch.box.y * frame.height() - 8,
        frame.left + patch.box.right * frame.width() + 8, frame.top + patch.box.bottom * frame.height() + 8)
}
