// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

import java.text.Normalizer
import java.util.Locale

/**
 * A line that reading broke does not go to translation ("es aepressea arter Donnıas aeatIT"). Only the text is looked
 * at. Signs per word: a letter that only Turkish has (ı, ş, ğ) in an English line, odd letter case inside a word
 * ("aeatIT", "DööStet"), a digit between letters ("b1r") and a word without vowels ("flnd"). A line is broken when it
 * has at least three words, at least two broken ones, at least a third of its letters in broken words and fewer than
 * half common English words; Turkish letters alone are not enough (one more sign is needed), except two words in small
 * letters with Turkish letters. A line whose vowels are under a fifth of its letters ("Gtt rnnk flvd brrt") is broken
 * too. Short lines ("Yeah.", "What?"), shouting in capitals, names ("McDonald", "PlayStation"), interjections ("Hmm",
 * "Pfft", "Nnngh"), numbers and chat shortenings stay.
 */
object ReadPlausibility {
    internal enum class Signal(val text: String) {
        TURKISH("İngilizce satırda Türkçe harf"),
        DIGIT("sözcük içinde rakam"),
        MIXED_CASE("karışık büyük-küçük harf"),
        VOWELLESS("ünlüsüz sözcük"),
        LOW_VOWELS("ünlü oranı çok düşük"),
    }

    /** Why the line counts as broken (Turkish, for the log); null when it is fine. */
    fun reason(text: String): String? {
        val words = words(text)
        if (words.size < 3) return null
        if (looksTurkish(text)) return null
        var letters = 0
        var bad = 0
        var badWords = 0
        var known = 0
        var judgedLetters = 0
        var judgedVowels = 0
        var turkishLower = 0
        val reasons = mutableListOf<Signal>()
        for (word in words) {
            val wordLetters = word.filter { it.isLetter() }
            letters += wordLetters.length
            if (isKnown(word)) {
                known++
                continue
            }
            signal(word)?.let { signal ->
                bad += wordLetters.length
                badWords++
                if (signal !in reasons) reasons.add(signal)
                if (signal == Signal.TURKISH && wordLetters.first().isLowerCase()) turkishLower++
            }
            // the vowel share: only Latin words that are not in capitals and not made of interjection letters
            if (wordLetters.all(::isLatin) && !wordLetters.all { it.isUpperCase() } &&
                !wordLetters.lowercase().all { it in GRUNT_LETTERS }) {
                judgedLetters += wordLetters.length
                judgedVowels += wordLetters.count { it in VOWELS }
            }
        }
        // two words in small letters with Turkish letters: an English line read as Turkish ("to tlıeşr falır.m friend"),
        // even among known words. A Turkish name with a capital does not count.
        if (turkishLower >= 2) return Signal.TURKISH.text
        if (known * 2 >= words.size) return null
        if (judgedLetters >= 12 && judgedVowels * 5 < judgedLetters) return Signal.LOW_VOWELS.text
        if (badWords < 2 || bad * 3 < letters || reasons.none { it != Signal.TURKISH }) return null
        return reasons.joinToString(", ") { it.text }
    }

    /** The word's sign of breakage (null: fine, or not in Latin letters). */
    internal fun signal(word: String): Signal? {
        val stem = word.takeWhile { it != '\'' && it != '’' }
        val letters = stem.filter { it.isLetter() }
        if (letters.isEmpty() || !letters.all(::isLatin)) return null
        if (word.any { it in TURKISH_ONLY }) return Signal.TURKISH
        if (stem.any { it.isLowerCase() } && digitInside(stem)) return Signal.DIGIT
        if (stem.split('-').any { part -> oddCase(part.filter { it.isLetter() }) }) return Signal.MIXED_CASE
        val lower = letters.lowercase()
        if (letters.length >= 3 && !letters.all { it.isUpperCase() } && letters.none { it in VOWELS } &&
            collapsed(lower) !in INTERJECTIONS && !lower.all { it in GRUNT_LETTERS }) return Signal.VOWELLESS
        return null
    }

