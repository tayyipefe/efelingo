package com.efe.altyazitr

import android.app.Activity
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.graphics.Typeface
import android.os.Bundle
import android.view.View
import android.view.WindowManager

/** A made-up game scene with English subtitles, to try the reading without a game. */
class DemoActivity : Activity() {
    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON or WindowManager.LayoutParams.FLAG_FULLSCREEN)
        setContentView(Scene(this))
    }

    private class Scene(context: Context) : View(context) {
        private val talks = listOf(
            "CAL - I have a bad feeling about this.\nStay close to me." to 4.0,
            "BODE - They are right behind us. We need to move!" to 3.2,
            "" to 1.2,
            "GREEZ - You know what they say: you can never\nhave too many plants." to 4.5,
            "Nice try." to 1.4,
            "MERRIN - Open the door before the guards come back." to 3.6,
            "" to 1.5)
        private val begun = System.nanoTime()

        override fun onDraw(c: Canvas) {
            val t = (System.nanoTime() - begun) / 1e9
            val w = width.toFloat()
            val h = height.toFloat()
            val p = Paint(Paint.ANTI_ALIAS_FLAG)
            p.shader = LinearGradient(0f, 0f, 0f, h, Color.parseColor("#22345c"), Color.parseColor("#c98a5a"), Shader.TileMode.CLAMP)
            c.drawRect(0f, 0f, w, h, p)
            p.shader = null
            p.color = Color.parseColor("#f6d27a")
            c.drawCircle(w * 0.72f, h * 0.38f, h * 0.09f, p)
            for ((n, color) in listOf("#3f4a63", "#33404f", "#1f2a33").withIndex()) {
                p.color = Color.parseColor(color)
                val move = (t * (6 + 10 * n)).toFloat()
                c.drawPath(Path().apply {
                    moveTo(0f, h)
                    var x = 0f
                    while (x <= w) {
                        lineTo(x, h * (0.55f + 0.12f * n) + h * 0.05f * Math.sin((x + move) / (w * 0.07) * (1 + 0.4 * n) + n).toFloat())
                        x += w / 80
                    }
                    lineTo(w, h)
                    close()
                }, p)
            }
            var left = t % talks.sumOf { it.second }
            val text = talks.first { left -= it.second; left < 0 }.first
            p.typeface = Typeface.create("sans-serif", Typeface.NORMAL)
            p.textSize = h * 0.036f
            p.color = Color.WHITE
            p.setShadowLayer(5f, 1f, 2f, Color.BLACK)
            val lines = text.split('\n')
            lines.forEachIndexed { n, line ->
                c.drawText(line, (w - p.measureText(line)) / 2, h * (0.90f - (lines.size - 1 - n) * 0.05f), p)
            }
            p.textSize = h * 0.024f
            c.drawText("Map", w * 0.04f, h * 0.95f, p)
            c.drawText("HEALTH 80", w * 0.04f, h * 0.07f, p)
            postInvalidateOnAnimation()
        }
    }
}
