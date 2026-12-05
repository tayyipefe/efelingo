package com.efe.altyazitr.play

import android.graphics.Bitmap
import android.os.SystemClock
import com.efe.altyazitr.Blur
import com.efe.altyazitr.Eye

/**
 * The game's picture from the PS5 for the reading loop, instead of a recording of the phone's screen. Gray is enough
 * for reading. The same Bitmap is drawn over each time (no 8 MB picture per reading): whoever keeps a picture makes its
 * own copy.
 */
class PlayEye(private val session: StreamSession, private val everyMs: Long = 100) : Eye {
    private var picture: Bitmap? = null
    private var argb: IntArray? = null

    /** When the frame given last was taken (elapsed clock), 0 before the first. */
    @Volatile var lastFrameAtMs = 0L
        private set

    /** Waits up to [everyMs] for a frame newer than the last one given; null when none came. */
    override fun next(): Bitmap? {
        val deadline = SystemClock.elapsedRealtime() + everyMs
        while (true) {
            val frame = session.latest()
            if (frame != null && frame.takenAtMs > lastFrameAtMs) return draw(frame)
            if (SystemClock.elapsedRealtime() >= deadline) return null
            try {
                Thread.sleep(POLL_MS)
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
                return null
            }
        }
    }

    /**
     * Ekranı çevir: a frame of the PS5 in colour, waited for up to [waitMs]; null when the decoder gives no colour, and
     * the gray picture is used as before.
     */
    /** Bulanık: the blurred picture of a frame is made soon after this; [sheet] is the newest one made. */
    fun wantSheet() { session.sheetWanted = true }
    val sheet: Blur? get() = session.sheet

    fun colourPicture(waitMs: Long = 700): Bitmap? {
        session.colourWanted = true
        val deadline = SystemClock.elapsedRealtime() + waitMs
        while (SystemClock.elapsedRealtime() < deadline) {
            val frame = session.latest()
            if (frame?.chroma != null) return draw(frame)
            try {
                Thread.sleep(POLL_MS)
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
                break
            }
        }
        session.colourWanted = false
        return null
    }

    private fun draw(frame: LumaFrame): Bitmap {
        val size = frame.width * frame.height
        val pixels = argb?.takeIf { it.size == size } ?: IntArray(size).also { argb = it }
        val chroma = frame.chroma
        if (chroma != null) Luma.toArgb(frame.pixels, chroma, frame.width, frame.height, pixels) else Luma.toArgb(frame.pixels, pixels)
        // a picture of another size is left to the collector: the loop may still hold the old one
        val bitmap = picture?.takeIf { it.width == frame.width && it.height == frame.height }
            ?: Bitmap.createBitmap(frame.width, frame.height, Bitmap.Config.ARGB_8888).also { picture = it }
        bitmap.setPixels(pixels, 0, frame.width, 0, 0, frame.width, frame.height)
        lastFrameAtMs = frame.takenAtMs
        return bitmap
    }

    override fun close() = session.stop()

    private companion object {
        const val POLL_MS = 10L
    }
}
