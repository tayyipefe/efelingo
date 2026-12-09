package com.efe.altyazitr

import android.content.Context
import com.efe.altyazitr.steady.ReadPlausibility
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.Locale
import kotlin.random.Random

/**
 * The game's lines and their words, kept on this phone to learn English from: each word has its Turkish meaning and a
 * box that says how well it is known, as on flash cards. The meaning comes from the translator on the phone, a word on
 * its own, or from the English teacher (Gemini, see [Teacher]), who reads the whole line: a line it checked has a
 * right Turkish and each word's meaning in that line ([Sense]), and those meanings are "sure".
 */
class LessonBook(private val file: File?, private val clock: () -> Long = System::currentTimeMillis) {
    /** What a word means in one line: its Turkish there, its dictionary form, its kind (isim, fiil…) and a short note. */
    data class Sense(val meaning: String, val base: String = "", val kind: String = "", val note: String = "")
    data class Line(
        val english: String, val turkish: String, val game: String, val at: Long,
        /** The teacher read this line: its Turkish and [senses] are its. */
        val checked: Boolean = false,
        val senses: Map<String, Sense> = emptyMap(),
    )
    data class Token(val text: String, val key: String?)
    data class Quiz(val word: String, val line: Line, val options: List<String>, val answer: Int)
    data class Tally(val lines: Int, val words: Int, val learned: Int)
    /** A word for Anki: its Turkish, and the last line of the game it came in with that line's Turkish. */
    data class Card(val word: String, val meaning: String, val english: String, val turkish: String, val base: String = "", val kind: String = "")

    /** [sure]: the meaning is the teacher's, which the phone's does not take the place of. */
    private class Word(
        var seen: Int = 0, var box: Int = 0, var due: Long = 0, var asked: Int = 0, var meaning: String? = null, var sure: Boolean = false,
    )

    private val lines = ArrayList<Line>()
    private val words = LinkedHashMap<String, Word>()
    private val heard = HashSet<String>()

    init { load() }

    /**
     * Keeps a line the game said with its Turkish; false when nothing changed or it has no word to learn. A newer
     * Turkish of a kept line takes the old one's place, and so does a line that grew from the last one.
     */
    @Synchronized fun record(english: String, turkish: String, game: String = ""): Boolean {
        val en = splitSpeaker(english.trim()).second.trim()
        val tr = splitSpeaker(turkish.trim()).second.trim()
        val keys = keys(en)
        if (tr.isEmpty() || keys.isEmpty()) return false
        val key = squeeze(en)
        if (key in heard) {
            // the same line again: its newer Turkish (the answer to the whole line, or a better one) is kept
            val at = lines.indexOfLast { squeeze(it.english) == key }
            // the teacher's Turkish is kept: it read the whole line
            if (at < 0 || lines[at].checked || squeeze(lines[at].turkish) == squeeze(tr)) return false
            lines[at] = lines[at].copy(turkish = tr)
            save()
            return true
        }
        val last = lines.lastOrNull()
        val start = last?.let { squeeze(it.english) } ?: ""
        val lately = last != null && clock() - last.at < GROWS_WITHIN
        // a piece of the last line read once more is no line of its own
        if (lately && key.length < start.length && start.startsWith(key)) return false
        if (lately && start.length >= GROWN_FROM && key.length > start.length && key.startsWith(start)) {
            // the line grew on the screen ("Stay close to the" → "Stay close to the ship."): it takes its start's place
            val before = keys(last.english).toSet()
            lines[lines.lastIndex] = Line(en, tr, game, last.at)
            heard.remove(start)
            heard += key
            for (word in keys) if (word !in before) words.getOrPut(word) { Word() }.seen++
            if (words.size > MOST_WORDS) forgetRareWords()
            save()
            return true
        }
        heard += key
        lines += Line(en, tr, game, clock())
        while (lines.size > MOST_LINES) heard.remove(squeeze(lines.removeAt(0).english))
        for (key in keys) words.getOrPut(key) { Word() }.seen++
        if (words.size > MOST_WORDS) forgetRareWords()
        save()
        return true
    }

    @Synchronized fun lines(): List<Line> = lines.toList()

    /** The Turkish meaning of a word, when the translator gave one. */
    @Synchronized fun meaning(key: String): String? = words[key]?.meaning?.takeIf { it.isNotEmpty() }

    /** What a word means in this line: the teacher's meaning there, else the word's own. */
    @Synchronized fun meaningIn(line: Line, key: String): String? =
        line.senses[key]?.meaning?.takeIf { it.isNotEmpty() } ?: meaning(key)

    /** The teacher's word on a word of this line, when it read the line. */
    @Synchronized fun sense(line: Line, key: String): Sense? = line.senses[key]

