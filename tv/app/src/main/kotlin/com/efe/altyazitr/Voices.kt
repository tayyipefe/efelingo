// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.media.PlaybackParams
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.speech.tts.Voice
import android.util.Log
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import java.util.concurrent.Callable
import java.util.concurrent.ExecutionException
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException
import java.util.concurrent.atomic.AtomicInteger
import kotlin.math.max
import kotlin.math.min

private val SPEECH = AudioAttributes.Builder()
    .setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()

/** The device's own Turkish voice: free and without internet, a little robotic. */
class DeviceVoice(context: Context) {
    /** starting | ready | missing (the device has no Turkish voice) | broken */
    @Volatile var state = "starting"
        private set
    @Volatile private var voices: List<Voice> = emptyList()
    /** A line asked for before the engine was ready is said when it is. */
    @Volatile private var waiting: (() -> Unit)? = null
    /** The line said last and what to do when it ends; stop() and a newer line forget it. */
    @Volatile private var ended: Pair<String, () -> Unit>? = null
    private val number = AtomicInteger()
    private lateinit var tts: TextToSpeech

    init {
        tts = TextToSpeech(context.applicationContext) { status -> started(status) }
    }

    private fun started(status: Int) {
        if (status != TextToSpeech.SUCCESS) { known("broken"); return }
        val result = tts.setLanguage(Locale.forLanguageTag("tr-TR"))
        if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED) { known("missing"); return }
        voices = runCatching {
            tts.voices.orEmpty().filter {
                it.locale.language == "tr" && !it.isNetworkConnectionRequired &&
                    TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED !in it.features
            }.sortedBy { it.name }
        }.getOrDefault(emptyList())
        tts.setAudioAttributes(SPEECH)
        tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {}
            override fun onDone(utteranceId: String?) = end(utteranceId)
            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) { found = "missing"; end(utteranceId) }
            override fun onError(utteranceId: String?, errorCode: Int) { found = "missing"; end(utteranceId) }
            override fun onStop(utteranceId: String?, interrupted: Boolean) = end(utteranceId)
        })
        // without its Turkish downloaded the engine speaks with a voice on the internet, and is silent without one
        known("ready", if (voices.isEmpty()) "online" else "ready")
        waiting?.invoke()
        waiting = null
    }

    private fun known(now: String, told: String = now) {
        state = now
        found = told
    }

    /** Says a line; [done] hears once that it ended (or could not be said). */
    fun say(text: String, voice: Int, speed: Float, done: () -> Unit = {}) {
        if (state == "starting") { waiting = { say(text, voice, speed, done) }; return }
        if (state != "ready") { done(); return }
        voices.takeIf { it.isNotEmpty() }?.let { runCatching { tts.voice = it[voice % it.size] } }
        tts.setPitch(DubText.pitch(voice))
        tts.setSpeechRate(speed)
        val id = "dub" + number.incrementAndGet()
        ended = id to done
        if (runCatching { tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, id) }.getOrNull() != TextToSpeech.SUCCESS) end(id)
    }

    private fun end(id: String?) {
        val (mine, then) = ended ?: return
        if (mine != id) return
        ended = null
        then()
    }

    fun stop() {
        waiting = null
        ended = null
        if (state == "ready") runCatching { tts.stop() }
    }

    fun close() {
        waiting = null
        ended = null
        runCatching { tts.shutdown() }
    }

    companion object {
        /** What the last voice found on this device, for the Dublaj page: ready | online | missing | broken; "" before any was made. */
        @Volatile var found = ""
            private set
    }
}

