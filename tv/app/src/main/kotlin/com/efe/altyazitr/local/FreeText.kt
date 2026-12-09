// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import java.util.Locale

/**
 * Phrases games use often, which the on-device machine translates word by word ("I've got your six" → "Altını aldım"),
 * become plain English with the same meaning before translation.
 */
object GameEnglish {
    private val phrases = listOf(
        "friendlies" to "allies",
        "(?:I've|I) got your six" to "I've got your back",
        "check your six" to "watch behind you",
        "heads up" to "watch out",
        "took you long enough" to "you're late",
        "we've got company" to "enemies are coming",
        "lock and load" to "get ready",
        "sitting ducks" to "easy targets",
        "moving in" to "going in",
    ).map { (pattern, plain) -> Regex("\\b$pattern\\b", RegexOption.IGNORE_CASE) to plain }

    /** Known phrases become plain English; a capital at the start of the match stays. */
    fun plain(sentence: String): String {
        var text = sentence
        for ((pattern, plain) in phrases) {
            text = pattern.replace(text) { match ->
                if (match.value.firstOrNull()?.isUpperCase() == true) plain.replaceFirstChar { it.uppercaseChar() } else plain
            }
        }
        return text
    }
}

/**
 * Safe fixes to the Turkish of the on-device machine: no space before punctuation, the source's "!", "?", "…" end is
 * kept, quotes as in the source; an order the machine gave as an infinitive ("Beklemek!") becomes an order again;
 * when the line talks with "sen", known polite orders become "sen" orders.
 */
object TurkishPostEdit {
    private val turkish = Locale("tr", "TR")
    private val spaceBeforePunctuation = Regex("[ \\t\u00A0]+(?=[,.!?;:…])")
    private val repeatedSpaces = Regex("[ \\t\u00A0]{2,}")

    /** Fixes the translation of one sentence; [source] is the English sentence. */
    fun apply(source: String, translation: String): String {
        if (translation.none { it.isLetter() }) return translation
        var text = quotes(source, translation)
        text = spaceBeforePunctuation.replace(text, "")
        text = repeatedSpaces.replace(text, " ").trim()
        text = orders(source, text)
        return ending(source, text)
    }

    /** Who an English sentence tells to do something: nobody, "you" ("Wait!") or "us" ("Let's go!"). */
    internal enum class Order { NONE, YOU, US }

    /** Verbs an English order starts with in games. */
    private val orderVerbs = setOf(
        "go", "come", "run", "wait", "stop", "look", "listen", "watch", "get", "take", "give", "bring", "hold", "keep",
        "follow", "move", "help", "stay", "find", "use", "open", "close", "shut", "press", "push", "pull", "hurry",
        "climb", "jump", "fight", "kill", "attack", "defend", "protect", "leave", "let", "tell", "say", "try", "grab",
        "hide", "duck", "shoot", "fire", "check", "see", "show", "make", "do", "put", "turn", "sit", "stand", "rest",
        "eat", "drink", "think", "remember", "forget", "trust", "believe", "catch", "throw", "cut", "break", "save",
        "search", "explore", "collect", "talk", "speak", "call", "ask", "answer", "be", "calm", "relax", "breathe",
        "focus", "mind", "pick", "drop", "lead", "return", "head", "meet", "destroy", "escape", "retreat", "charge",
        "cover", "aim", "reload", "wake", "sleep", "finish", "start", "begin", "continue", "hang", "clear", "step",
        "back", "carry", "lift", "release", "enter", "exit", "kneel", "swim", "dive", "fly", "land", "ride", "drive",
        "read", "write", "play", "pay", "buy", "sell", "choose", "prepare", "feed", "burn", "dig", "build", "fix",
        "repair", "heal", "survive", "hit", "strike", "block", "dodge", "roll", "sprint", "crouch", "sneak", "quit",
        "end", "forgive", "have", "learn", "fall", "knock", "light", "load", "mark", "send", "set", "sing", "spread",
        "stick", "kick", "lock", "unlock",
    )
    /** Said before an order ("Please wait", "Hey, run"); passed over. */
    private val beforeOrder = setOf(
        "please", "just", "now", "quick", "quickly", "hey", "oh", "okay", "ok", "so", "then", "and", "alright", "well",
        "guys", "everyone", "everybody", "kid", "boy",
    )
    /** A short line starting with these says who does something or what something is: no order. */
    private val notOrder = setOf(
        "i", "you", "he", "she", "it", "we", "they", "the", "a", "an", "my", "your", "his", "her", "its", "our", "their",
        "this", "that", "these", "those", "to", "there", "here", "what", "who", "why", "how", "when", "where", "is",
        "are", "was", "were", "not", "no", "yes", "i'm", "you're", "we're", "they're", "he's", "she's", "it's", "that's",
        "there's", "i'll", "you'll", "we'll", "they'll", "i've", "you've", "we've", "all", "some", "any", "every", "one",
    )
    private val letsAnywhere = Regex("(?<![\\p{L}])let(?:'s| us)(?![\\p{L}])")
    private val sentenceEnd = Regex("[.!?…]")
    private val lettersOnly = Regex("^[^\\p{L}]+|[^\\p{L}]+$")

