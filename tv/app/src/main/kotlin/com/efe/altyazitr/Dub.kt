// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import java.util.Base64
import java.util.Locale

/** What is said of a line, and who says it (the name found in the English or in the Turkish). */
data class DubLine(val who: String?, val words: String)

/**
 * The order of the said lines. A line being said is always said to its end; the lines shown meanwhile wait, at most
 * [WAITING] of them (the oldest waiting one goes), and are said a little faster so that the voice catches up with the game.
 */
class DubQueue(private val speed: Float, private val clock: () -> Double = { System.nanoTime() / 1e9 }) {
    /** A line to say now, how fast, and its number for [done]. */
    data class Turn(val id: Int, val line: DubLine, val speed: Float)

    private var saying: Turn? = null
    private var since = 0.0
    private var count = 0
    /** Lines waiting, with the subtitle each belongs to (null when not known). */
    private val waiting = ArrayDeque<Pair<DubLine, Any?>>()

    /**
     * A new line of the subtitle [key]: the turn to start now, or null when it waits (or is said or waiting already).
     * A newer Turkish of a waiting subtitle takes the older one's place.
     */
    @Synchronized fun add(line: DubLine, key: Any? = null): Turn? {
        val now = clock()
        // a line whose end never came is taken as ended
        saying?.let { if (now - since > longest(it)) saying = null }
        val current = saying ?: return start(line, speed, now)
        if (current.line.words == line.words || waiting.any { it.first.words == line.words }) return null
        val same = if (key == null) -1 else waiting.indexOfFirst { it.second == key }
        if (same >= 0) { waiting[same] = line to key; return null }
        waiting.addLast(line to key)
        while (waiting.size > WAITING) waiting.removeFirst()
        return null
    }

    /** The line of turn [id] ended: the next waiting one, a little faster; null when none waits (or [id] is old). */
    @Synchronized fun done(id: Int): Turn? {
        if (saying?.id != id) return null
        saying = null
        val next = waiting.removeFirstOrNull()?.first ?: return null
        return start(next, minOf(speed * (1 + CATCH_UP * (waiting.size + 1)), FASTEST), clock())
    }

    /** Nothing is said any more, nothing waits. */
    @Synchronized fun clear() {
        saying = null
        waiting.clear()
    }

    private fun start(line: DubLine, speed: Float, now: Double): Turn {
        since = now
        return Turn(++count, line, speed).also { saying = it }
    }

    companion object {
        const val WAITING = 2
        /** Each line behind the game makes the next one this much faster. */
        const val CATCH_UP = 0.15f
        const val FASTEST = 2f

        /** Seconds after which a line still being said is taken as ended: its sound may have been fetched first. */
        fun longest(turn: Turn): Double = 15.0 + turn.line.words.length / 8.0 / turn.speed
    }
}

/** What the dubbing says of a Turkish line, and in which voice. Only the subtitle is said: no names, no buttons. */
object DubText {
    const val OFF = "off"
    const val DEVICE = "device"
    const val GOOGLE = "gemini"
    /** How many voices the device's own speech makes out of its Turkish voices and pitches. */
    const val DEVICE_VOICES = 7

    /** The Hız choice of the Dublaj page: normal | fast | faster. */
    fun speed(choice: String): Float = when (choice) {
        "fast" -> 1.25f
        "faster" -> 1.5f
        else -> 1f
    }

    private val NOTES = Regex("""\[[^\]]*]|\([^)]*\)|♪[^♪]*♪?""")
    private val DASH = Regex("""^[-–—]+\s*""")
    private val SPACES = Regex("""\s+""")
    /** A controller's button: a line with one is a hint of the game, not something said. */
    private val BUTTON = Regex("""[✕✖⨯○◯△□▢◻]|(?<![\p{L}\d])[LR][1-3](?![\p{L}\d\-])""")
    /** "Cal:", "BD-1:", "Dikkat:": up to three capitalised words before a colon. */
    private val COLON_NAME = Regex("""^(\p{Lu}[\p{L}\d'’.\-]*(?: [\p{Lu}\d][\p{L}\d'’.\-]*){0,2}) ?:(?: (.*)|$)""", RegexOption.DOT_MATCHES_ALL)
    /** "CAL - ...": a name in capitals before a dash. */
    private val DASH_NAME = Regex("""^(\p{Lu}[\p{Lu}\d'’.\-]{1,20}(?: [\p{Lu}\d][\p{Lu}\d'’.\-]{0,20}){0,2}) ?[-–—]+ (.*)""", RegexOption.DOT_MATCHES_ALL)
    /** "CAL İyi denemeydi.": a name in capitals right before the sentence (or on the line above it). */
    private val CAPS_NAME = Regex("""^(\p{Lu}[\p{Lu}\d'’.\-]{1,20}(?: [\p{Lu}\d][\p{Lu}\d'’.\-]{0,20}){0,2}) (?=\p{Lu}\p{Ll})(.*)""", RegexOption.DOT_MATCHES_ALL)
    private val ENDS = Regex("""[.!?…]["'”’)»]*$""")
    private val MARK = Regex("""[.!?…,;]""")
    private val PITCHES = floatArrayOf(1f, 0.85f, 1.15f, 0.75f, 1.25f, 0.95f, 1.08f, 0.8f, 1.2f, 0.9f)