/** Google's speech model with the player's own key. Only the Turkish text goes there, never a picture. */
class GeminiVoice(private val key: String) {
    private val fetcher = Executors.newFixedThreadPool(2)
    private val player = Executors.newSingleThreadExecutor()
    private val ready = object : LinkedHashMap<String, Future<GeminiSpeech.Pcm>>() {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Future<GeminiSpeech.Pcm>>?) = size > 6
    }
    /** Goes up with every line: what was playing stops, and a sound that comes late is not played. */
    private val turn = AtomicInteger()
    @Volatile private var model = 0
    @Volatile private var keepOff = true

    /** Starts asking for the sound of a line, so that it is there when the line is shown. */
    @Synchronized fun prepare(text: String, voice: String): Future<GeminiSpeech.Pcm> =
        ready.getOrPut("$voice|$text") { fetcher.submit(Callable { fetch(text, voice) }) }

    /**
     * Plays a line (the Dubber starts one only when the one before ended); [failed] hears why Google gave no sound,
     * [played] that it did, [finished] that it was played to its end.
     */
    fun play(text: String, voice: String, speed: Float, failed: (Throwable) -> Unit, played: () -> Unit, finished: () -> Unit) {
        val mine = turn.incrementAndGet()
        val sound = prepare(text, voice)
        player.execute {
            val pcm = try {
                waitFor(sound, mine) ?: return@execute
            } catch (problem: Throwable) {
                if (turn.get() == mine) failed(problem)
                return@execute
            }
            played()
            runCatching { playPcm(pcm, speed, mine) }.onFailure { Log.w(TAG, "dub play", it) }
            if (turn.get() == mine) finished()
        }
    }

    fun stop() { turn.incrementAndGet() }

    fun close() {
        stop()
        fetcher.shutdownNow()
        player.shutdownNow()
    }

    /** The sound, or null when a newer line came first; throws what the asking threw. */
    private fun waitFor(sound: Future<GeminiSpeech.Pcm>, mine: Int): GeminiSpeech.Pcm? {
        while (turn.get() == mine) {
            try {
                return sound.get(100, TimeUnit.MILLISECONDS)
            } catch (_: TimeoutException) {
            } catch (problem: ExecutionException) {
                throw problem.cause ?: problem
            }
        }
        return null
    }

    private fun playPcm(pcm: GeminiSpeech.Pcm, speed: Float, mine: Int) {
        val channel = if (pcm.channels == 2) AudioFormat.CHANNEL_OUT_STEREO else AudioFormat.CHANNEL_OUT_MONO
        val format = AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(pcm.rate).setChannelMask(channel).build()
        val least = AudioTrack.getMinBufferSize(pcm.rate, channel, AudioFormat.ENCODING_PCM_16BIT)
        val track = AudioTrack.Builder().setAudioAttributes(SPEECH).setAudioFormat(format)
            .setBufferSizeInBytes(max(least, 9600)).setTransferMode(AudioTrack.MODE_STREAM).build()
        try {
            if (speed != 1f) runCatching { track.playbackParams = PlaybackParams().setSpeed(speed) }
            track.play()
            var at = 0
            while (at < pcm.bytes.size && turn.get() == mine) {
                val n = track.write(pcm.bytes, at, min(4800, pcm.bytes.size - at))
                if (n <= 0) break
                at += n
            }
            val frames = at / (2 * pcm.channels)
            val end = System.nanoTime() + ((frames.toDouble() / pcm.rate / speed + 1.0) * 1e9).toLong()
            while (turn.get() == mine && track.playbackHeadPosition < frames && System.nanoTime() < end) Thread.sleep(30)
        } finally {
            runCatching { track.pause(); track.flush() }
            track.release()
        }
    }

    private fun fetch(text: String, voice: String): GeminiSpeech.Pcm {
        while (true) {
            val models = GeminiSpeech.MODELS
            try {
                return ask(text, voice, models[min(model, models.size - 1)])
            } catch (refused: GeminiRefused) {
                when {
                    refused.code == 404 && model < models.size - 1 -> model++
                    refused.code == 400 && keepOff && "store" in refused.body -> keepOff = false
                    else -> throw refused
                }
            }
        }
    }

    private fun ask(text: String, voice: String, model: String): GeminiSpeech.Pcm {
        val body = GeminiSpeech.body(text, voice, model, keepOff)
        val c = URL(GeminiSpeech.ADDRESS).openConnection() as HttpURLConnection
        try {
            c.connectTimeout = 3000
            c.readTimeout = 10000
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.setRequestProperty("x-goog-api-key", key)
            c.outputStream.use { it.write(body.toString().toByteArray()) }
            if (c.responseCode != 200) throw GeminiRefused(c.responseCode, errorStart(c))
            val answer = JSONObject(c.inputStream.use { it.readBytes().toString(Charsets.UTF_8) })
            val sound = GeminiSpeech.audio(answer) ?: throw IOException("Google: no sound")
            return GeminiSpeech.pcm(sound)
        } catch (problem: JSONException) {
            throw IOException("Google: unknown answer")
        } finally {
            c.disconnect()
        }
    }
}

/** Reads the Turkish of the spoken lines aloud, as chosen on the Dublaj page. */
class Dubber(context: Context, settings: Settings) {
    private val many = settings.dubVoices != "one"
    /** A line is always said to its end; those shown meanwhile wait and are said a little faster. */
    private val queue = DubQueue(DubText.speed(settings.dubSpeed))
    private val device = DeviceVoice(context)
    private val google = if (settings.dub == DubText.GOOGLE && settings.geminiKey.isNotEmpty()) GeminiVoice(settings.geminiKey) else null

    /** Asks Google for the sound as soon as the Turkish is there; the device's voice needs nothing ahead. */
    fun prepare(turkish: String, speaker: String?) {
        val google = google ?: return
        val line = DubText.line(turkish, speaker) ?: return
        google.prepare(line.words, googleVoice(line.who))
    }

    /**
     * Says a line of the subtitle [key], after the one being said ends. Only the subtitle is said, in the voice of
     * whoever says it.
     */
    fun say(turkish: String, speaker: String?, key: Any? = null) {
        val line = DubText.line(turkish, speaker) ?: return
        queue.add(line, key)?.let(::start)
    }

    private fun start(turn: DubQueue.Turn) {
        val words = turn.line.words
        val who = turn.line.who
        val own = DubText.voice(who, DubText.DEVICE_VOICES, many)
        val next = { queue.done(turn.id)?.let(::start); Unit }
        val google = google
        if (google == null) { device.say(words, own, turn.speed, next); return }
        google.play(words, googleVoice(who), turn.speed, failed = { problem ->
            googleSays = GeminiCheck.verdict(problem)
            Log.w(TAG, "dub google ${googleSays}")
            device.say(words, own, turn.speed, next)
        }, played = { googleSays = "works" }, finished = next)
    }

    fun stop() {
        queue.clear()
        google?.stop()
        device.stop()
    }

    fun close() {
        google?.close()
        device.close()
    }

    private fun googleVoice(speaker: String?) = GeminiSpeech.VOICES[DubText.voice(speaker, GeminiSpeech.VOICES.size, many)]

    companion object {
        /** What Google's voice answered last (GeminiCheck's words), for the Dublaj page; "" before any line. */
        @Volatile var googleSays = ""
    }
}
