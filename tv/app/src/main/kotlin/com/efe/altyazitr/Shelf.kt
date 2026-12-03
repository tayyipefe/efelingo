package com.efe.altyazitr

import org.json.JSONArray
import java.util.Base64

/** A picture the laptop made, and where on the game it stands. */
data class Piece<T>(val picture: T, val box: Box)

/** Keeps the pictures that are shown now, so the laptop only has to name them the next time. */
class Shelf<T : Any>(private val decode: (ByteArray) -> T?) {
    private var kept = emptyMap<String, T>()

    /** What can be shown, and the names of the pictures that are not here. */
    @Synchronized
    fun take(pieces: JSONArray): Pair<List<Piece<T>>, List<String>> {
        val here = LinkedHashMap<String, T>()
        val shown = mutableListOf<Piece<T>>()
        val missing = mutableListOf<String>()
        for (n in 0 until pieces.length()) {
            if (shown.size + missing.size >= MOST) break
            val one = pieces.optJSONObject(n) ?: continue
            val name = one.optString("name")
            val box = box(one.optJSONArray("box")) ?: continue
            val data = one.optString("data")
            val picture = here[name] ?: kept[name] ?: if (data.isEmpty()) null.also { missing += name } else picture(data)
            if (picture == null) continue
            here[name] = picture
            shown += Piece(picture, box)
        }
        kept = here
        return shown to missing
    }

    private fun picture(data: String): T? = try {
        decode(Base64.getDecoder().decode(data))
    } catch (_: IllegalArgumentException) {
        null
    }

    companion object {
        const val MOST = 60

        fun box(values: JSONArray?): Box? {
            if (values == null || values.length() != 4) return null
            val v = List(4) { values.optDouble(it, 0.0).toFloat().coerceIn(0f, 1f) }
            return Box(v[0], v[1], v[2], v[3])
        }
    }
}
