package com.efe.altyazitr

import kotlin.math.min

/** Where the Turkish stands. All heights are shares of the screen; `move` shifts it, for "fixed" it is the place itself (0 top, 1 bottom). */
data class Place(val kind: String, val move: Float = 0f) {
    /** The top edge of a text that is `tall`; nothing when it would cover the English. */
    fun top(english: Box?, ceiling: Float?, tall: Float): Float? {
        val most = (LOWEST - tall).coerceAtLeast(0f)
        val top = when (kind) {
            "fixed" -> return move.coerceIn(0f, 1f) * (1f - tall).coerceAtLeast(0f)
            "top" -> 0.06f
            "bottom" -> most
            "below" -> if (english == null) most + move.coerceAtMost(0f) else {
                val under = english.bottom + GAP + move
                if (under > most) return null
                under
            }
            else -> (if (english == null) 0.93f else min(english.y, ceiling ?: english.y) - GAP) - tall + move
        }
        return top.coerceIn(0f, most)
    }

    companion object {
        const val GAP = 0.013f
        const val LOWEST = 0.99f
        private val KINDS = setOf("below", "above", "fixed")

        /** The place kept on this device; the old "En üst" and "En alt" choices are fixed places now. */
        fun saved(kind: String, move: Float): Place = when (kind) {
            "top" -> Place("fixed", 0f)
            "bottom" -> Place("fixed", 1f)
            else -> Place(kind, move)
        }

        fun sent(kind: String, move: Double): Place? =
            if (kind !in KINDS) null else Place(kind, if (move.isNaN()) 0f else move.coerceIn(-1.0, 1.0).toFloat())
    }
}