    /** Is [source] an order, and to whom. */
    internal fun order(source: String): Order {
        val raw = source.replace('’', '\'').trim().split(Regex("\\s+")).filter { it.isNotEmpty() }
        val words = raw.map { lettersOnly.replace(it, "") }
        var i = 0
        // a called name ("Cal, wait") and words said before the order ("Please wait") are passed over
        while (i < words.size - 1) {
            val word = words[i]
            val lower = word.lowercase(Locale.ROOT)
            val called = raw[i].trimEnd('"', '\'', '”', ')').endsWith(",") && word.firstOrNull()?.isUpperCase() == true &&
                lower !in orderVerbs && lower !in notOrder
            if (lower in beforeOrder || called) i++ else break
        }
        val first = words.getOrNull(i)?.lowercase(Locale.ROOT) ?: return Order.NONE
        val next = words.getOrNull(i + 1)?.lowercase(Locale.ROOT)
        if (first == "let's" || (first == "let" && next == "us")) return Order.US
        val you = first == "don't" || first == "dont" || first == "never" || (first == "do" && next == "not") ||
            first in orderVerbs ||
            // a short prompt with no end mark: "Meditate", "Hold to skip"
            (words.size <= 4 && !sentenceEnd.containsMatchIn(source) && first !in notOrder && !first.endsWith("ing") &&
                first.all { it.isLetter() })
        if (!you) return Order.NONE
        return if (letsAnywhere.containsMatchIn(source.replace('’', '\'').lowercase(Locale.ROOT))) Order.US else Order.YOU
    }

    /** An infinitive at the end of a part of the sentence: before punctuation or at the very end. */
    private val infinitive = Regex("(?<![\\p{L}])(\\p{L}+?)(m[ae]k)(?=\\s*(?:[,.!?;:…\"'”’)»]|$))", RegexOption.IGNORE_CASE)
    /** Words ending like an infinitive that are things. */
    private val things = setOf("ekmek", "emek", "parmak", "ırmak", "çakmak", "kaymak", "tokmak", "damak", "yamak")
    private val vowels = "aıoueiöüâîû"

    /** In an order, the infinitives ending a part become the order: "Beklemek!" → "Bekle!", with "let's" "Bekleyelim!". */
    internal fun orders(source: String, translation: String): String {
        val order = order(source)
        if (order == Order.NONE) return translation
        return infinitive.replace(translation) { match ->
            val stem = match.groupValues[1]
            if (match.value.lowercase(turkish) in things) match.value
            else if (order == Order.YOU) stem
            else us(stem)
        }
    }

    /** "Let us" of a verb stem: "git" → "gidelim", "yap" → "yapalım", "bekle" → "bekleyelim". */
    private fun us(stem: String): String {
        val lower = stem.lowercase(turkish)
        // these few stems soften their last t before a vowel
        val base = if (lower in setOf("git", "et", "tat", "güt")) stem.dropLast(1) + (if (stem.last().isUpperCase()) "D" else "d") else stem
        val back = (lower.lastOrNull { it in vowels } ?: 'e') in "aıouâû"
        val suffix = (if (lower.last() in vowels) "y" else "") + if (back) "alım" else "elim"
        return base + if (stem.length > 1 && stem.none { it.isLowerCase() }) suffix.uppercase(turkish) else suffix
    }

