package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.nio.file.Files

/** The translation memory the phone keeps: counted for the Okuma page, cleared without touching anything else. */
class MemoryFilesTest {
    @Test fun theMemoryIsCountedAndClearedWithoutTouchingTheRest() {
        val dir = Files.createTempDirectory("memory").toFile().apply { deleteOnExit() }
        File(dir, "cache.jsonl").writeText("a\nb\n")
        File(dir, "cache-phone.jsonl").writeText("c\n")
        File(dir, "screens").mkdirs()
        File(dir, "screens/screens-1.jsonl").writeText("x\ny\nz\n")
        File(dir, "lessons.json").writeText("{}")
        File(dir, "adb").mkdirs()
        File(dir, "adb/key").writeText("k")
        assertEquals(MemoryFiles.Tally(3, 3), MemoryFiles.tally(dir))
        MemoryFiles.clear(dir)
        assertEquals(MemoryFiles.Tally(0, 0), MemoryFiles.tally(dir))
        assertTrue(File(dir, "lessons.json").exists())
        assertTrue(File(dir, "adb/key").exists())
    }

    @Test fun anEmptyPhoneHasNoMemory() =
        assertEquals(MemoryFiles.Tally(0, 0), MemoryFiles.tally(Files.createTempDirectory("memory").toFile()))
}
