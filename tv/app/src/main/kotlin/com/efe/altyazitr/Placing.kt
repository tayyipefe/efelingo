package com.efe.altyazitr

import org.json.JSONObject
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** The Görünüm page: the Turkish is dragged on a drawn television and stands there over the game. */
object Placing {
    const val SMALLEST = 60
    const val LARGEST = 180
    /** Where a game's English subtitle usually stands, for the drawn television. */
    val SAMPLE_ENGLISH = Box(0.2f, 0.78f, 0.6f, 0.05f)
    const val SAMPLE_TURKISH = "CAL: İçimde bu konuda kötü bir his var. Yanımdan ayrılma."
    const val SAMPLE_ENGLISH_TEXT = "CAL - I have a bad feeling about this. Stay close to me."

    /**
     * The place of a Turkish text `tall` high whose top was left at [top] (shares of the screen). Following, it keeps
     * that distance under or over the English, never on it and never off the screen; fixed, it stays there.
     */
    fun dragged(follow: Boolean, top: Float, tall: Float, english: Box): Place {
        if (!follow) return Place("fixed", (top / (1f - tall).coerceAtLeast(0.01f)).coerceIn(0f, 1f))
        return if (top + tall / 2 < english.centerY) {
            val usual = english.y - Place.GAP - tall
            Place("above", (top - usual).coerceIn(min(0f, -usual), 0f))
        } else {
            val usual = english.bottom + Place.GAP
            Place("below", (top - usual).coerceIn(0f, max(0f, Place.LOWEST - tall - usual)))
        }
    }

    /**
     * An arrow key moved the Turkish from [place] (its top at [top]) by [by]. Following, one more press where it can
     * go no further toward the English carries it to the English's other side.
     */
    fun nudged(place: Place, follow: Boolean, top: Float, tall: Float, by: Float, english: Box): Place {
        val next = dragged(follow, top + by, tall, english)
        if (!follow || next != place) return next
        return when {
            place.kind == "below" && by < 0 && place.move == 0f -> Place("above", 0f)
            place.kind == "above" && by > 0 && place.move == 0f -> Place("below", 0f)
            else -> next
        }
    }

    fun sized(size: Int) = ((size / 10f).roundToInt() * 10).coerceIn(SMALLEST, LARGEST)

    fun sizeName(size: Int) = when {
        size < 90 -> "küçük"
        size < 115 -> "orta"
        size < 140 -> "büyük"
        else -> "çok büyük"
    }

    fun label(kind: String, size: Int): String {
        val where = if (kind == "below" || kind == "above") "İngilizceyi takip eder" else "Sabit yerde"
        return "$where, ${sizeName(size)}"
    }
}

/** How the sender wants the Turkish to look on the television; what it leaves out, the television's own settings decide. */
data class Look(
    val size: Int? = null, val style: String? = null, val english: Boolean? = null,
    val text: String? = null, val name: String? = null, val box: String? = null,
) {
    fun into(body: JSONObject): JSONObject = body.apply {
        size?.let { put("size", it) }
        style?.let { put("style", it) }
        english?.let { put("withEnglish", it) }
        text?.let { put("textColor", it) }
        name?.let { put("nameColor", it) }
        box?.let { put("boxColor", it) }
    }

    companion object {
        private val STYLES = setOf("soft", "paper")

        fun from(body: JSONObject) = Look(
            body.optInt("size", 0).takeIf { it in Placing.SMALLEST..Placing.LARGEST },
            body.optString("style").takeIf { it in STYLES },
            if (body.has("withEnglish")) body.optBoolean("withEnglish") else null,
            body.optString("textColor").takeIf { TalkColors.isText(it) },
            body.optString("nameColor").takeIf { TalkColors.isName(it) },
            body.optString("boxColor").takeIf { TalkColors.isBox(it) },
        )
    }
}
