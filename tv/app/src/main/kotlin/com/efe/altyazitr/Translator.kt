package com.efe.altyazitr

import com.efe.altyazitr.steady.ButtonNames
import org.json.JSONObject
import java.io.File

/** Something that translates. Returns null for a text it cannot translate, throws when it is out of reach. */
interface Engine {
    val name: String
    fun translate(texts: List<String>): List<String?>

    /** `context`: the earlier lines of the talk, only to understand these; only Gemini uses them. */
    fun translate(texts: List<String>, context: List<String>): List<String?> = translate(texts)
}

data class Answer(val text: String, val engine: String)

const val ROUGH = "Cihaz"            // the engine in the device itself; its answers are not kept

/** Good translations, kept in a file between two starts. */
class TextCache(private val file: File?, private val most: Int = MOST) {
    private val texts = object : LinkedHashMap<String, String>(64, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, String>?) = size > most
    }

    /** Lines in the file; past twice [most] it is written again with only what is kept. */
    private var written = 0

    init {
        val file = file
        if (file != null && file.exists()) {
            runCatching {
                file.forEachLine { line ->
                    written++
                    runCatching { JSONObject(line) }.getOrNull()?.let { texts[it.getString("e")] = it.getString("t") }
                }
            }
        }
    }

    @Synchronized fun get(english: String): String? = texts[squeeze(english)]

    @Synchronized fun put(english: String, turkish: String) {
        val key = squeeze(english)
        if (key.isEmpty() || texts.put(key, turkish) == turkish) return
        val file = file ?: return
        runCatching {
            if (++written > 2 * most) {
                val fresh = File(file.path + ".new")
                fresh.writeText(texts.entries.joinToString("") { JSONObject().put("e", it.key).put("t", it.value).toString() + "\n" })
                if (!fresh.renameTo(file)) { file.delete(); fresh.renameTo(file) }
                written = texts.size
            } else {
                file.appendText(JSONObject().put("e", key).put("t", turkish).toString() + "\n")
            }
        }
    }

    companion object {
        /** Every text of a long game fits: a few megabytes on the phone. */
        const val MOST = 20_000
    }
}

/** What a language model writes instead of a translation, as _NOTES in answer_check.py on the computer. */
private val MODEL_NOTE = Regex(
    "^\\s*(çeviri|türkçesi|işte çeviri\\w*|translation)\\s*:|çeviremem|çevrilemez|çeviremiyorum|yardımcı olamam|" +
        "\\b(i\\s+can(not|'t)|i\\s+am\\s+unable|as\\s+an\\s+ai|language\\s+model|sorry)\\b",
    RegexOption.IGNORE_CASE)

/** A translation that leaves most of the English as it is, or a note of the model, is no translation. */
fun differs(turkish: String, english: String): Boolean {
    if (turkish.isBlank() || squeeze(turkish) == squeeze(english) || MODEL_NOTE.containsMatchIn(turkish)) return false
    val known = english.split(Regex("\\s+")).map(::squeeze).filter { it.length >= 4 }.toSet()
    val words = turkish.split(Regex("\\s+")).map(::squeeze).filter { it.length >= 4 }
    return words.isEmpty() || words.count { it in known } <= 0.5 * words.size
}

class Translator(
    private val pack: GamePack,
    private val cache: TextCache,
    private val engines: List<Engine>,
    private val clock: () -> Double = { System.nanoTime() / 1e9 },
) {
    private val restsUntil = HashMap<String, Double>()

    fun known(english: String): Answer? = pack.find(english)?.let { Answer(it, "Paket") }

    fun translate(english: String, context: List<String> = emptyList()): Answer? = translate(listOf(english), context)[0]

    fun translate(texts: List<String>, context: List<String> = emptyList()): List<Answer?> {
        val out = arrayOfNulls<Answer>(texts.size)
        val parts = texts.map { splitSpeaker(pack.fixSpeaker(it)) }
        // the controller's buttons are never translated: those in front of the words do not even go ("R3 Meditate")
        val words = parts.map { ButtonNames.split(it.second) }
        fun whole(n: Int, body: String): String {
            val said = ButtonNames.keep(words[n].body, body).let { if (words[n].lead.isEmpty()) it else "${words[n].lead} $it" }
            return parts[n].first?.let { "$it: $said" } ?: said
        }
        for (n in texts.indices) {
            val body = words[n].body
            if (body.isEmpty()) continue           // only buttons: nothing to translate
            out[n] = pack.find(body)?.let { Answer(whole(n, it), "Paket") }
                ?: cache.get(body)?.let { Answer(whole(n, it), "Bellek") }
        }
        for (engine in engines) {
            val open = texts.indices.filter { out[it] == null && words[it].body.isNotEmpty() }
            if (open.isEmpty()) break
            synchronized(restsUntil) { if (clock() < (restsUntil[engine.name] ?: 0.0)) null else true } ?: continue
            val answers = try {
                engine.translate(open.map { words[it].body }, context)
            } catch (problem: Exception) {
                synchronized(restsUntil) { restsUntil[engine.name] = clock() + REST }
                continue
            }
            for ((n, answer) in open.zip(answers)) {
                val body = words[n].body
                if (answer == null || !differs(answer, body)) continue
                out[n] = Answer(whole(n, answer.trim()), engine.name)
                if (engine.name != ROUGH) cache.put(body, ButtonNames.keep(body, answer.trim()))
            }
        }
        return out.toList()
    }

    private companion object { const val REST = 30.0 }
}
