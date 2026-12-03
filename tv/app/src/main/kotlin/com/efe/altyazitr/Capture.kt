package com.efe.altyazitr

import android.graphics.Bitmap
import android.graphics.ImageFormat
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.Image
import android.media.ImageReader
import android.media.MediaCodec
import android.media.MediaCodecInfo
import android.media.MediaFormat
import android.media.projection.MediaProjection
import android.os.Handler
import android.os.HandlerThread
import android.util.Log

/** Gives pictures of the screen. */
interface Eye {
    /** A picture that came after the last call, or null when the screen did not change. */
    fun next(): Bitmap?
    fun close()
}

/** The usual way: the screen is drawn into an ImageReader. */
class PlainEye(projection: MediaProjection, private val width: Int, private val height: Int, dpi: Int) : Eye {
    private val thread = HandlerThread("eye").apply { start() }
    private val reader = ImageReader.newInstance(width, height, PixelFormat.RGBA_8888, 3)
    private val display: VirtualDisplay = projection.createVirtualDisplay(
        "Efelingo", width, height, dpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, reader.surface, null, Handler(thread.looper))!!

    override fun next(): Bitmap? = reader.acquireLatestImage()?.use { image ->
        val plane = image.planes[0]
        val wide = plane.rowStride / plane.pixelStride
        val all = Bitmap.createBitmap(wide, height, Bitmap.Config.ARGB_8888)
        all.copyPixelsFromBuffer(plane.buffer)
        if (wide == width) all else Bitmap.createBitmap(all, 0, 0, width, height).also { all.recycle() }
    }

    override fun close() {
        display.release()
        reader.close()
        thread.quitSafely()
    }
}

/** For televisions that give a black picture: the screen goes through the video encoder and back. */
class CodecEye(projection: MediaProjection, private val width: Int, private val height: Int, dpi: Int) : Eye {
    private val thread = HandlerThread("eye").apply { start() }
    private val handler = Handler(thread.looper)
    private val reader = ImageReader.newInstance(width, height, ImageFormat.YUV_420_888, 3)
    private val encoder = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC)
    private val decoder = MediaCodec.createDecoderByType(MediaFormat.MIMETYPE_VIDEO_AVC)
    private val free = ArrayDeque<Int>()
    private val waiting = ArrayDeque<Triple<ByteArray, Long, Int>>()
    @Volatile private var closed = false
    private val display: VirtualDisplay

    init {
        val format = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, width, height).apply {
            setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface)
            setInteger(MediaFormat.KEY_BIT_RATE, 8_000_000)
            setInteger(MediaFormat.KEY_FRAME_RATE, 10)
            setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1)
            setLong(MediaFormat.KEY_REPEAT_PREVIOUS_FRAME_AFTER, 200_000)
            setFloat("max-fps-to-encoder", 6f)      // the game's sixty pictures would only heat the device
        }
        decoder.setCallback(object : MediaCodec.Callback() {
            override fun onInputBufferAvailable(codec: MediaCodec, index: Int) { free += index; pump() }
            override fun onOutputBufferAvailable(codec: MediaCodec, index: Int, info: MediaCodec.BufferInfo) {
                if (!closed) runCatching { codec.releaseOutputBuffer(index, true) }
            }
            override fun onError(codec: MediaCodec, e: MediaCodec.CodecException) { Log.w(TAG, "decoder", e) }
            override fun onOutputFormatChanged(codec: MediaCodec, format: MediaFormat) = Unit
        }, handler)
        decoder.configure(MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, width, height), reader.surface, null, 0)
        encoder.setCallback(object : MediaCodec.Callback() {
            override fun onInputBufferAvailable(codec: MediaCodec, index: Int) = Unit
            override fun onOutputBufferAvailable(codec: MediaCodec, index: Int, info: MediaCodec.BufferInfo) {
                if (closed) return
                runCatching {
                    val bytes = ByteArray(info.size)
                    codec.getOutputBuffer(index)!!.apply { position(info.offset) }.get(bytes)
                    codec.releaseOutputBuffer(index, false)
                    waiting += Triple(bytes, info.presentationTimeUs, info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG)
                    pump()
                }
            }
            override fun onError(codec: MediaCodec, e: MediaCodec.CodecException) { Log.w(TAG, "encoder", e) }
            override fun onOutputFormatChanged(codec: MediaCodec, format: MediaFormat) = Unit
        }, handler)
        encoder.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE)
        val surface = encoder.createInputSurface()
        decoder.start()
        encoder.start()
        display = projection.createVirtualDisplay("Efelingo", width, height, dpi,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, surface, null, handler)!!
    }

    private fun pump() {
        while (!closed && free.isNotEmpty() && waiting.isNotEmpty()) {
            val (bytes, at, flags) = waiting.removeFirst()
            val index = free.removeFirst()
            runCatching {
                decoder.getInputBuffer(index)!!.apply { clear(); put(bytes) }
                decoder.queueInputBuffer(index, 0, bytes.size, at, flags)
            }
        }
    }

    override fun next(): Bitmap? = reader.acquireLatestImage()?.use { gray(it) }

    /** Only the brightness; that is all reading needs. */
    private fun gray(image: Image): Bitmap {
        val plane = image.planes[0]
        val row = ByteArray(plane.rowStride)
        val pixels = IntArray(width * height)
        for (y in 0 until minOf(height, image.height)) {
            plane.buffer.position(y * plane.rowStride)
            plane.buffer.get(row, 0, minOf(row.size, plane.buffer.remaining()))
            for (x in 0 until width) {
                val v = row[x * plane.pixelStride].toInt() and 255
                pixels[y * width + x] = (255 shl 24) or (v shl 16) or (v shl 8) or v
            }
        }
        return Bitmap.createBitmap(pixels, width, height, Bitmap.Config.ARGB_8888)
    }

    override fun close() {
        closed = true
        display.release()
        runCatching { encoder.stop() }
        runCatching { decoder.stop() }
        encoder.release()
        decoder.release()
        reader.close()
        thread.quitSafely()
    }
}

/** Average brightness of a small copy of the picture part, as 64x16 cells (0..255). */
fun cells(picture: Bitmap, top: Float, bottom: Float, wide: Int = 64, tall: Int = 16): FloatArray {
    val y0 = (top * picture.height).toInt()
    val high = ((bottom - top) * picture.height).toInt().coerceIn(1, picture.height - y0)
    // two steps: a direct shrink would skip most pixels
    val part = Bitmap.createBitmap(picture, 0, y0, picture.width, high)
    val middle = Bitmap.createScaledBitmap(part, wide * 4, tall * 4, true)
    val small = IntArray(wide * 4 * tall * 4)
    middle.getPixels(small, 0, wide * 4, 0, 0, wide * 4, tall * 4)
    val out = FloatArray(wide * tall)
    for (y in 0 until tall * 4) for (x in 0 until wide * 4) {
        val p = small[y * wide * 4 + x]
        out[y / 4 * wide + x / 4] += (0.3f * (p shr 16 and 255) + 0.59f * (p shr 8 and 255) + 0.11f * (p and 255)) / 16f
    }
    if (part !== picture) part.recycle()
    middle.recycle()
    return out
}
