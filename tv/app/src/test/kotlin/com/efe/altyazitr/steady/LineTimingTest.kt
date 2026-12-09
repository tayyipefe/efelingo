package com.efe.altyazitr.steady

import org.junit.Assert.assertEquals
import org.junit.Test

class LineTimingTest {
    @Test fun nothingIsShownBeforeTheFirstLine() = assertEquals("", LineTiming().text())

    @Test fun theLastLineAndTheAverage() {
        val timing = LineTiming()
        timing.add(600)
        timing.add(420)
        assertEquals("Son satır: 420 ms, ortalama 510 ms", timing.text())
    }

    @Test fun theAverageIsOfTheLastTwenty() {
        val timing = LineTiming()
        timing.add(5000)
        repeat(20) { timing.add(100) }
        assertEquals("Son satır: 100 ms, ortalama 100 ms", timing.text())
    }
}