    /**
     * The phone's translator's answer for one word; an answer that is the word itself (a name, a made-up word) means
     * none. A meaning the teacher gave stays.
     */
    @Synchronized fun define(key: String, answer: String) {
        val word = words[key] ?: return
        if (word.sure) return
        val meaning = plain(answer)
        word.meaning = if (meaning.lowercase(Locale.ROOT) == key || meaning.isBlank()) "" else meaning
        save()
    }

    /**
     * The teacher's answer for a line: its Turkish (a blank one keeps the old) and what its words mean in it. A word
     * without a sure meaning takes the one it has here; false when the book has no such line.
     */
    @Synchronized fun teach(english: String, turkish: String, senses: Map<String, Sense>): Boolean {
        val key = squeeze(splitSpeaker(english.trim()).second)
        val own = keys(english).toSet()
        val kept = senses.filterKeys { it in own }.mapValues { (_, s) -> s.copy(meaning = plain(s.meaning)) }
        var found = false
        for (i in lines.indices) {
            val line = lines[i]
            if (squeeze(line.english) != key) continue
            lines[i] = line.copy(turkish = turkish.trim().ifEmpty { line.turkish }, checked = true, senses = kept)
            found = true
        }
        if (!found) return false
        for ((word, sense) in kept) {
            val known = words[word] ?: continue
            if (known.sure && !known.meaning.isNullOrEmpty()) continue
            known.meaning = sense.meaning
            known.sure = true
        }
        save()
        return true
    }

    /** Lines the teacher did not read yet, the newest first. */
    @Synchronized fun unchecked(count: Int): List<Line> = lines.asReversed().filter { !it.checked }.take(count)

    /** For each of these words its last line the teacher did not read, each line once, in the book's order. */
    @Synchronized fun linesOf(keys: List<String>): List<Line> {
        val wanted = keys.toSet()
        val last = LinkedHashMap<String, Line>()
        for (line in lines) if (!line.checked) for (key in keys(line.english)) if (key in wanted) last[key] = line
        return lines.filter { line -> last.values.any { it === line } }
    }

    /** The kept line with this English, whatever its marks. */
    @Synchronized fun lineOf(english: String): Line? {
        val key = squeeze(splitSpeaker(english.trim()).second)
        return lines.lastOrNull { squeeze(it.english) == key }
    }

    /** Words still without a meaning, the most seen first. */
    @Synchronized fun undefined(count: Int): List<String> =
        words.entries.filter { it.value.meaning == null }.sortedByDescending { it.value.seen }.take(count).map { it.key }

    /** Of these words, the ones in the book without the teacher's meaning. */
    @Synchronized fun unsure(keys: List<String>): List<String> = keys.filter { words[it]?.sure == false }

    /** Of these words, the ones in the book the translator was not asked about yet. */
    @Synchronized fun missing(keys: List<String>): List<String> = keys.filter { key -> words[key]?.let { it.meaning == null } == true }

    /**
     * A right answer puts the word in the next box, which waits longer; a wrong one puts it back to the first.
     * True when this answer made the word a learned one.
     */
    @Synchronized fun answer(key: String, right: Boolean): Boolean {
        val word = words[key] ?: return false
        word.asked++
        val before = word.box
        word.box = if (right) minOf(word.box + 1, WAITS.size - 1) else 0
        word.due = clock() + WAITS[word.box]
        save()
        return before < LEARNED && word.box >= LEARNED
    }

    /**
     * Five words to match with their meanings, all meanings different: the words answered wrong or due again first,
     * then the most seen new ones, then those due soonest. Null while fewer than four words have a meaning.
     */
    @Synchronized fun pairs(random: Random, count: Int = 5): List<Pair<String, String>>? {
        val now = clock()
        val known = asked().entries
        val order = known.sortedWith(compareBy(
            { if (it.value.asked > 0 && it.value.due <= now) 0 else if (it.value.asked == 0) 1 else 2 },
            { it.value.box }, { -it.value.seen }, { it.value.due }))
        val picked = LinkedHashMap<String, String>()          // meaning to word, so no meaning comes twice
        for ((key, word) in order) {
            if (picked.size == count) break
            picked.putIfAbsent(word.meaning!!, key)
        }
        if (picked.size < 4) return null
        return picked.map { (meaning, key) -> key to meaning }.shuffled(random)
    }

    /** How many words were heard for the first time at [since] or later. */
    @Synchronized fun newWords(since: Long): Int {
        val first = HashMap<String, Long>()
        for (line in lines) for (key in keys(line.english)) first.putIfAbsent(key, line.at)
        return first.values.count { it >= since }
    }

    @Synchronized fun box(key: String): Int = words[key]?.box ?: 0
    @Synchronized fun due(key: String): Long = words[key]?.due ?: 0

