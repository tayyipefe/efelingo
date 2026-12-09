// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class ConsolesTest {
    @get:Rule val folder = TemporaryFolder()

    private fun console(
        host: String = "192.168.1.50",
        name: String = "PS5-123",
        hostId: String = "AABB",
        registKey: ByteArray = "0123abcd".toByteArray() + ByteArray(8),
        ps5: Boolean = true,
    ) = RegisteredConsole(host, name, hostId, registKey, ByteArray(16) { 7 }, ps5)

    private fun outcome(code: Int, reason: Int = 0, errors: String? = null) =
        NativeOutcome().apply { this.code = code; this.reason = reason; this.errors = errors }

    @Test
    fun discoveryLineCarriesHostIdAndKind() {
        val ps5 = Consoles.parse("192.168.1.20\tPS5-123\t1\tPPSA12345\tGTA VI\t1c98c1aabbcc\t5\t08050001")!!
        assertEquals(ConsoleInfo("192.168.1.20", "PS5-123", "1C98C1AABBCC", awake = true, ps5 = true), ps5)
        val ps4 = Consoles.parse("192.168.1.30\tPS4-123\t1\t\t\taabbccddeeff\t4\t07020001")!!
        assertFalse(ps4.ps5)
        val asleep = Consoles.parse("192.168.1.20\tPS5-123\t0\t\t\t")!!
        assertEquals("", asleep.hostId)
        assertFalse(asleep.awake)
        assertTrue(Consoles.parse("192.168.1.20\tPS5-123\t1")!!.ps5)
        assertNull(Consoles.parse("192.168.1.20"))
    }

    @Test
    fun hostIdIsNormalized() {
        assertEquals("1C98C1AABBCC", Consoles.hostId("1c:98:c1:aa:bb:cc"))
        assertEquals("", Consoles.hostId("000000000000"))
        assertEquals("", Consoles.hostId(null))
        assertEquals("1C98C1AABBCC", Consoles.hostIdFromMac(byteArrayOf(0x1C, 0x98.toByte(), 0xC1.toByte(), 0xAA.toByte(), 0xBB.toByte(), 0xCC.toByte())))
        assertEquals("", Consoles.hostIdFromMac(ByteArray(6)))
    }

    @Test
    fun movedConsoleIsFoundByHostId() {
        val saved = console(host = "192.168.1.50", hostId = "AABB")
        val seen = listOf(ConsoleInfo("192.168.1.77", "PS5-123", "AABB", awake = false, ps5 = true))
        assertEquals("192.168.1.77", Consoles.find(saved, seen)?.host)
    }

    /** Another PS5 at the saved address is not ours; a PS4 with our address is not either. */
    @Test
    fun otherConsoleAtSavedAddressIsNotTheRegisteredOne() {
        val saved = console(host = "192.168.1.50", hostId = "AABB")
        assertNull(Consoles.find(saved, listOf(ConsoleInfo("192.168.1.50", "PS5-123", "CCDD", awake = true, ps5 = true))))
        assertNull(Consoles.find(saved, listOf(ConsoleInfo("192.168.1.50", "PS4", "", awake = true, ps5 = false))))
    }

    /** A record without host ID: the saved address, else the only console with the same name; two same names: none. */
    @Test
    fun recordWithoutHostIdIsFoundByAddressThenName() {
        val saved = console(host = "192.168.1.50", name = "PS5-A", hostId = "")
        val atAddress = ConsoleInfo("192.168.1.50", "PS5-A", "AABB", awake = true, ps5 = true)
        assertEquals(atAddress, Consoles.find(saved, listOf(atAddress)))
        val moved = ConsoleInfo("192.168.1.60", "ps5-a ", "AABB", awake = true, ps5 = true)
        assertEquals(moved, Consoles.find(saved, listOf(moved)))
        val twin = ConsoleInfo("192.168.1.61", "PS5-A", "CCDD", awake = true, ps5 = true)
        assertNull(Consoles.find(saved, listOf(moved, twin)))
    }

    @Test
    fun toStringHidesKeys() {
        val c = console(registKey = "0123456789abcdef".toByteArray())
        assertFalse(c.toString().contains("0123456789abcdef"))
        assertFalse(c.toString().contains("3031323334"))          // nor as hex
        assertTrue(c.toString().contains("PS5-123"))
    }

    @Test
    fun pinMustBeEightDigits() {
        assertEquals(12345678, Consoles.pin("1234 5678"))
        assertEquals(1234567, Consoles.pin("0123-4567"))
        assertNull(Consoles.pin("123"))
        assertNull(Consoles.pin("1234567a"))
        assertNull(Consoles.pin("123456789"))
    }

    @Test
    fun consoleSurvivesStoreReload() {
        val file = File(folder.root, "play.json")
        val saved = console()
        PlayStore(file).console = saved
        val back = PlayStore(file).console!!
        assertEquals(saved.host, back.host)
        assertEquals(saved.name, back.name)
        assertEquals(saved.hostId, back.hostId)
        assertArrayEquals(saved.registKey, back.registKey)
        assertArrayEquals(saved.morning, back.morning)
        assertTrue(back.ps5)
        assertEquals("PSN: yok · PS5: kayıtlı", PlayStore(file).describe())
        assertNull(RegisteredConsole.fromJson(org.json.JSONObject("{}")))
    }

    @Test
    fun aMovedConsoleKeepsItsKeys() {
        val moved = console().at("10.0.0.5")
        assertEquals("10.0.0.5", moved.host)
        assertEquals("AABB", moved.hostId)
        assertArrayEquals(console().registKey, moved.registKey)
    }

    /** The wake credential is the regist key's hex text up to its first zero byte. */
    @Test
    fun wakeCredentialComesFromTheRegistKey() {
        assertEquals(0x0123abcdL, console().wakeCredential)
        assertNull(console(registKey = "not hex".toByteArray()).wakeCredential)
    }

    @Test
    fun failuresAreToldInTurkish() {
        assertEquals(RegistrationFailure.WRONG_PIN, Consoles.failure(outcome(1, reason = 0x80108b09.toInt())))
        assertEquals(RegistrationFailure.OTHER, Consoles.failure(outcome(1, reason = 0x80108b10.toInt())))
        assertEquals(RegistrationFailure.NOT_FOUND, Consoles.failure(outcome(1, errors = "Regist search failed")))
        assertEquals(RegistrationFailure.NOT_FOUND, Consoles.failure(outcome(2)))
        // the PS5 answered the search but refused: its pairing screen is closed, a new code is needed
        assertEquals(RegistrationFailure.WRONG_PIN, Consoles.failure(outcome(1, errors = "Failed to receive search response\nConnection refused")))
        assertEquals(RegistrationFailure.OTHER, Consoles.failure(outcome(-1)))
        assertEquals("Kod kabul edilmedi. PS5'te yeni kod al ve tekrar yaz.", RegistrationFailure.WRONG_PIN.turkish)
    }

    /** An unanswered search is tried three times; a refusal is not repeated (the PS5 rejects a second try anyway). */
    @Test
    fun onlyAnUnansweredSearchIsRetried() {
        var tries = 0
        val unanswered = Consoles.registerWith("192.168.1.50", true, pause = {}) { tries++; outcome(1, errors = "Regist search failed") }
        assertEquals(3, tries)
        assertEquals(RegistrationFailure.NOT_FOUND, (unanswered.exceptionOrNull() as RegistrationException).failure)

        tries = 0
        Consoles.registerWith("192.168.1.50", true, pause = {}) { tries++; outcome(1, reason = 0x80108b09.toInt()) }
        assertEquals(1, tries)

        val ok = Consoles.registerWith("192.168.1.50", true, pause = {}) {
            NativeOutcome().apply {
                code = 0; nickname = "PS5-123"; registKey = "0123abcd".toByteArray(); morning = ByteArray(16)
                serverMac = byteArrayOf(0x1C, 0x98.toByte(), 0xC1.toByte(), 0xAA.toByte(), 0xBB.toByte(), 0xCC.toByte())
            }
        }.getOrThrow()
        assertEquals("PS5-123", ok.name)
        assertEquals("1C98C1AABBCC", ok.hostId)
        assertEquals("192.168.1.50", ok.host)
    }
}
