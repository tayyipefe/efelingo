package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.Base64
import kotlin.math.abs
import kotlin.math.max

/**
 * Screens of one game translated before, kept on the phone: a screen seen again (the main menu, a map) gets its
 * Turkish at once, in the same places, before the reading has even begun. A screen is known by its small gray
 * picture ([cells], as ChangeWatch sees it); the longest unused one goes when there are [most].
 */
class ScreenMemory(private val file: File?, private val most: Int = MOST, private val clock: () -> Long = System::currentTimeMillis) {
    private class Seen(val print: ByteArray, var patches: List<Patch>, var used: Long)
    private val seen = ArrayList<Seen>()

    init { load() }

    val size: Int @Synchronized get() = seen.size

    @Synchronized fun find(cells: FloatArray): List<Patch>? {
        val print = print(cells)
        val hit = seen.firstOrNull { alike(it.print, print) } ?: return null
        hit.used = clock()
        return hit.patches
    }

    @Synchronized fun keep(cells: FloatArray, patches: List<Patch>) {
        if (patches.isEmpty()) return
        val print = print(cells)
        val old = seen.firstOrNull { alike(it.print, print) }
        if (old != null) {
            old.used = clock()
            if (old.patches == patches) return       // nothing new to write
            old.patches = patches
        } else {
            seen += Seen(print, patches, clock())
        }
        while (seen.size > most) seen.remove(seen.minBy { it.used })
        save()
    }

    @Synchronized fun clear() {
        seen.clear()
        runCatching { file?.delete() }
    }

    private fun load() {
        val file = file ?: return
        if (!file.exists()) return
        runCatching {
            file.forEachLine { line ->
                runCatching {
                    val o = JSONObject(line)
                    val patches = Patches.from(o.optJSONArray("t"))
                    if (patches.isNotEmpty()) seen += Seen(Base64.getDecoder().decode(o.getString("p")), patches, o.optLong("u"))
                }
            }
        }
        while (seen.size > most) seen.remove(seen.minBy { it.used })
    }

    private fun save() {
        val file = file ?: return
        runCatching {
            file.parentFile?.mkdirs()
            val text = seen.joinToString("") { s ->
                JSONObject().put("p", Base64.getEncoder().encodeToString(s.print)).put("t", Patches.toJson(s.patches)).put("u", s.used).toString() + "\n"
            }
            val fresh = File(file.path + ".new")
            fresh.writeText(text)
            if (!fresh.renameTo(file)) { file.delete(); fresh.renameTo(file) }
        }
    }

    companion object {
        const val MOST = 150

        fun print(cells: FloatArray) = ByteArray(cells.size) { cells[it].toInt().coerceIn(0, 255).toByte() }

        /** The same screen: hardly a place differs much, and on the whole they differ little. */
        fun alike(a: ByteArray, b: ByteArray): Boolean {
            if (a.size != b.size || a.isEmpty()) return false
            var far = 0
            var sum = 0L
            for (i in a.indices) {
                val d = abs((a[i].toInt() and 0xFF) - (b[i].toInt() and 0xFF))
                sum += d
                if (d > 14) far++
            }
            return far <= max(1, a.size / 50) && sum <= 5L * a.size
        }

        /** The file of one game ("" is Her oyun): a plain name whatever the game is called. */
        fun fileName(game: String): String = "screens-" + game.ifEmpty { "-" }.hashCode().toUInt().toString(16) + ".jsonl"
    }
}

/** The translations and screens the phone keeps, for the Okuma page: counted, and cleared on request. */
object MemoryFiles {
    data class Tally(val translations: Int, val screens: Int)

    private val CACHES = listOf("cache.jsonl", "cache-phone.jsonl")

    fun tally(dir: File): Tally = Tally(
        CACHES.sumOf { lines(File(dir, it)) },
        screenFiles(dir).sumOf { lines(it) },
    )

    fun clear(dir: File) {
        CACHES.forEach { runCatching { File(dir, it).delete() } }
        screenFiles(dir).forEach { runCatching { it.delete() } }
    }

    private fun screenFiles(dir: File): List<File> =
        File(dir, "screens").listFiles { f -> f.name.startsWith("screens-") && f.name.endsWith(".jsonl") }?.toList() ?: emptyList()

    private fun lines(file: File): Int {
        if (!file.isFile) return 0
        var count = 0
        runCatching { file.inputStream().buffered().use { input -> while (true) { val b = input.read(); if (b < 0) break; if (b == '\n'.code) count++ } } }
        return count
    }
}
