package com.efe.altyazitr.adb

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AdbConnectionTest {
    private val key = AdbKey(tempKeyDir())

    @Test fun connectsWithKnownKey() {
        val adbd = FakeAdbd(mutableListOf(decodePublicKey(key.publicKey))).start()
        var asked = 0
        AdbConnection.connect("127.0.0.1", adbd.port, key, { asked++ }).close()
        adbd.join()
        assertEquals(0, asked)
        assertFalse(adbd.approvalAsked)
    }

    @Test fun sendsPublicKeyWhenSignatureRefused() {
        val adbd = FakeAdbd().start()
        var asked = 0
        AdbConnection.connect("127.0.0.1", adbd.port, key, { asked++ }).close()
        adbd.join()
        assertEquals(1, asked)
        assertTrue(adbd.approvalAsked)
        assertEquals(1, adbd.authorized.size)
    }

    @Test fun shellReturnsOutput() {
        val adbd = FakeAdbd(mutableListOf(decodePublicKey(key.publicKey)),
            services = { if (it.startsWith("shell:am start")) "Starting: Intent { cmp=com.efe.altyazitr/.MainActivity }\n" else "" }).start()
        val output = AdbConnection.connect("127.0.0.1", adbd.port, key, {}).use { it.shell("am start -n com.efe.altyazitr/.MainActivity") }
        adbd.join()
        assertTrue(output, output.startsWith("Starting: Intent"))
        assertEquals(listOf("shell:am start -n com.efe.altyazitr/.MainActivity"), adbd.opened)
    }

    @Test fun aRefusedPortIsRefused() {
        val problem = runCatching { AdbConnection.connect("127.0.0.1", closedPort(), key, {}) }.exceptionOrNull()
        assertEquals(AdbProblem.REFUSED, (problem as AdbException).problem)
    }

    @Test fun aDeviceAskingForTlsIsAProtocolProblem() {
        val adbd = FakeAdbd(tls = true).start()
        val problem = runCatching { AdbConnection.connect("127.0.0.1", adbd.port, key, {}) }.exceptionOrNull()
        assertEquals(AdbProblem.PROTOCOL, (problem as AdbException).problem)
    }
}
