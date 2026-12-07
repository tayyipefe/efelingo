package com.efe.altyazitr

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.text.TextPaint
import com.efe.altyazitr.steady.ButtonNames
import kotlin.math.max

/** Draws one Turkish talk in its box: over the game, and on the drawn television of the Görünüm page. */
object TalkPainter {
    /** [size] in percent; [english] the English is written small under the Turkish; the colours are TalkColors keys. */
    data class Style(
        val size: Int, val paper: Boolean, val english: Boolean,
        val text: String = TalkColors.TEXT, val name: String = TalkColors.NAME, val box: String = TalkColors.BOX,
    )

    /** Lines that fit, broken between words. */
    fun wrap(text: String, paint: Paint, wide: Float): List<String> = text.split('\n').flatMap { part ->
        val out = mutableListOf<String>()
        var line = ""
        for (word in part.split(' ')) {
            val longer = if (line.isEmpty()) word else "$line $word"
            if (line.isNotEmpty() && Sketch.measure(paint, longer) > wide) { out += line; line = word } else line = longer
        }
        out + line
    }

    /**
     * Draws [turkish] in [frame] (the screen of the game); returns where its box stands. Under the English the
     * letters get a little smaller before the Turkish gives up its place there and goes above it.
     */
    fun draw(
        c: Canvas, frame: RectF, turkish: String, english: String, where: Box?, place: Place, ceiling: Float?, style: Style,
        behind: Behind? = null,
    ): RectF? {
        if (place.kind == "below") {
            for (size in listOf(0.040f, 0.037f, 0.034f, 0.031f)) drawAt(c, frame, turkish, english, where, place, ceiling, style, size, 0.88f, behind)?.let { return it }
            return drawAt(c, frame, turkish, english, where, Place("above"), ceiling, style, 0.040f, 0.66f, behind)
        }
        return drawAt(c, frame, turkish, english, where, place, ceiling, style, 0.040f, 0.66f, behind)
    }

    /** [behind]: the game blurred, for the Bulanık box; without it that box is a plain one. */
    private fun drawAt(
        c: Canvas, frame: RectF, turkish: String, english: String, where: Box?, place: Place, ceiling: Float?, style: Style,
        letters: Float, room: Float, behind: Behind?,
    ): RectF? {
        val width = frame.width()
        val height = frame.height()
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = if (style.paper) Sketch.hand else Typeface.create("sans-serif", Typeface.BOLD)
            textSize = height * letters * style.size / 100f
            isFakeBoldText = style.paper          // the pen of the handwriting is too thin for a room
        }
        var lines = wrap(turkish, paint, width * room)
        while (lines.size > 3 && paint.textSize > height * 0.026f) {
            paint.textSize *= 0.92f
            lines = wrap(turkish, paint, width * room)
        }
        val small = TextPaint(paint).apply { isFakeBoldText = false; textSize = paint.textSize * 0.62f; typeface = Typeface.create("sans-serif", Typeface.NORMAL) }
        val extra = if (style.english && english.isNotEmpty()) wrap(english, small, width * room) else emptyList()
        val step = paint.fontSpacing
        val tall = lines.size * step + extra.size * small.fontSpacing + (if (extra.isEmpty()) 0f else step * 0.12f)
        val wide = max(lines.maxOf { Sketch.measure(paint, it) }, extra.maxOfOrNull { Sketch.measure(small, it) } ?: 0f)
        val padX = step * 0.45f
        val padY = step * 0.16f
        val middle = frame.left + (where?.let { it.centerX * width } ?: (width / 2f))
        val top = place.top(where, ceiling, (tall + 2 * padY) / height) ?: return null
        val bottom = frame.top + top * height + tall + 2 * padY
        val left = (middle - wide / 2).coerceIn(frame.left + padX + 4, max(frame.left + padX + 4, frame.right - wide - padX - 4))
        val box = RectF(left - padX, bottom - tall - 2 * padY, left + wide + padX, bottom)
        val backing = if (style.paper) null else TalkColors.box(style.box)
        val edged = !style.paper && backing == null      // no box: a dark edge round every letter
        if (style.paper) {
            val sheet = Sketch.torn(box, turkish.length, step * 0.05f)
            c.drawPath(sheet, Sketch.fill(Color.argb(70, 0, 0, 0)).apply { setShadowLayer(8f, 2f, 3f, Color.argb(120, 0, 0, 0)) })
            c.drawPath(sheet, Sketch.fill(Sketch.PAPER))
            var y = box.top + padY + step
            while (y < box.bottom) { c.drawLine(box.left, y, box.right, y, Sketch.pen(Sketch.GRID, 1.5f)); y += step }
        } else if (behind != null && style.box == TalkColors.BLUR) {
            BlurPainter.draw(c, behind, box, step * 0.3f)
            c.drawRoundRect(box, step * 0.3f, step * 0.3f, Sketch.fill(Color.argb(75, 0, 0, 0)))
        } else {
            backing?.let { c.drawRoundRect(box, step * 0.3f, step * 0.3f, Sketch.fill(it)) }
        }
        var y = box.top + padY - paint.fontMetrics.ascent - (paint.fontMetrics.descent - paint.fontMetrics.ascent - step) / 2
        val name = splitSpeaker(turkish).first
        lines.forEachIndexed { n, text ->
            val x = left + (wide - Sketch.measure(paint, text)) / 2
            val head = if (n == 0 && name != null && text.startsWith("$name:")) "$name:" else ""
            if (!style.paper) paint.setShadowLayer(step * 0.07f, 0f, step * 0.03f, Color.argb(220, 0, 0, 0))
            if (head.isNotEmpty()) {
                paint.color = if (style.paper) Sketch.RED else TalkColors.name(style.name)
                write(c, head, x, y, paint, edged)
            }
            paint.color = if (style.paper) Sketch.BLUE else TalkColors.text(style.text)
            write(c, text.substring(head.length), x + Sketch.measure(paint, head), y, paint, edged, TalkColors.button(style.text, style.paper))
            y += step
        }
        small.color = if (style.paper) Sketch.FAINT else Color.argb(215, 230, 232, 238)
        y += paint.fontMetrics.descent - step - small.fontMetrics.ascent
        for (text in extra) {
            write(c, text, left + (wide - Sketch.measure(small, text)) / 2, y, small, edged)
            y += small.fontSpacing
        }
        return box
    }

    /**
     * With [edged] the letters are first drawn as a thick dark outline, then filled in their own colour; the
     * controller's buttons in [button].
     */
    private fun write(c: Canvas, text: String, x: Float, y: Float, paint: TextPaint, edged: Boolean, button: Int? = null) {
        if (edged) {
            val outline = TextPaint(paint).apply {
                style = Paint.Style.STROKE
                strokeWidth = paint.textSize * 0.14f
                strokeJoin = Paint.Join.ROUND
                color = Color.argb(235, 0, 0, 0)
                clearShadowLayer()
            }
            Sketch.write(c, text, x, y, outline)
        }
        if (button == null) Sketch.write(c, text, x, y, paint) else writeButtons(c, text, x, y, paint, button)
    }

    /** [text] in [paint]'s colour with the controller's buttons in it ("R3", "✕") in [button]. */
    fun writeButtons(c: Canvas, text: String, x: Float, y: Float, paint: TextPaint, button: Int) {
        val own = paint.color
        var at = x
        for (piece in ButtonNames.pieces(text)) {
            paint.color = if (piece.button) button else own
            Sketch.write(c, piece.text, at, y, paint)
            at += Sketch.measure(paint, piece.text)
        }
        paint.color = own
    }
}