    /**
     * A word to ask with its line and four meanings to choose from: first a word answered wrong or due again, then
     * the most seen new word, else the one due soonest; the words in [avoid] (just asked) only when there is no other.
     * Null while fewer than four words have a meaning.
     */
    @Synchronized fun quiz(random: Random, avoid: Set<String> = emptySet()): Quiz? {
        val known = asked()
        if (known.size < 4) return null
        val lineOf = lastLines()
        val now = clock()
        val all = known.filterKeys { it in lineOf }.entries
        val asking = all.filter { it.key !in avoid }.ifEmpty { all }
        val pick = asking.filter { it.value.asked > 0 && it.value.due <= now }.minWithOrNull(compareBy({ it.value.box }, { it.value.due }))
            ?: asking.filter { it.value.asked == 0 }.maxByOrNull { it.value.seen }
            ?: asking.minByOrNull { it.value.due }
            ?: return null
        val line = lineOf.getValue(pick.key)
        val right = meaningIn(line, pick.key)!!
        // the word's other meanings would be right as well
        val own = setOf(right, pick.value.meaning)
        val others = known.filterKeys { it != pick.key }.values.mapNotNull { it.meaning }.filter { it !in own }.distinct()
            .shuffled(random).take(3)
        if (others.size < 3) return null
        val options = (others + right).shuffled(random)
        return Quiz(pick.key, line, options, options.indexOf(right))
    }

    /** The words heard most, with how many lines had them. */
    @Synchronized fun frequent(count: Int): List<Pair<String, Int>> =
        words.entries.sortedByDescending { it.value.seen }.take(count).map { it.key to it.value.seen }

    /** How many words have a meaning: the cards Anki would get. */
    @Synchronized fun known(): Int = words.values.count { !it.meaning.isNullOrEmpty() }

    /** Every word the translator gave a meaning for, in the order first heard, with its meaning in the line shown. */
    @Synchronized fun cards(): List<Card> {
        val last = lastLines()
        return words.entries.mapNotNull { (key, word) ->
            if (word.meaning.isNullOrEmpty()) return@mapNotNull null
            val line = last[key] ?: return@mapNotNull Card(key, word.meaning!!, "", "")
            val sense = line.senses[key]
            Card(key, meaningIn(line, key)!!, line.english, line.turkish, sense?.base?.takeIf { it != key } ?: "", sense?.kind ?: "")
        }
    }

    /**
     * The words to ask, those with a meaning: only the sure ones once four are sure, so that the phone's guesses are
     * not asked beside the teacher's.
     */
    private fun asked(): Map<String, Word> {
        val known = words.filter { !it.value.meaning.isNullOrEmpty() }
        val sure = known.filter { it.value.sure }
        return if (sure.size >= 4) sure else known
    }

    /** Each word's last line, a line the teacher read before one it did not. */
    private fun lastLines(): Map<String, Line> {
        val last = HashMap<String, Line>()
        for (line in lines) for (key in keys(line.english)) if (line.checked || last[key]?.checked != true) last[key] = line
        return last
    }

    /** Lines, words, and words in the fourth box or later: answered right three times in a row. */
    @Synchronized fun tally() = Tally(lines.size, words.size, words.values.count { it.box >= LEARNED })

    @Synchronized fun clear() {
        lines.clear()
        words.clear()
        heard.clear()
        file?.delete()
    }

    /** Many words seen once are dropped first, never one being learned. */
    private fun forgetRareWords() {
        val rare = words.entries.filter { it.value.asked == 0 }.sortedBy { it.value.seen }.take(words.size - MOST_WORDS).map { it.key }
        rare.forEach(words::remove)
    }

    private fun load() {
        val source = file?.takeIf { it.exists() } ?: return
        runCatching {
            val all = JSONObject(source.readText())
            val saved = all.optJSONArray("lines") ?: JSONArray()
            for (i in 0 until saved.length()) {
                val o = saved.getJSONObject(i)
                val senses = LinkedHashMap<String, Sense>()
                o.optJSONObject("s")?.let { s ->
                    for (key in s.keys()) s.getJSONObject(key).let { w ->
                        senses[key] = Sense(w.optString("m"), w.optString("b"), w.optString("k"), w.optString("n"))
                    }
                }
                val line = Line(o.getString("e"), o.getString("t"), o.optString("g"), o.optLong("at"), o.optBoolean("c"), senses)
                lines += line
                heard += squeeze(line.english)
            }
            val known = all.optJSONObject("words") ?: JSONObject()
            for (key in known.keys()) {
                val o = known.getJSONObject(key)
                words[key] = Word(o.optInt("n"), o.optInt("b"), o.optLong("d"), o.optInt("a"), if (o.has("m")) o.getString("m") else null,
                    o.optBoolean("u"))
            }
        }.onFailure {
            // a broken file is started again rather than stopping the app
            lines.clear(); words.clear(); heard.clear()
        }
    }

