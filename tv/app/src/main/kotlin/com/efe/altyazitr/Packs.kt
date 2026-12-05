package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject

private const val CANDIDATES = 12
private const val MARGIN = 0.05f     // a second line that fits nearly as well makes it a guess
private const val NAME_LIKE = 0.7f

private fun needed(length: Int) = if (length >= 24) 0.80f else if (length >= 14) 0.84f else 0.92f

/** Names, terms and texts of a game that are known before the game shows them. */
class GamePack(
    val game: String = "",
    val names: List<String> = emptyList(),
    val terms: Map<String, String> = emptyMap(),
    private val lines: List<Pair<String, String>> = emptyList(),
    private val patch: PatchTexts = PatchTexts(),
) {
    private val keys = lines.map { squeeze(it.first) }
    private val exact = HashMap<String, Int>().also { map -> keys.forEachIndexed { n, k -> if (k.isNotEmpty()) map.putIfAbsent(k, n) } }
    private val index = HashMap<String, MutableList<Int>>().also { map ->
        keys.forEachIndexed { n, k -> grams(k).forEach { map.getOrPut(it) { mutableListOf() } += n } }
    }
    val size get() = lines.size + patch.size

    private fun grams(key: String) = if (key.length < 3) emptySet() else (0..key.length - 3).map { key.substring(it, it + 3) }.toSet()

    fun find(english: String): String? {
        val (speaker, body) = splitSpeaker(english)
        val found = findBody(body) ?: patch.find(body) ?: return null
        return if (speaker == null) found else "${speaker}: $found"
    }

    private fun findBody(body: String): String? {
        val key = squeeze(body)
        if (key.isEmpty()) return null
        exact[key]?.let { return lines[it].second }
        val votes = HashMap<Int, Int>()
        for (gram in grams(key)) index[gram]?.forEach { votes[it] = (votes[it] ?: 0) + 1 }
        val best = votes.entries.sortedByDescending { it.value }.take(CANDIDATES)
            .map { similarity(key, keys[it.key]) to it.key }.sortedByDescending { it.first }
        val (score, number) = best.firstOrNull() ?: return null
        if (score < needed(key.length)) return null
        val second = best.getOrNull(1)
        if (second != null && score < 1f && score - second.first < MARGIN &&
            lines[second.second].second != lines[number].second) return null
        return lines[number].second
    }

    /** "CAI - Run" is "Cal: Run" when the game has a Cal. */
    fun fixSpeaker(text: String): String {
        val (speaker, body) = splitSpeaker(text)
        if (speaker == null) return text
        val name = names.map { similarity(it, speaker) to it }.filter { it.first >= NAME_LIKE || squeezeLook(it.second) == squeezeLook(speaker) }
            .maxByOrNull { it.first }?.second ?: return text
        if (name == speaker) return text
        return "$name: $body"
    }

    private fun squeezeLook(name: String) = squeeze(name).replace('i', 'l').replace('1', 'l').replace('0', 'o')

    operator fun plus(more: GamePack) = GamePack(
        game.ifEmpty { more.game }, (names + more.names).distinct(), terms + more.terms, more.lines + lines,
        if (patch.size > 0) patch else more.patch)

    fun with(patch: PatchTexts) = GamePack(game, names, terms, lines, patch)

    companion object {
        fun parse(text: String): GamePack {
            val data = JSONObject(text)
            val names = data.optJSONArray("names")
            val terms = data.optJSONObject("terms")
            val lines = data.optJSONArray("lines")
            return GamePack(
                data.optString("game"),
                (0 until (names?.length() ?: 0)).map { names!!.getString(it) },
                terms?.keys()?.asSequence()?.associateWith { terms.getString(it) } ?: emptyMap(),
                (0 until (lines?.length() ?: 0)).mapNotNull { n ->
                    lines!!.optJSONArray(n)?.takeIf { it.length() >= 2 }?.let { it.getString(0) to it.getString(1) }
                }.filter { it.first.isNotBlank() && it.second.isNotBlank() })
        }

        /** One game, or a list of them (the catalog that comes with the app); a broken one is left out. */
        fun parseAll(text: String): List<GamePack> {
            val trimmed = text.trimStart()
            if (!trimmed.startsWith("[")) return listOfNotNull(runCatching { parse(text) }.getOrNull())
            val list = runCatching { JSONArray(trimmed) }.getOrNull() ?: return emptyList()
            return (0 until list.length()).mapNotNull { n -> list.optJSONObject(n)?.let { runCatching { parse(it.toString()) }.getOrNull() } }
        }
    }
}
