// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The PSN account ID as 12 base64 characters (the same rule as the desktop apps), and the sign-in redirect. */
class PsnTest {
    @Test
    fun base64AccountIdAcceptsEightBytesAndTrimsWhitespace() {
        val id = byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8)
        val encoded = Psn.accountIdText(id)
        assertArrayEquals(id, Psn.accountIdFromBase64(encoded))
        assertArrayEquals(id, Psn.accountIdFromBase64("  $encoded \n"))
        assertArrayEquals(id, Psn.accountIdFromBase64("AQID BAUG\tBwg="))
    }

    @Test
    fun base64AccountIdRoundTripsWithDecimalUserId() {
        val bytes = Psn.accountIdBytes("258")!!
        assertArrayEquals(byteArrayOf(2, 1, 0, 0, 0, 0, 0, 0), bytes)
        assertArrayEquals(bytes, Psn.accountIdFromBase64(Psn.accountIdText(bytes)))
    }

    @Test
    fun invalidBase64AccountIdIsRejected() {
        val invalid = listOf(
            null,
            "",
            "   ",
            "AQIDBAUGBw==", // 7 bytes
            "AQIDBAUGBwgJ", // 9 bytes
            "AQIDBAUGBw!=",
            "1234567890",
            "AQIDBAUGBwg", // 11 characters
        )
        for (value in invalid) {
            assertNull("accepted: $value", Psn.accountIdFromBase64(value))
        }
    }

    @Test
    fun redirectCodeIsTaken() {
        assertEquals("abc", Psn.codeFromRedirect("${Psn.REDIRECT_PREFIX}?code=abc&cid=x"))
        assertNull(Psn.codeFromRedirect("https://example.com/?code=abc"))
    }

    @Test
    fun authorizeUrlAsksSonyToComeBackToTheRedirect() {
        val url = Psn.authorizeUrl()
        assertTrue(url.startsWith("https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/authorize?"))
        assertTrue(url.contains("redirect_uri=${Psn.REDIRECT_PREFIX}"))
        assertTrue(Psn.isRedirect("${Psn.REDIRECT_PREFIX}?code=x"))
    }
}
