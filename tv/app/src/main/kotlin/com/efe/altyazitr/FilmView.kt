package com.efe.altyazitr

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.media.MediaPlayer
import android.net.Uri
import android.view.Gravity
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.VideoView

/** The opening film; any key or a touch goes on. */
@SuppressLint("ViewConstructor", "DiscouragedApi")
class FilmView private constructor(context: Context, film: Int, private val done: () -> Unit) : FrameLayout(context) {
    private val video = VideoView(context)
    private var over = false

    init {
        setBackgroundColor(Color.parseColor("#fbfcf8"))
        addView(video, LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.CENTER))
        video.setVideoURI(Uri.parse("android.resource://${context.packageName}/$film"))
        video.setOnCompletionListener { skip() }
        video.setOnErrorListener { _: MediaPlayer, _, _ -> skip(); true }
        video.start()
        setOnClickListener { skip() }
    }

    fun skip() {
        if (over) return
        over = true
        video.stopPlayback()
        post { done() }
    }

    companion object {
        fun make(context: Context, done: () -> Unit): FilmView? {
            val film = context.resources.getIdentifier("acilis", "raw", context.packageName)
            return if (film == 0) null else FilmView(context, film, done)
        }
    }
}
