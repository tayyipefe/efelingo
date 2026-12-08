// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import com.efe.altyazitr.Drill.Kind.CARD
import com.efe.altyazitr.Drill.Kind.LISTEN
import com.efe.altyazitr.Drill.Kind.MATCH
import org.junit.Assert.assertEquals
import org.junit.Test

/** The kinds of exercise take turns, as in a language course: cards, then listening, then matching. */
class DrillTest {
    @Test fun theKindsTakeTurns() =
        assertEquals(listOf(CARD, CARD, LISTEN, MATCH, CARD, CARD, LISTEN, MATCH),
            (0 until 8).map { Drill.kind(it, canSpeak = true, canMatch = true) })

    @Test fun withoutAnEnglishVoiceThereIsNoListening() =
        assertEquals(listOf(CARD, CARD, CARD, MATCH), (0 until 4).map { Drill.kind(it, canSpeak = false, canMatch = true) })

    @Test fun withTooFewWordsThereIsNoMatching() =
        assertEquals(listOf(CARD, CARD, LISTEN, CARD), (0 until 4).map { Drill.kind(it, canSpeak = true, canMatch = false) })
}
