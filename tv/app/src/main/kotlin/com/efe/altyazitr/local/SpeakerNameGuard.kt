// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import java.util.Locale
import java.util.concurrent.ConcurrentHashMap

/**
 * Names learned from speaker labels ("PRICE: …") and kept untranslated inside sentences, so that "Price, get down!"
 * does not become "Fiyat, yere yat!". A name is kept where it starts with a capital and stands as a whole word.
 */
class SpeakerNameGuard {
    private val kept = ConcurrentHashMap.newKeySet<String>()

    /** The names to keep, written as a sentence would write them (label "PRICE" → "Price"). */
    val protected: Set<String> get() = kept.toSet()

    /** Learns the name of a label ("CAPTAIN PRICE" → "Price"). */
    fun learn(name: String) {
        kept.addAll(protectable(name))
    }

    companion object {
        /** Roles and kinds: no names even in a label, not kept inside sentences ("SOLDIER:", "OLD MAN:"). */
        val NOT_NAMES: Set<String> = setOf(
            "soldier", "soldiers", "guard", "guards", "man", "men", "woman", "women", "boy", "girl", "kid", "child",
            "radio", "pilot", "copilot", "officer", "enemy", "enemies", "narrator", "voice", "announcer", "intercom",
            "speaker", "operator", "driver", "gunner", "sniper", "medic", "civilian", "hostage", "prisoner", "militia",
            "mercenary", "merc", "terrorist", "agent", "commander", "captain", "sergeant", "sgt", "lieutenant", "lt",
            "general", "colonel", "major", "corporal", "private", "admiral", "chief", "doctor", "dr", "mr", "mrs", "ms",
            "sir", "old", "young", "little", "big", "unknown", "stranger", "someone", "everyone", "all", "both", "team",
            "squad", "leader", "hq", "command", "control", "player", "you", "the", "a", "an", "of", "and", "friendly",
            "hostile", "female", "male", "tv", "news", "reporter", "crowd", "villager", "worker", "scientist", "nurse",
            "cop", "police",
            // a coloured name read wrongly ("It: Oh, fuck.") is a pronoun or a common word, not a name
            "it", "it's", "its", "he", "she", "we", "they", "him", "her", "his", "us", "them", "me", "my", "our", "your",
            "this", "that", "these", "those", "there", "here", "what", "who", "why", "how", "when", "where", "yes", "yeah",
            "no", "not", "oh", "hey", "ok", "okay", "so", "go", "do", "is", "are", "was", "be", "in", "on", "at", "to",
            "up", "or", "if", "but", "now", "then", "well", "just", "with", "for", "from", "get", "got", "let's",
        )

        /**
         * The words of a label to keep: two letters or more, only letters, apostrophes and dashes, no role. An all-capitals
         * word is expected in sentence case ("PRICE" → "Price"); a word starting in small letters is not taken.
         */
        fun protectable(name: String): List<String> = name.split(' ').filter { it.isNotEmpty() }.mapNotNull { word ->
            if (word.count { it.isLetter() } < 2 || !word.all { it.isLetter() || it == '\'' || it == '’' || it == '-' } ||
                !word[0].isUpperCase() || word.lowercase(Locale.ROOT) in NOT_NAMES) null
            else if (word.any { it.isLowerCase() }) word
            else word.substring(0, 1) + word.substring(1).lowercase(Locale.ROOT)
        }

        /** Those of [names] that stand in [text] as whole words, sorted. [exact]: only with the same capitals. */
        fun occurring(names: Collection<String>, text: String, exact: Boolean): List<String> {
            fun boundary(index: Int) = index < 0 || index >= text.length || !text[index].isLetterOrDigit()
            return names.filter { name ->
                var start = 0
                var found = false
                while (start <= text.length - name.length) {
                    val index = text.indexOf(name, start, ignoreCase = !exact)
                    if (index < 0) break
                    if (boundary(index - 1) && boundary(index + name.length)) { found = true; break }
                    start = index + 1
                }
                found
            }.sorted()
        }
    }
}
