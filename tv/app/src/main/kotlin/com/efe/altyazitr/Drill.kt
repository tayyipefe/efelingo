// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

/** Which exercise comes next in "Sına": two cards, then listening, then matching, over and over. */
object Drill {
    enum class Kind { CARD, LISTEN, MATCH }

    /** [n] counts the exercises of this sitting; a kind the phone cannot do now becomes a card. */
    fun kind(n: Int, canSpeak: Boolean, canMatch: Boolean): Kind = when (n % 4) {
        2 -> if (canSpeak) Kind.LISTEN else Kind.CARD
        3 -> if (canMatch) Kind.MATCH else Kind.CARD
        else -> Kind.CARD
    }
}