    /** When the source ends in an exclamation, question or ellipsis and the translation in another end, the source's goes. */
    internal fun ending(source: String, translation: String): String {
        val (_, sourceEnd, sourceClosers) = splitEnd(source)
        if (!isExpressive(sourceEnd)) return translation
        val (body, end, closers) = splitEnd(translation)
        // with the end inside quotes in the source (He said "Run!") the quote may not be last in the translation
        if (sourceClosers.isEmpty() != closers.isEmpty()) return translation
        if (end == sourceEnd || !(end.isEmpty() || end == "." || isExpressive(end)) || body.none { it.isLetter() }) return translation
        return body + sourceEnd + closers
    }

    private fun isExpressive(end: String) = end.isNotEmpty() && ("!" in end || "?" in end || "…" in end || end == "...")

    /** Text = body + final punctuation (. ! ? …) + closing quotes and brackets. */
    private fun splitEnd(text: String): Triple<String, String, String> {
        val chars = text.trimEnd()
        var closerStart = chars.length
        while (closerStart > 0 && chars[closerStart - 1] in "\"'”’)]»") closerStart--
        var endStart = closerStart
        while (endStart > 0 && chars[endStart - 1] in ".!?…") endStart--
        return Triple(chars.substring(0, endStart), chars.substring(endStart, closerStart), chars.substring(closerStart))
    }

    /** Curly quotes in the source make curly quotes in the translation; otherwise straight ones. */
    internal fun quotes(source: String, translation: String): String {
        val curlyDouble = "“" in source || "”" in source
        val curlySingle = "’" in source || "‘" in source
        val out = StringBuilder()
        var previous: Char? = null
        for (c in translation) {
            val opening = previous == null || previous.isWhitespace() || previous in "([-–—"
            when {
                c in "“”„‟" && !curlyDouble -> out.append('"')
                c == '"' && curlyDouble -> out.append(if (opening) '“' else '”')
                c in "’‘" && !curlySingle -> out.append('\'')
                c == '\'' && curlySingle -> out.append(if (opening) '‘' else '’')
                else -> out.append(c)
            }
            previous = c
        }
        return out.toString()
    }

    private val senWords = setOf("sen", "seni", "sana", "senin", "sende", "senden", "seninle", "senle")
    private val sizWords = setOf("siz", "sizi", "size", "sizin", "sizde", "sizden", "sizinle", "sizler")

    /** Polite order → "sen" order; words that may also mean a plural or a courtesy are left out on purpose. */
    private val imperatives = listOf(
        "dikkat edin" to "dikkat et", "acele edin" to "acele et", "ateş edin" to "ateş et", "yardım edin" to "yardım et",
        "takip edin" to "takip et", "sessiz olun" to "sessiz ol", "hazır olun" to "hazır ol", "sakin olun" to "sakin ol",
        "bekleyin" to "bekle", "durun" to "dur", "gelin" to "gel", "koşun" to "koş", "gidin" to "git", "bakın" to "bak",
        "dinleyin" to "dinle", "saklanın" to "saklan", "kaçın" to "kaç", "savaşın" to "savaş", "dövüşün" to "dövüş",
        "durdurun" to "durdur", "çekilin" to "çekil", "eğilin" to "eğil", "atlayın" to "atla", "tutun" to "tut",
        "bırakın" to "bırak", "söyleyin" to "söyle", "gösterin" to "göster", "getirin" to "getir", "kalkın" to "kalk",
        "odaklanın" to "odaklan", "yaklaşın" to "yaklaş", "uzaklaşın" to "uzaklaş",
    ).map { (polite, informal) ->
        Regex("(?<!\\p{L})" + Regex.escape(polite) + "(?=\\s*[!.,?…]|\\s*$)", setOf(RegexOption.IGNORE_CASE)) to informal
    }

    /**
     * The sentence translations of one subtitle: when any of them says "sen" (seni, sana…), the known polite orders in
     * sentences without "siz" become "sen" orders. Nothing else is touched.
     */
    fun register(translations: List<String?>): List<String?> {
        if (translations.none { it != null && containsWord(it, senWords) }) return translations
        return translations.map { sentence -> if (sentence == null || containsWord(sentence, sizWords)) sentence else informal(sentence) }
    }

    private fun informal(sentence: String): String {
        var text = sentence
        for ((pattern, informal) in imperatives) {
            text = pattern.replace(text) { match ->
                if (match.value.first().isUpperCase()) informal.substring(0, 1).uppercase(turkish) + informal.substring(1) else informal
            }
        }
        return text
    }

    private fun containsWord(text: String, words: Set<String>) =
        text.lowercase(turkish).split(Regex("[^\\p{L}]+")).any { it in words }
}
