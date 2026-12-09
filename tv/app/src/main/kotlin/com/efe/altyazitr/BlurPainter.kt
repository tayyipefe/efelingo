package com.efe.altyazitr

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import kotlin.math.roundToInt

/** A blur and where it stands on the screen it is drawn on: [place] is the part of the game it was taken from. */
class Behind(val blur: Blur, val place: RectF)

/** Draws the blurred game into a box, soft and with round corners: the Turkish is written on it. */
object BlurPainter {
    private const val SCALE = 4
    private const val RADIUS = 3
    private val smooth = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)

    fun draw(c: Canvas, behind: Behind, box: RectF, corner: Float) {
        val picture = picture(behind.blur)
        val place = behind.place
        if (place.width() <= 0f || place.height() <= 0f) return
        val sx = picture.width / place.width()
        val sy = picture.height / place.height()
        val left = ((box.left - place.left) * sx).roundToInt().coerceIn(0, picture.width - 1)
        val top = ((box.top - place.top) * sy).roundToInt().coerceIn(0, picture.height - 1)
        val right = ((box.right - place.left) * sx).roundToInt().coerceIn(left + 1, picture.width)
        val bottom = ((box.bottom - place.top) * sy).roundToInt().coerceIn(top + 1, picture.height)
        c.save()
        c.clipPath(Path().apply { addRoundRect(box, corner, corner, Path.Direction.CW) })
        c.drawBitmap(picture, Rect(left, top, right, bottom), box, smooth)
        c.restore()
    }

    private fun picture(blur: Blur): Bitmap = (blur.drawn as? Bitmap) ?: run {
        val (width, pixels) = blur.soft(SCALE, RADIUS)
        Bitmap.createBitmap(pixels, width, pixels.size / width, Bitmap.Config.ARGB_8888).also { blur.drawn = it }
    }
}