    /** The line's words: runs of letters and digits; an apostrophe or dash inside does not split ("don't", "Sh-sh-shut"). */
    internal fun words(text: String): List<String> {
        val result = mutableListOf<String>()
        val current = StringBuilder()
        for (i in text.indices) {
            val c = text[i]
            if (c.isLetterOrDigit()) {
                current.append(c)
            } else if ((c == '\'' || c == '’' || c == '-') && current.isNotEmpty() && i + 1 < text.length && text[i + 1].isLetterOrDigit()) {
                current.append(c)
            } else if (current.isNotEmpty()) {
                result.add(current.toString())
                current.clear()
            }
        }
        if (current.isNotEmpty()) result.add(current.toString())
        return result.filter { word -> word.any { it.isLetter() } }
    }

    /**
     * The line is surely Turkish: a Turkish letter and a known Turkish word (letters folded, "şimdi" → "simdi"). An
     * English line with a Turkish name ("Atatürk said...") is not.
     */
    internal fun looksTurkish(text: String): Boolean {
        if (text.none { it in TURKISH_LETTERS }) return false
        return fold(text).any { it in TURKISH_WORDS }
    }

    private fun fold(text: String): List<String> {
        val lower = text.lowercase(Locale.ROOT).replace("ı", "i")
        val plain = Normalizer.normalize(lower, Normalizer.Form.NFD).replace(Regex("\\p{M}+"), "")
        return plain.split(Regex("[^\\p{L}\\p{N}]+")).filter { it.isNotEmpty() }
    }

    private fun isKnown(word: String): Boolean {
        val key = word.lowercase().replace('’', '\'')
        return key in COMMON || key in CHAT
    }

    /** A letter of the Latin alphabet (ASCII or U+00C0–U+024F); words of other scripts are not judged. */
    private fun isLatin(c: Char): Boolean = c.code < 0x80 || c.code in 0xC0..0x24F

    /** "b1r", "h3p": a digit between letters of a word in small letters. "PS5", "M4A1", "2nd", "100m" are fine. */
    private fun digitInside(stem: String): Boolean {
        var i = 1
        while (i < stem.length) {
            if (stem[i].isDigit() && stem[i - 1].isLetter()) {
                var end = i
                while (end < stem.length && stem[end].isDigit()) end++
                if (end < stem.length && stem[end].isLetter()) return true
                i = end
            } else {
                i++
            }
        }
        return false
    }

    /**
     * Odd letter case. An ASCII word only when it starts with at least three small letters and has a capital later
     * ("aeatIT"); "McDonald", "PlayStation", "iPhone", "eBay", "WebRTC" are usual. In a word with other letters, every
     * capital but the first ("DööStet"); all capitals is usual.
     */
    private fun oddCase(letters: String): Boolean {
        if (letters.length < 2 || letters.all { it.isUpperCase() } || letters.drop(1).all { it.isLowerCase() }) return false
        if (letters.all { it.code < 0x80 }) return letters.takeWhile { it.isLowerCase() }.length > 2
        return true
    }

    private fun collapsed(text: String): String {
        val result = StringBuilder()
        for (c in text) if (result.isEmpty() || result.last() != c) result.append(c)
        return result.toString()
    }

    private val VOWELS = "aeiouyäöüıàáâãåæèéêëìíîïòóôõøùúûýÿAEIOUYÄÖÜİÀÁÂÃÅÆÈÉÊËÌÍÎÏÒÓÔÕØÙÚÛÝ".toSet()
    private val TURKISH_ONLY = setOf('ı', 'İ', 'ş', 'Ş', 'ğ', 'Ğ')
    private val TURKISH_LETTERS = setOf('ğ', 'Ğ', 'ş', 'Ş', 'ı', 'İ', 'ü', 'Ü', 'ö', 'Ö', 'ç', 'Ç')
    /** Words of Turkish speech and of the PS5's Turkish screens that English does not have (folded letters). */
    private val TURKISH_WORDS = setOf(
        "daha", "sonra", "simdi", "degil", "haydi", "tamam", "evet", "hayir", "devam", "iptal", "giris", "guncelle",
        "guncellemesi", "yazilimi", "kurulum", "sirasinda", "sisteminizi", "sistemindeki", "kapatmayin", "baglanti",
        "baglantinizi", "uzaktan", "oynama", "dosyasi", "gostergesi", "kablosunu", "bir", "canli", "yayin",
        "efendim", "yardimci", "olabilir", "miyim", "misin", "musun", "nasil", "neden", "burada", "tesekkurler", "merhaba",
        "gibi", "kadar", "belki", "hemen", "benim", "senin",
    )
    /** Interjections without vowels (repeats count as one letter). */
    private val INTERJECTIONS = setOf("hm", "m", "sh", "br", "gr", "pst", "pft", "tsk", "hrm", "z", "pht")
    /** A word without vowels made only of these letters is a grunt or an interjection ("Nnngh", "Hnnng", "Grrr", "Pfft"). */
    private val GRUNT_LETTERS = "hmngrszpfbt".toSet()