    private fun save() {
        val target = file ?: return
        val all = JSONObject()
        all.put("lines", JSONArray().apply {
            for (line in lines) put(JSONObject().put("e", line.english).put("t", line.turkish).put("g", line.game).put("at", line.at).apply {
                if (line.checked) put("c", true)
                if (line.senses.isNotEmpty()) put("s", JSONObject().apply {
                    for ((key, s) in line.senses) put(key, JSONObject().put("m", s.meaning).put("b", s.base).put("k", s.kind).put("n", s.note))
                })
            })
        })
        all.put("words", JSONObject().apply {
            for ((key, w) in words) put(key, JSONObject().put("n", w.seen).put("b", w.box).put("d", w.due).put("a", w.asked).apply {
                w.meaning?.let { put("m", it) }
                if (w.sure) put("u", true)
            })
        })
        runCatching {
            val part = File(target.path + ".new")
            part.writeText(all.toString())
            if (!part.renameTo(target)) { target.delete(); part.renameTo(target) }
        }
    }

    companion object {
        const val MOST_LINES = 400
        const val MOST_WORDS = 3000
        /** A line read again within this time, longer and with the last one's letters first, grew from it. */
        const val GROWS_WITHIN = 60_000L
        /** Letters the start of a grown line needs, so that "Yes." and "Yes, sir." stay two lines. */
        const val GROWN_FROM = 8
        const val LEARNED = 3
        /** How long a word waits in each box before it is asked again: now, 10 minutes, 1, 3, 7 and 21 days. */
        val WAITS = listOf(0L, 10 * 60_000L, 86_400_000L, 3 * 86_400_000L, 7 * 86_400_000L, 21 * 86_400_000L)
        private val TURKISH = Locale.forLanguageTag("tr")

        /** A meaning as the book keeps it: small letters, no marks around it. */
        internal fun plain(text: String) = text.trim().trim('.', '!', '?', ',', ';', ':', '"', '\'').trim().lowercase(TURKISH)

        private val WORD = Regex("""[A-Za-z]+(?:'[A-Za-z]+)*""")
        private val SENTENCE_END = Regex("""[.!?…]["'”’)]*\s*$""")

        /** Little words that carry no meaning of their own to learn. */
        private val LITTLE = setOf(
            "a", "an", "the", "and", "or", "but", "if", "so", "of", "to", "in", "on", "at", "by", "for", "from", "with", "as",
            "is", "am", "are", "was", "were", "be", "been", "being", "do", "does", "did", "have", "has", "had",
            "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them", "my", "your", "his", "its", "our",
            "their", "mine", "yours", "this", "that", "these", "those", "there", "here", "what", "who", "which", "when",
            "where", "why", "how", "not", "no", "yes", "oh", "ok", "okay", "ah", "uh", "um", "hmm", "hey", "yeah", "just",
            "very", "too", "all", "any", "some", "can", "could", "will", "would", "shall", "should", "may", "might", "must",
            "i'm", "you're", "he's", "she's", "it's", "we're", "they're", "i've", "you've", "we've", "they've", "i'll",
            "you'll", "he'll", "she'll", "we'll", "they'll", "i'd", "you'd", "he'd", "she'd", "we'd", "they'd", "don't",
            "doesn't", "didn't", "can't", "won't", "isn't", "aren't", "wasn't", "weren't", "hasn't", "haven't", "hadn't",
            "let's", "that's", "there's", "what's", "who's", "here's", "then", "than", "also", "s", "t", "ll", "re", "ve", "d",
        )

        /** Every word of a line in order; [Token.key] is the word to learn, null for little words and names. */
        fun tokens(english: String): List<Token> {
            val text = english.replace('’', '\'').replace('‘', '\'')
            val shouted = text.none { it.isLowerCase() }
            return WORD.findAll(text).map { match ->
                val word = match.value
                val key = word.lowercase(Locale.ROOT)
                val start = match.range.first == 0 || SENTENCE_END.containsMatchIn(text.substring(0, match.range.first)) ||
                    text.substring(0, match.range.first).isBlank()
                val name = !shouted && word[0].isUpperCase() && !start && key != "i"
                Token(word, key.takeUnless { name || it in LITTLE || it.length < 3 })
            }.toList()
        }

        /** The words to learn in a line, each once. */
        fun keys(english: String): List<String> = tokens(english).mapNotNull { it.key }.distinct()

        /** The words to learn that are not among the most common English words. */
        fun fresh(english: String): List<String> = keys(english).filter { it !in ReadPlausibility.COMMON }

        @Volatile private var shared: LessonBook? = null

        /** The one book of this phone, in the app's own folder; nothing in it leaves the phone. */
        fun of(context: Context): LessonBook = shared ?: synchronized(this) {
            shared ?: LessonBook(File(context.applicationContext.filesDir, "lessons.json")).also { shared = it }
        }
    }
}
