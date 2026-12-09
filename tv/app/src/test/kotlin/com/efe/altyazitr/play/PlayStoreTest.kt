package com.efe.altyazitr.play

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class PlayStoreTest {
    @get:Rule val folder = TemporaryFolder()
    private val tmp: File get() = File(folder.root, "play.json")
    private val id = byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8)

    @Test
    fun describeSaysOnlyWhetherSaved() {
        assertEquals("PSN: yok · PS5: yok", PlayStore(tmp).describe())
        val store = PlayStore(tmp).apply { accountId = id }
        assertEquals("PSN: kayıtlı · PS5: yok", store.describe())
    }

    @Test
    fun accountIdSurvivesReload() {
        PlayStore(tmp).accountId = id
        assertArrayEquals(id, PlayStore(tmp).accountId)
    }

    @Test
    fun damagedFileReadsAsEmpty() {
        tmp.writeText("{bad")
        assertNull(PlayStore(tmp).accountId)
    }

    @Test
    fun forgetDropsTheAccount() {
        val store = PlayStore(tmp).apply { accountId = id }
        store.forget()
        assertNull(store.accountId)
        assertNull(PlayStore(tmp).accountId)
    }
}