    /** The words to say of a line; null when nothing in it is a sentence. */
    fun words(turkish: String, speaker: String?): String? = line(turkish, speaker)?.words

    /**
     * Only the subtitle: without the [speaker]'s name (or a name the Turkish itself carries), without sound notes in
     * brackets or parentheses, without lines that show the controller's buttons and without what is not a sentence
     * (a name alone, "Atla", "Devam et"); null when nothing is left.
     */
    fun line(turkish: String, speaker: String?): DubLine? {
        val given = speaker?.trim()?.takeIf { it.isNotEmpty() }
        val pieces = mutableListOf<String>()
        for (raw in NOTES.replace(turkish, " ").split('\n')) {
            val line = SPACES.replace(raw, " ").trim()
            if (line.isEmpty() || BUTTON.containsMatchIn(line)) continue
            val dashed = DASH.containsMatchIn(line)
            val body = DASH.replace(line, "")
            // a line that goes on with the sentence above it joins it ("Oğlum, bu yolculuk" / "çok uzun olacak.")
            if (pieces.isEmpty() || dashed || name(body, given).first != null || ENDS.containsMatchIn(pieces.last())) {
                pieces += body
            } else {
                pieces[pieces.lastIndex] = pieces.last() + " " + body
            }
        }
        var who = given
        val said = pieces.mapNotNull { piece ->
            val (name, rest) = name(piece, given)
            if (who == null) who = name
            rest.trim().takeIf { sentence(it) }
        }
        return if (said.isEmpty()) null else DubLine(who, said.joinToString(" "))
    }

    /** The name at the start of a piece and what comes after it. */
    private fun name(piece: String, given: String?): Pair<String?, String> {
        if (given != null) {
            val own = Regex("""^${Regex.escape(given)} ?(?::|[-–—]+) ?""", RegexOption.IGNORE_CASE).find(piece)
            if (own != null) return given to piece.substring(own.range.last + 1)
        }
        COLON_NAME.find(piece)?.let { return it.groupValues[1] to it.groupValues[2] }
        DASH_NAME.find(piece)?.let { return it.groupValues[1] to it.groupValues[2] }
        CAPS_NAME.find(piece)?.let { return it.groupValues[1] to it.groupValues[2] }
        return null to piece
    }

    /** A sentence has letters and a mark of one, or at least three words; a name or a title in capitals is not one. */
    private fun sentence(text: String): Boolean {
        if (text.none { it.isLetter() }) return false
        if (text.none { it.isLowerCase() } && !ENDS.containsMatchIn(text)) return false
        return MARK.containsMatchIn(text) || text.split(' ').size >= 3
    }

    /** Lines without a name have voice 0; a name keeps one of the others, the same every time. */
    fun voice(speaker: String?, count: Int, many: Boolean): Int {
        if (!many || speaker.isNullOrBlank() || count <= 1) return 0
        val key = speaker.uppercase(Locale.ROOT).filter { it.isLetterOrDigit() }
        if (key.isEmpty()) return 0
        return 1 + (fnv(key) % (count - 1)).toInt()
    }

    /** FNV-1a over the name's UTF-8 bytes: spreads short names well, and is the same on every version. */
    private fun fnv(text: String): Long =
        text.toByteArray(Charsets.UTF_8).fold(0x811c9dc5L) { h, b -> ((h xor (b.toLong() and 0xff)) * 0x01000193L) and 0xffffffffL }

    /** The device has few Turkish voices: a pitch of its own tells the talkers apart. */
    fun pitch(voice: Int): Float = PITCHES[Math.floorMod(voice, PITCHES.size)]
}

