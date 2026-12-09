// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-05
package com.efe.altyazitr.play

import android.os.SystemClock
import android.util.Log
import com.efe.altyazitr.Blur
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.ScheduledThreadPoolExecutor
import java.util.concurrent.TimeUnit

/** Where the PS5 link stands. */
sealed interface SessionState {
    data object Connecting : SessionState
    data class Streaming(val width: Int, val height: Int) : SessionState
    data class Waiting(val kind: DisconnectKind, val retryInMs: Long) : SessionState
    data class Stopped(val kind: DisconnectKind) : SessionState
}

/**
 * The picture of the game straight from the PS5 over Remote Play (libchiaki): H.264, 30 frames a second, 1080p or 720p
 * after frequent drops ([QualityFallback]). It wakes a resting PS5 before the first connection, follows a PS5 that moved
 * to another address ([onMoved]), and connects again after a drop ([ReconnectPolicy]). It never sends any input: the
 * player's controller stays the only one.
 *
 * Everything that touches the native session runs on one queue thread; native events are carried there, never handled
 * on libchiaki's thread (sessionStop must not be called from its own callback). A generation number makes events of an
 * old session harmless.
 */
class StreamSession(
    console: RegisteredConsole,
    private val accountId: ByteArray,
    private val onState: (SessionState) -> Unit,
    private val onMoved: (RegisteredConsole) -> Unit = {},
) {
    @Volatile private var console = console
    private val queue = ScheduledThreadPoolExecutor(1) { Thread(it, "ps5-session").apply { isDaemon = true } }.apply {
        executeExistingDelayedTasksAfterShutdownPolicy = false
    }
    private val policy = ReconnectPolicy()
    private val wakePolicy = WakePolicy()
    private val quality = QualityFallback()
    private val watchdog = PictureWatchdog()

    private val lock = Any()
    private var running = false
    private var generation = 0

    // on the queue thread only
    private var native = 0L
    private var nativeGeneration = 0
    /** When the open session connected (elapsed clock), 0 while it is not connected. */
    private var connectedAt = 0L
    /** Sessions in a row that connected but never gave a picture: every other one tries the other decoder kind. */
    private var noPictureSessions = 0
    private var size = 1920 to 1080

    // the newest frame: written by the decoder's thread, taken by the reader
    private val frames = Any()
    private var published: LumaFrame? = null
    private var held: LumaFrame? = null
    private var spare: ByteArray? = null
    // the decoder's thread only, but for the two read by [framesPerSecond]
    private var countFrom = 0L
    private var counted = 0
    @Volatile private var fps = 0f
    @Volatile private var lastFrameAt = 0L

    /** Frames a second over the last second; 0 when none came for two seconds. */
    val framesPerSecond: Float get() = if (SystemClock.elapsedRealtime() - lastFrameAt > 2_000) 0f else fps

    fun start() {
        val current = bump(true)
        execute {
            policy.reset()
            wakePolicy.reset()
            noPictureSessions = 0
            connect(current)
        }
    }

    /** Closes the link for good and waits a moment for the native session to end. */
    fun stop() {
        bump(false)
        execute { closeNative() }
        queue.shutdown()
        if (Thread.currentThread().name != THREAD) {
            try {
                queue.awaitTermination(3, TimeUnit.SECONDS)
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
            }
        }
    }

    /**
     * The newest frame, or null before the first. Only one reader: asking again frees the frame given before, so its
     * array may be written over by a later frame.
     */
    fun latest(): LumaFrame? = synchronized(frames) {
        val now = published
        val before = held
        if (before != null && before !== now && spare == null) spare = before.pixels
        held = now
        now
    }

    private fun bump(value: Boolean) = synchronized(lock) {
        running = value
        ++generation
    }

    private fun isCurrent(value: Int) = synchronized(lock) { running && generation == value }

    private fun execute(task: () -> Unit) {
        try {
            queue.execute(task)
        } catch (_: RejectedExecutionException) {
            // stopped meanwhile
        }
    }

    private fun connect(current: Int) {
        if (!isCurrent(current) || native != 0L) return
        if (!NativeBridge.available) {
            emit(SessionState.Stopped(DisconnectKind.OTHER))
            return
        }
        emit(SessionState.Connecting)
        val info = locate()
        when (wakePolicy.action(info?.awake)) {
            WakePolicy.Action.CONNECT -> openSession(current)
            WakePolicy.Action.WAKE -> {
                Log.i(TAG, "PS5 dinlenmede, uyandırılıyor")
                if (!Consoles.wake(console)) Log.w(TAG, "PS5 uyandırma paketi gönderilemedi")
                waitForWake(current, SystemClock.elapsedRealtime() + WAKE_MS)
            }
            // the player turned the PS5 off after playing: it is not turned on again
            WakePolicy.Action.WAIT_UNTIL_ON -> retry(current, DisconnectKind.CONSOLE_CLOSED, 0)
        }
    }

    /** Our PS5 among the answers of the home network; a PS5 at a new address is followed there. */
    private fun locate(): ConsoleInfo? {
        val saved = console
        val info = Consoles.find(saved, Consoles.discover(also = saved.host))
        if (info != null && info.host != saved.host) {
            Log.i(TAG, "PS5 yeni adreste: ${info.host}")
            console = saved.at(info.host).also(onMoved)
        }
        if (info == null) Log.i(TAG, "PS5 aramaya cevap vermedi, yine de bağlanılıyor")
        return info
    }

    private fun waitForWake(current: Int, deadline: Long) {
        schedule(WAKE_POLL_MS) {
            if (!isCurrent(current)) return@schedule
            val info = locate()
            when {
                info?.awake == true -> openSession(current)
                SystemClock.elapsedRealtime() < deadline -> waitForWake(current, deadline)
                else -> retry(current, DisconnectKind.NOT_WOKEN, 0)
            }
        }
    }

    private fun openSession(current: Int) {
        if (!isCurrent(current) || native != 0L) return
        val c = console
        val height = quality.height
        size = (if (height >= 1080) 1920 else 1280) to height
        val swapDecoder = noPictureSessions % 2 == 1
        if (swapDecoder) Log.i(TAG, "Önceki oturumda görüntü gelmedi; öbür çözücüyle deneniyor")
        val outcome = NativeOutcome()
        val ptr = NativeBridge.sessionStart(c.host, c.registKey, c.morning, accountId, size.first, size.second, c.ps5,
            frameListener, swapDecoder, events(current), outcome)
        if (ptr == 0L) {
            Log.w(TAG, "PS5 oturumu açılamadı: ${outcome.errorLines.lastOrNull() ?: "bilinmiyor"}")
            retry(current, DisconnectKind.OTHER, 0)
            return
        }
        native = ptr
        nativeGeneration = current
        Log.i(TAG, "PS5 oturumu açılıyor: ${size.first}x${size.second}, 30 kare/sn")
    }

    private fun events(current: Int) = NativeSessionListener { type, reason, text ->
        when (type) {
            NativeBridge.EVENT_CONNECTED -> execute { connected(current) }
            NativeBridge.EVENT_LOGIN_PIN -> execute {
                if (nativeGeneration != current || native == 0L) return@execute
                // a PS5 account with a sign-in passcode; Efelingo has no place for it
                Log.w(TAG, "PS5 giriş şifresi istedi; Efelingo şifre göndermez")
                bump(false)
                closeNative()
                emit(SessionState.Stopped(DisconnectKind.OTHER))
            }
            NativeBridge.EVENT_QUIT -> execute { quit(current, reason, text) }
        }
    }

    private fun connected(current: Int) {
        if (nativeGeneration != current || native == 0L) return
        connectedAt = SystemClock.elapsedRealtime()
        wakePolicy.streamed()
        watchdog.started(connectedAt)
        Log.i(TAG, "PS5'e bağlandı")
        emit(SessionState.Streaming(size.first, size.second))
        watch(current)
    }

    private fun quit(current: Int, reason: Int, text: String?) {
        if (nativeGeneration != current || native == 0L) return
        val errors = if (reason == NativeBridge.QUIT_OTHER) NativeBridge.sessionErrors(native) else null
        val kind = DisconnectKind.of(reason, listOfNotNull(text, errors).joinToString("\n"))
        val sessionMs = streamedMs()
        Log.i(TAG, "PS5 oturumu kapandı: $kind (${text.orEmpty()}), ${sessionMs / 1000} sn sürdü")
        closeNative()
        if (sessionMs > 0) quality.dropped(kind, SystemClock.elapsedRealtime())
        retry(current, kind, sessionMs)
    }

    /** Every second: a connected session that gives no picture is opened again (it counts as a network drop). */
    private fun watch(current: Int) {
        schedule(1_000) {
            if (nativeGeneration != current || native == 0L || !isCurrent(current)) return@schedule
            val now = SystemClock.elapsedRealtime()
            if (!watchdog.stalled(now)) {
                watch(current)
                return@schedule
            }
            if (!watchdog.hadPicture) noPictureSessions++
            val sessionMs = streamedMs()
            Log.w(TAG, "PS5'ten görüntü gelmiyor (art arda görüntüsüz oturum $noPictureSessions); oturum yeniden kuruluyor")
            closeNative()
            quality.dropped(DisconnectKind.NO_PICTURE, now)
            if (noPictureSessions >= MAX_NO_PICTURE_SESSIONS) {
                bump(false)
                emit(SessionState.Stopped(DisconnectKind.NO_PICTURE))
                return@schedule
            }
            retry(current, DisconnectKind.NO_PICTURE, sessionMs)
        }
    }

    private fun retry(current: Int, kind: DisconnectKind, sessionMs: Long) {
        if (!isCurrent(current)) return
        val wait = policy.next(kind, sessionMs, SystemClock.elapsedRealtime())
        if (wait == null) {
            Log.w(TAG, "PS5'e yeniden bağlanma bırakıldı: $kind")
            bump(false)
            emit(SessionState.Stopped(kind))
            return
        }
        Log.i(TAG, "PS5 bağlantısı: $kind, ${wait / 1000} sn sonra yeniden denenecek")
        emit(SessionState.Waiting(kind, wait))
        schedule(wait) { connect(current) }
    }

    private fun streamedMs() = if (connectedAt == 0L) 0L else maxOf(1L, SystemClock.elapsedRealtime() - connectedAt)

    private fun closeNative() {
        connectedAt = 0L
        if (watchdog.hadPicture) noPictureSessions = 0
        watchdog.ended()
        val ptr = native
        if (ptr != 0L) {
            native = 0L
            NativeBridge.sessionStop(ptr)
        }
    }

    private fun schedule(delayMs: Long, task: () -> Unit) {
        try {
            queue.schedule(task, delayMs, TimeUnit.MILLISECONDS)
        } catch (_: RejectedExecutionException) {
            // stopped meanwhile
        }
    }

    private fun emit(state: SessionState) {
        try {
            onState(state)
        } catch (error: RuntimeException) {
            Log.e(TAG, "PS5 state", error)
        }
    }

    /** Ekranı çevir: the next frame also brings its colour (once; the reading needs only the brightness). */
    @Volatile var colourWanted = false

    /** Bulanık: the next frame is also made into a small blurred picture of itself, for behind the subtitle. */
    @Volatile var sheetWanted = false
    @Volatile var sheet: Blur? = null
        private set

    /** On the decoder's thread: the brightness is copied into a free array, then it becomes the newest frame. */
    private val frameListener = NativeFrameListener { buffer, width, height, rowStride, _, chroma ->
        val now = SystemClock.elapsedRealtime()
        watchdog.frame(now)
        count(now)
        val target = synchronized(frames) { spare.also { spare = null } }
        val pixels = Luma.copy(buffer, width, height, rowStride, target)
        if (pixels == null) {
            synchronized(frames) { if (spare == null) spare = target }
            return@NativeFrameListener
        }
        val wantColour = colourWanted
        val wantSheet = sheetWanted
        val colour = if (chroma && (wantColour || wantSheet) && rowStride == width) Luma.copyChroma(buffer, width, height) else null
        if (colour != null && wantSheet) {
            sheet = Luma.sheet(pixels, colour, width, height, Blur.SHEET_WIDE, Blur.SHEET_TALL)
            sheetWanted = false
        }
        // only a colour picture that was asked for gets the colour: the reading compares gray with gray
        val shown = colour?.takeIf { wantColour }
        if (shown != null) colourWanted = false
        val frame = LumaFrame(pixels, width, height, now, shown)
        synchronized(frames) {
            val old = published
            published = frame
            if (old != null && old !== held && spare == null) spare = old.pixels
        }
    }

    private fun count(now: Long) {
        if (now - countFrom > 3_000) {
            countFrom = now
            counted = 0
        }
        counted++
        if (now - countFrom >= 1_000) {
            fps = counted * 1000f / (now - countFrom)
            countFrom = now
            counted = 0
        }
        lastFrameAt = now
    }

    private companion object {
        const val TAG = "AltyaziTR"
        const val THREAD = "ps5-session"
        const val WAKE_MS = 30_000L
        const val WAKE_POLL_MS = 2_000L
        const val MAX_NO_PICTURE_SESSIONS = 3
    }
}