    /** Chat and slang shortenings (words even without vowels). */
    internal val CHAT = setOf(
        "thx", "pls", "plz", "omg", "lol", "lmao", "brb", "ttyl", "idk", "wtf", "smh", "tbh", "btw", "ppl", "msg", "txt",
        "bro", "ya", "u", "ur", "r", "k", "kk", "nvm", "rn", "wyd", "hmu", "gtg", "ty", "np", "yo", "sry", "tho", "cuz",
        "gonna", "wanna", "gotta", "dunno", "ain't", "y'all", "c'mon", "nah", "yep", "nope", "dude", "mr", "mrs", "ms", "dr",
    )

    /** The most common English words (mostly spoken). A line that is half these is not broken. */
    internal val COMMON = setOf(
        "a", "about", "above", "after", "again", "against", "all", "almost", "alone", "along", "already", "also", "always",
        "am", "an", "and", "another", "any", "anyone", "anything", "are", "around", "as", "ask", "at", "away", "back", "bad",
        "be", "because", "been", "before", "behind", "being", "believe", "best", "better", "between", "big", "both", "boy",
        "bring", "but", "buy", "by", "call", "came", "can", "can't", "car", "check", "come", "cops", "could", "couldn't",
        "dad", "day", "dead", "did", "didn't", "die", "do", "does", "doesn't", "dog", "don't", "done", "door", "down",
        "drive", "each", "else", "end", "enough", "even", "ever", "every", "everyone", "everything", "eye", "face", "fact",
        "far", "feel", "few", "find", "fine", "first", "for", "found", "friend", "from", "fuck", "fucking", "get", "gets",
        "girl", "give", "go", "god", "going", "gone", "good", "got", "great", "guy", "guys", "had", "has", "hate", "have",
        "haven't", "he", "he's", "head", "hear", "hell", "help", "her", "here", "hey", "him", "his", "hold", "home", "hope",
        "house", "how", "i", "i'd", "i'll", "i'm", "i've", "if", "in", "inside", "into", "is", "isn't", "it", "it's", "job",
        "just", "keep", "kill", "kind", "know", "last", "leave", "left", "let", "let's", "life", "like", "listen", "little",
        "long", "look", "lot", "love", "made", "make", "man", "many", "may", "me", "mean", "men", "might", "mind", "miss",
        "mom", "money", "more", "most", "move", "much", "must", "my", "name", "need", "never", "new", "next", "nice",
        "night", "no", "not", "nothing", "now", "of", "off", "oh", "ok", "okay", "old", "on", "once", "one", "only", "or",
        "other", "our", "out", "over", "own", "people", "place", "play", "please", "police", "put", "real", "really",
        "right", "run", "said", "same", "saw", "say", "see", "seen", "she", "shit", "should", "show", "shut", "since", "so",
        "some", "someone", "something", "sorry", "still", "stop", "sure", "take", "talk", "tell", "than", "thank", "thanks",
        "that", "that's", "the", "their", "them", "then", "there", "there's", "these", "they", "they're", "thing", "think",
        "this", "those", "though", "thought", "through", "time", "to", "today", "together", "told", "tonight", "too", "took",
        "town", "try", "trying", "two", "up", "us", "use", "very", "wait", "want", "wanted", "was", "wasn't", "watch",
        "way", "we", "we're", "well", "went", "were", "what", "what's", "when", "where", "which", "while", "who", "why",
        "will", "with", "without", "won't", "work", "world", "would", "wouldn't", "yeah", "yes", "yet", "you", "you're",
        "your", "yourself",
    )
}
