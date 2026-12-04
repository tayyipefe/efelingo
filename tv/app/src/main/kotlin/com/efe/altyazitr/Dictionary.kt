package com.efe.altyazitr

import android.os.Handler
import android.os.Looper
import android.util.Log
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * Turkish meanings of single words for the lesson book, from the translator on the phone (ML Kit): no word leaves
 * the phone. Words are looked up one by one on a thread of their own; [changed] is told on the main thread.
 */
class Dictionary(private val book: LessonBook, private val changed: () -> Unit) {
    enum class State { WAITING, PREPARING, READY, FAILED }

    @Volatile var state = State.WAITING
        private set
    private val engine = DeviceEngine()
    private val worker = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private val asked = HashSet<String>()

    /** Looks these words up, when the book has no meaning for them yet. */
    fun want(keys: List<String>) {
        val needed = synchronized(asked) { book.missing(keys).filter { asked.add(it) } }
        if (needed.isEmpty()) return
        runCatching {
            worker.execute {
                if (!ready()) { synchronized(asked) { asked.removeAll(needed.toSet()) }; return@execute }
                for (key in needed) {
                    runCatching { book.define(key, engine.machine(key)) }
                        .onFailure { Log.w(TAG, "kelime çevrilemedi: ${it.message}") }
                    synchronized(asked) { asked.remove(key) }
                }
                main.post(changed)
            }
        }
    }

    /** The first time, the language model is fetched or opened; this waits for it. */
    private fun ready(): Boolean {
        if (state == State.READY) return true
        state = State.PREPARING
        main.post(changed)
        val done = CountDownLatch(1)
        var failure: Exception? = null
        main.post { engine.prepare { failure = it; done.countDown() } }
        val came = done.await(3, TimeUnit.MINUTES)
        state = if (came && failure == null && engine.ready) State.READY else State.FAILED
        if (state == State.FAILED) Log.w(TAG, "sözlük açılamadı: ${failure?.message ?: "süre doldu"}")
        main.post(changed)
        return state == State.READY
    }

    fun close() {
        worker.shutdownNow()
        runCatching { engine.close() }
    }
}
