package com.efe.altyazitr

import android.os.Handler
import android.os.Looper
import android.util.Log
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * Turkish meanings of the game's words for the lesson book. With the English teacher chosen ([GeminiTeacher], the
 * player's own key), whole lines go to it a few at a time, and it gives each word's meaning in its line; otherwise, or
 * while it cannot be reached, the translator on the phone (ML Kit) looks words up one by one and nothing leaves the
 * phone. The work is done on threads of their own; [changed] is told on the main thread.
 */
class Dictionary(
    private val book: LessonBook,
    /** The teacher when it is chosen and a key is there; asked again before each question. */
    private val teacher: () -> GeminiTeacher? = { null },
    /** True while the game's subtitles are being read: the teacher waits longer between questions then. */
    private val busy: () -> Boolean = { false },
    private val changed: () -> Unit,
) {
    enum class State { WAITING, PREPARING, READY, FAILED }
    /** Where the meanings come from now. */
    enum class Source { PHONE, TEACHER, TEACHER_AWAY }

    /** The phone's dictionary. */
    @Volatile var state = State.WAITING
        private set
    /** True while the teacher has lines to read. */
    @Volatile var teaching = false
        private set
    val source: Source get() = when {
        teacher() == null -> Source.PHONE
        queue.paused() -> Source.TEACHER_AWAY
        else -> Source.TEACHER
    }

    private val engine = DeviceEngine()
    private val worker = Executors.newSingleThreadExecutor()
    private val teacherThread = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private val asked = HashSet<String>()
    private val queue = TeachQueue()

    /** Meanings for these words, when the book has no sure one for them yet. */
    fun want(keys: List<String>) {
        if (source != Source.TEACHER) { lookUp(keys); return }
        val lines = book.linesOf(book.unsure(keys))
        teach(lines)
        // a word whose every line was read already, or dropped, has only the phone left
        val covered = lines.flatMap { LessonBook.keys(it.english) }.toSet()
        lookUp(keys.filter { it !in covered })
    }

    /** These lines for the teacher, the first one first; their words from the phone when there is no teacher. */
    fun study(lines: List<LessonBook.Line>) {
        val open = lines.filter { !it.checked }
        if (open.isEmpty()) return
        if (source != Source.TEACHER) { lookUp(open.flatMap { LessonBook.keys(it.english) }.distinct()); return }
        teach(open)
    }

    private fun teach(lines: List<LessonBook.Line>) {
        if (lines.isEmpty()) return
        queue.want(lines.map { it.english })
        synchronized(queue) {
            if (teaching || !queue.waiting()) return
            teaching = true
        }
        main.post(changed)
        runCatching { teacherThread.execute(::teachAll) }.onFailure { teaching = false }
    }

    private fun teachAll() {
        while (true) {
            val wait = queue.waitBefore(busy())
            if (wait > 0) runCatching { Thread.sleep(wait) }.onFailure { teaching = false; return }
            val batch = synchronized(queue) {
                queue.next(TeachQueue.BATCH).also { if (it.isEmpty()) teaching = false }
            }
            if (batch.isEmpty()) break
            val who = teacher()
            if (who == null) { lookUp(batch.flatMap { LessonBook.keys(it) }.distinct()); continue }
            val lessons = batch.map { Teacher.Lesson(it, LessonBook.keys(it)) }
            queue.asked()
            try {
                who.teach(lessons).forEachIndexed { i, study ->
                    if (study != null) book.teach(lessons[i].english, study.turkish, study.senses)
                }
            } catch (problem: Exception) {
                Log.w(TAG, "öğretmen cevap vermedi: ${problem.message}")
                synchronized(queue) {
                    queue.failed(batch, limit = problem is GeminiRefused && problem.code == 429)
                    teaching = false
                }
                // meanwhile the phone gives the words of these lines
                lookUp(lessons.flatMap { it.keys }.distinct())
                main.post(changed)
                return
            }
            main.post(changed)
        }
        main.post(changed)
    }

    /** The phone's translator for the words without any meaning yet. */
    private fun lookUp(keys: List<String>) {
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
        teacherThread.shutdownNow()
        runCatching { engine.close() }
    }
}
