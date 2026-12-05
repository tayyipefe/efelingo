package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test

/** The notebook's lower right corner says which build this is. */
class AppVersionTest {
    @Test fun theVersionIsWrittenOut() = assertEquals("Sürüm 1.1", AppVersion.label("1.1"))
    @Test fun noVersionWritesNothing() {
        assertEquals("", AppVersion.label(null))
        assertEquals("", AppVersion.label("  "))
    }
    @Test fun spacesAroundAreDropped() = assertEquals("Sürüm 1.1", AppVersion.label(" 1.1 "))
}
