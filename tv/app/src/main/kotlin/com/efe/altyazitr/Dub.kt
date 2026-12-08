// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import java.util.Base64
import java.util.Locale

/** What the dubbing says of a Turkish line, and in which voice. */
object DubText {
    const val OFF = "off"
    const val DEVICE = "device"
    const val GOOGLE = "gemini"
    /** How many voices the device's own speech makes out of its Turkish voices and pitches. */
    const val DEVICE_VOICES = 7

    private val NOTES = Regex("""\[[^\]]*]|\([^)]*\)|♪[^♪]*♪?""")
    private val DASHES = Regex("""(^|\n)\s*[-–—]+\s*""")
    private val SPACES = Regex("""\s+""")
    private val LETTER = Regex("""\p{L}""")
    private val BUTTONS = mapOf("✕" to "çarpı", "○" to "daire", "△" to "üçgen", "□" to "kare")
    private val PITCHES = floatArrayOf(1f, 0.85f, 1.15f, 0.75f, 1.25f, 0.95f, 1.08f, 0.8f, 1.2f, 0.9f)

    /**
     * The words to say: without the [speaker]'s name the English carried, without sound notes in brackets or
     * parentheses, with the controller's buttons as words; null when no word is left.
     */
    fun words(turkish: String, speaker: String?): String? {
        var text = turkish.trim()
        if (!speaker.isNullOrBlank()) {
            text = Regex("""^\s*${Regex.escape(speaker.trim())}\s*(?::|[-–—]+)\s*""", RegexOption.IGNORE_CASE).replace(text, "")
        }
        text = NOTES.replace(text, " ")
        text = DASHES.replace(text, "$1")
        for ((sign, word) in BUTTONS) text = text.replace(sign, word)
        text = SPACES.replace(text, " ").trim()
        return text.takeIf { LETTER.containsMatchIn(it) }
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
