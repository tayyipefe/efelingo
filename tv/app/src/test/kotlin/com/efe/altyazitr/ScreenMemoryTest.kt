package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.File

/** A screen translated once comes back at once, in the same places, also after the next start. */
class ScreenMemoryTest {
    private val menu = listOf(Patch("Devam et", Box(0.1f, 0.2f, 0.2f, 0.05f), 0, top = listOf(1, 2), bottom = listOf(3, 4), ink = -1, lineHeight = 0.05f))
    private val other = listOf(Patch("Seçenekler", Box(0.1f, 0.3f, 0.2f, 0.05f), 0))
    private fun picture(seed: Int) = FloatArray(1024) { ((it * 37 + seed * 101) % 255).toFloat() }
    private var time = 0L
    private fun memory(file: File? = null, most: Int = 150) = ScreenMemory(file, most) { ++time }

    @Test fun aKnownScreenComesBackAtOnce() {
        val memory = memory()
        memory.keep(picture(1), menu)
        assertEquals(menu, memory.find(picture(1)))
    }

    @Test fun aLittleNoiseIsStillTheSameScreen() {
        val memory = memory()
        memory.keep(picture(1), menu)
        val noisy = picture(1).also { for (i in it.indices step 7) it[i] = (it[i] + 3f).coerceAtMost(255f) }
        assertEquals(menu, memory.find(noisy))
    }

    @Test fun anotherScreenIsNotMistaken() {
        val memory = memory()
        memory.keep(picture(1), menu)
        assertNull(memory.find(picture(2)))
    }

    @Test fun aFewChangedPlacesMakeAnotherScreen() {
        val memory = memory()
        memory.keep(picture(1), menu)
        val changed = picture(1).also { for (i in 0 until 60) it[i * 17] = (it[i * 17] + 80f) % 255f }
        assertNull(memory.find(changed))
    }

    @Test fun theMemoryStaysBetweenTwoStarts() {
        val file = File.createTempFile("screens", ".jsonl").apply { delete(); deleteOnExit() }
        memory(file).keep(picture(1), menu)
        assertEquals(menu, memory(file).find(picture(1)))
    }

    @Test fun theSameScreenAgainIsReplaced() {
        val memory = memory()
        memory.keep(picture(1), menu)
        memory.keep(picture(1), other)
        assertEquals(1, memory.size)
        assertEquals(other, memory.find(picture(1)))
    }

    @Test fun theLongestUnusedScreenGoesFirst() {
        val memory = memory(most = 2)
        memory.keep(picture(1), menu)
        memory.keep(picture(2), other)
        memory.find(picture(1))
        memory.keep(picture(3), other)
        assertNotNull(memory.find(picture(1)))
        assertNull(memory.find(picture(2)))
    }

    @Test fun aScreenWithoutTextsIsNotKept() {
        val memory = memory()
        memory.keep(picture(1), emptyList())
        assertEquals(0, memory.size)
    }

    @Test fun clearingForgetsEverything() {
        val file = File.createTempFile("screens", ".jsonl").apply { delete(); deleteOnExit() }
        memory(file).keep(picture(1), menu)
        memory(file).clear()
        assertNull(memory(file).find(picture(1)))
    }

    @Test fun eachGameHasItsOwnPlainFileName() {
        assertEquals(ScreenMemory.fileName("God of War Ragnarök"), ScreenMemory.fileName("God of War Ragnarök"))
        assert(ScreenMemory.fileName("A/B:C").matches(Regex("screens-[0-9a-f]+\\.jsonl")))
        assert(ScreenMemory.fileName("") != ScreenMemory.fileName("Alan Wake 2"))
    }
}
