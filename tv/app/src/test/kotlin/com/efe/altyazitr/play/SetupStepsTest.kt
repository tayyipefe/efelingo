package com.efe.altyazitr.play

import org.junit.Assert.assertEquals
import org.junit.Test

/** The first run asks for three things, one after the other. */
class SetupStepsTest {
    @Test
    fun setupAsksInOrder() {
        assertEquals(1, SetupSteps.next(accountSaved = false, consoleSaved = false, tvSet = false))
        assertEquals(2, SetupSteps.next(accountSaved = true, consoleSaved = false, tvSet = true))
        assertEquals(3, SetupSteps.next(accountSaved = true, consoleSaved = true, tvSet = false))
        assertEquals(0, SetupSteps.next(accountSaved = true, consoleSaved = true, tvSet = true))
    }
}
