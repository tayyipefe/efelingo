package com.efe.altyazitr

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin
import kotlin.random.Random

/** The notebook's colours and lines that look drawn by hand. */
object Sketch {
    val PAPER = Color.parseColor("#fbfcf8")
    val GRID = Color.parseColor("#dbe6f2")
    val BLUE = Color.parseColor("#1c3c9e")
    val PENCIL = Color.parseColor("#3d4450")
    val FAINT = Color.parseColor("#7b8493")
    val RED = Color.parseColor("#d7342b")
    val MARKER = Color.parseColor("#ffe45c")
    val COVER = Color.parseColor("#202c5c")
    val GOLD = Color.parseColor("#e8bf5a")
    val GREEN = Color.parseColor("#2f9e44")
    val TABS = listOf("#f2cf63", "#ff9db0", "#94d39a", "#c9b3f0", "#8fc3ee", "#f3b27a", "#c5e384").map(Color::parseColor)

    /** Handwriting, when the device has one that knows the Turkish letters. */
    val hand: Typeface by lazy {
        val paint = Paint()
        listOf("casual", "cursive").map { Typeface.create(it, Typeface.NORMAL) }.firstOrNull { face ->
            paint.typeface = face
            face != Typeface.DEFAULT && "ğşıİçöü".all { paint.hasGlyph(it.toString()) }
        } ?: Typeface.create("sans-serif-medium", Typeface.NORMAL)
    }
    val title: Typeface by lazy { Typeface.create("cursive", Typeface.BOLD) }

    /** Both handwritings may lack some Turkish letters, so their marks are drawn on the plain ones. */
    private val marked: Set<Typeface> by lazy {
        setOf("casual" to Typeface.NORMAL, "cursive" to Typeface.BOLD).map { (name, style) -> Typeface.create(name, style) }
            .filter { it == hand || it == title }.toSet()
    }

    private fun plain(text: String) = buildString {
        for (ch in text) append(when (ch) { 'ş' -> 's'; 'Ş' -> 'S'; 'ğ' -> 'g'; 'Ğ' -> 'G'; 'İ' -> 'I'; else -> ch })
    }

    fun measure(p: Paint, text: String) = p.measureText(if (p.typeface in marked) plain(text) else text)

    fun write(c: Canvas, text: String, x: Float, y: Float, p: Paint) {
        if (p.typeface !in marked) { c.drawText(text, x, y, p); return }
        val line = plain(text)
        c.drawText(line, x, y, p)
        val size = p.textSize
        val mark = pen(p.color, size * (if (p.isFakeBoldText) 0.085f else 0.06f))
        text.forEachIndexed { n, ch ->
            if (ch !in "şŞğĞİ") return@forEachIndexed
            val left = x + p.measureText(line, 0, n)
            val mid = left + p.measureText(line, n, n + 1) / 2
            c.drawPath(Path().apply {
                when (ch) {
                    'ş', 'Ş' -> {
                        moveTo(mid, y + size * 0.03f); lineTo(mid + size * 0.02f, y + size * 0.09f)
                        quadTo(mid + size * 0.12f, y + size * 0.15f, mid - size * 0.07f, y + size * 0.21f)
                    }
                    'İ' -> { moveTo(mid, y - size * 0.92f); lineTo(mid + 0.5f, y - size * 0.90f) }
                    else -> {
                        val top = y - size * (if (ch == 'ğ') 0.68f else 0.92f)
                        moveTo(mid - size * 0.12f, top); quadTo(mid, top + size * 0.15f, mid + size * 0.12f, top)
                    }
                }
            }, mark)
        }
    }

    fun line(x0: Float, y0: Float, x1: Float, y1: Float, seed: Int = 1, wobble: Float = 1.5f): Path {
        val random = Random(seed)
        val steps = maxOf(2, (hypot(x1 - x0, y1 - y0) / 40).toInt())
        return Path().apply {
            moveTo(x0, y0)
            for (n in 1..steps) {
                val t = n / steps.toFloat()
                val m = (n - 0.5f) / steps
                fun off() = (random.nextFloat() - 0.5f) * 2 * wobble
                quadTo(x0 + (x1 - x0) * m + off(), y0 + (y1 - y0) * m + off(), x0 + (x1 - x0) * t + off() / 2, y0 + (y1 - y0) * t + off() / 2)
            }
        }
    }

    fun box(r: RectF, seed: Int = 1, wobble: Float = 1.5f) = Path().apply {
        addPath(line(r.left, r.top, r.right, r.top, seed, wobble))
        addPath(line(r.right, r.top, r.right, r.bottom, seed + 1, wobble))
        addPath(line(r.right, r.bottom, r.left, r.bottom, seed + 2, wobble))
        addPath(line(r.left, r.bottom, r.left, r.top, seed + 3, wobble))
    }

    /** A circle drawn with one quick stroke around something. */
    fun ring(r: RectF, seed: Int = 1): Path {
        val random = Random(seed)
        val start = -2.2f + random.nextFloat() * 0.4f
        return Path().apply {
            for (n in 0..48) {
                val t = n / 48f
                val a = start + t * (2 * PI.toFloat() + 0.5f)
                val grow = 0.96f + 0.07f * t + 0.01f * sin(a * 3 + seed)
                val x = r.centerX() + cos(a) * r.width() / 2 * grow
                val y = r.centerY() + sin(a) * r.height() / 2 * grow
                if (n == 0) moveTo(x, y) else lineTo(x, y)
            }
        }
    }

    fun torn(r: RectF, seed: Int = 1, deep: Float = 3f): Path {
        val random = Random(seed)
        return Path().apply {
            moveTo(r.left, r.top)
            lineTo(r.right, r.top)
            var y = r.top
            while (y < r.bottom) {
                y += 5 + random.nextFloat() * 6
                lineTo(r.right + (random.nextFloat() - 0.5f) * 2 * deep, minOf(y, r.bottom))
            }
            lineTo(r.left, r.bottom)
            y = r.bottom
            while (y > r.top) {
                y -= 5 + random.nextFloat() * 6
                lineTo(r.left + (random.nextFloat() - 0.5f) * 2 * deep, maxOf(y, r.top))
            }
            close()
        }
    }

    fun pen(color: Int, width: Float) = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        this.color = color
        style = Paint.Style.STROKE
        strokeWidth = width
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }

    fun fill(color: Int) = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }

    fun mark(c: Canvas, r: RectF, seed: Int = 1) {
        val random = Random(seed)
        c.drawPath(Path().apply {
            moveTo(r.left - 4, r.top + random.nextFloat() * 4)
            lineTo(r.right + 5, r.top - random.nextFloat() * 4)
            lineTo(r.right + 1, r.bottom + random.nextFloat() * 4)
            lineTo(r.left - 6, r.bottom - random.nextFloat() * 4)
            close()
        }, fill(MARKER))
    }

    fun squares(c: Canvas, r: RectF, step: Float) {
        val pen = pen(GRID, 1.2f)
        var x = r.left + step
        while (x < r.right) { c.drawLine(x, r.top, x, r.bottom, pen); x += step }
        var y = r.top + step
        while (y < r.bottom) { c.drawLine(r.left, y, r.right, y, pen); y += step }
    }
}