/** Google's speech model (Gemini TTS): the request and what comes back. Only the Turkish text goes there. */
object GeminiSpeech {
    const val ADDRESS = "https://generativelanguage.googleapis.com/v1beta/interactions"
    /** Fastest first; a model that is not there (404) hands over to the next. */
    val MODELS = listOf("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview")
    /** Deep and light voices in turns; the first one reads the lines without a name. */
    val VOICES = listOf("Charon", "Kore", "Puck", "Aoede", "Fenrir", "Leda", "Orus", "Zephyr", "Algenib", "Despina")
    /** Google's sound: 24 kHz, one channel, 16-bit little-endian samples. */
    const val RATE = 24000

    class Pcm(val rate: Int, val channels: Int, val bytes: ByteArray)

    /** [keepOff]: asks Google not to keep the exchange; left out if the service does not know the field. */
    fun body(text: String, voice: String, model: String, keepOff: Boolean): JSONObject {
        val content = JSONArray().put(JSONObject().put("type", "text").put("text", text))
        return JSONObject()
            .put("model", model)
            .put("input", JSONArray().put(JSONObject().put("type", "user_input").put("content", content)))
            .put("response_format", JSONObject().put("type", "audio"))
            .put("generation_config", JSONObject().put("speech_config", JSONArray().put(JSONObject().put("voice", voice))))
            .apply { if (keepOff) put("store", false) }
    }

    /** The sound in Google's answer, wherever this version of the service puts it; null when there is none. */
    fun audio(answer: JSONObject): ByteArray? {
        val data = fromSteps(answer) ?: fromOutputs(answer.optJSONArray("outputs")) ?: fromCandidates(answer)
            ?: answer.optJSONObject("output_audio")?.optString("data")?.takeIf { it.isNotEmpty() }
            ?: return null
        return runCatching { Base64.getMimeDecoder().decode(data) }.getOrNull()?.takeIf { it.isNotEmpty() }
    }

    private fun fromSteps(answer: JSONObject): String? {
        val steps = answer.optJSONArray("steps") ?: return null
        var last: String? = null
        for (i in 0 until steps.length()) {
            val step = steps.optJSONObject(i) ?: continue
            if (step.optString("type") != "model_output") continue
            fromOutputs(step.optJSONArray("content"))?.let { last = it }
        }
        return last
    }

    private fun fromOutputs(items: JSONArray?): String? {
        items ?: return null
        var last: String? = null
        for (i in 0 until items.length()) {
            val item = items.optJSONObject(i) ?: continue
            if (item.optString("type") == "audio") item.optString("data").takeIf { it.isNotEmpty() }?.let { last = it }
        }
        return last
    }

    private fun fromCandidates(answer: JSONObject): String? {
        val parts = answer.optJSONArray("candidates")?.optJSONObject(0)?.optJSONObject("content")?.optJSONArray("parts") ?: return null
        for (i in 0 until parts.length()) {
            val part = parts.optJSONObject(i) ?: continue
            val inline = part.optJSONObject("inlineData") ?: part.optJSONObject("inline_data") ?: continue
            inline.optString("data").takeIf { it.isNotEmpty() }?.let { return it }
        }
        return null
    }

    /** The samples of a WAV, or the bytes themselves when they have no header (Google's usual sound). */
    fun pcm(sound: ByteArray): Pcm {
        if (sound.size < 12 || text(sound, 0) != "RIFF" || text(sound, 8) != "WAVE") return Pcm(RATE, 1, sound)
        var rate = RATE
        var channels = 1
        var at = 12L
        while (at + 8 <= sound.size) {
            val start = (at + 8).toInt()
            val id = text(sound, at.toInt())
            val size = le32(sound, at.toInt() + 4)
            if (id == "fmt " && start + 8 <= sound.size) {
                channels = le16(sound, start + 2).coerceAtLeast(1)
                rate = le32(sound, start + 4).toInt().takeIf { it > 0 } ?: RATE
            }
            if (id == "data") {
                val end = if (size > sound.size - start) sound.size else start + size.toInt()
                return Pcm(rate, channels, sound.copyOfRange(start, end))
            }
            at = start + size + (size and 1L)
        }
        return Pcm(rate, channels, ByteArray(0))
    }

    private fun text(b: ByteArray, at: Int) = String(b, at, 4, Charsets.US_ASCII)
    private fun le16(b: ByteArray, at: Int) = (b[at].toInt() and 0xff) or ((b[at + 1].toInt() and 0xff) shl 8)
    private fun le32(b: ByteArray, at: Int): Long =
        (0..3).fold(0L) { sum, n -> sum or ((b[at + n].toLong() and 0xff) shl (8 * n)) }
}
