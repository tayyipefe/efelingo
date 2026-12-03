package com.efe.altyazitr

import android.graphics.Bitmap
import android.graphics.Matrix
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import java.util.concurrent.TimeUnit

/** Reads the English on a picture, inside the device. */
class Reader {
    private val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
    @Volatile var lastMs = 0L
        private set
    private var usual = 0.0          // milliseconds of one reading, smoothed
    private var readings = 0
    private var shrink = 1f
    /** One look takes so long that waiting for a second one would be felt. */
    val slow get() = usual > SLOW_MS

    /** Lines between `top` and `bottom` (shares of the picture), as shares of the whole picture. */
    fun read(picture: Bitmap, top: Float, bottom: Float): List<Line> {
        val started = System.nanoTime()
        val y0 = (top * picture.height).toInt()
        val high = ((bottom - top) * picture.height).toInt().coerceIn(1, picture.height - y0)
        val part = Bitmap.createBitmap(picture, 0, y0, picture.width, high,
            if (shrink < 1f) Matrix().apply { setScale(shrink, shrink) } else null, true)
        val small = part.width / picture.width.toFloat()
        val found = Tasks.await(recognizer.process(InputImage.fromBitmap(part, 0)), 8, TimeUnit.SECONDS)
        val out = found.textBlocks.flatMap { it.lines }.mapNotNull { line ->
            line.boundingBox?.let { b ->
                Line(line.text, Box(b.left / small / picture.width, (y0 + b.top / small) / picture.height,
                    b.width() / small / picture.width, b.height() / small / picture.height))
            }
        }
        if (part !== picture) part.recycle()
        lastMs = (System.nanoTime() - started) / 1_000_000
        // the first reading also loads the model
        if (readings++ > 0) usual = if (readings == 2) lastMs.toDouble() else usual * 0.8 + lastMs * 0.2
        if (readings >= 4 && slow && picture.width * SMALLER >= SMALLEST) shrink = SMALLER
        return out
    }

    fun close() = recognizer.close()

    companion object {
        private const val SLOW_MS = 350.0
        private const val SMALLER = 0.667f     // the letters stay large enough to be read
        private const val SMALLEST = 1200f
    }
}
