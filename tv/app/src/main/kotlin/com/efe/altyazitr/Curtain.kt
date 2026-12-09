// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-05
package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.SystemClock
import android.text.TextPaint
import android.view.MotionEvent
import android.view.View

/** Black over the whole notebook while the screen is darkened; a touch lights it again. */
@SuppressLint("ViewConstructor")
class Curtain(context: Context, private val spot: Pair<Float, Float>, private val onWake: () -> Unit) : View(context) {
    private val hint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        typeface = Sketch.hand
        color = Color.WHITE
        textAlign = Paint.Align.CENTER
    }
    private var shownAt = 0L

    init {
        setBackgroundColor(Color.BLACK)
        isClickable = true
        isFocusable = true
        isFocusableInTouchMode = true
        contentDescription = TEXT
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        shownAt = SystemClock.uptimeMillis()
    }

    override fun onDraw(c: Canvas) {
        // the faint hint stays a while, then fades away so nothing stands still on the screen
        val gone = SystemClock.uptimeMillis() - shownAt
        val left = ScreenDimmer.HINT_MS + FADE_MS - gone
        if (left <= 0) return
        hint.alpha = (FAINT * (left.toFloat() / FADE_MS).coerceAtMost(1f)).toInt()
        hint.textSize = height * 0.045f
        c.drawText(TEXT, width * spot.first, height * spot.second, hint)
        if (gone < ScreenDimmer.HINT_MS) postInvalidateDelayed(ScreenDimmer.HINT_MS - gone) else postInvalidateOnAnimation()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        onWake()
        return true
    }

    companion object {
        const val TEXT = "Dokununca açılır"
        private const val FAINT = 56
        private const val FADE_MS = 800L
    }
}
