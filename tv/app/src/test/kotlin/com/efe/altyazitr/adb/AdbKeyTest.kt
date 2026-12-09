package com.efe.altyazitr.adb

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.Signature
import java.util.Base64

class AdbKeyTest {
    @Test fun keyIsCreatedOnceAndReused() {
        val dir = tempKeyDir()
        assertArrayEquals(AdbKey(dir).publicKey, AdbKey(dir).publicKey)
    }

    @Test fun publicKeyHasAdbLayout() {
        val line = String(AdbKey(tempKeyDir()).publicKey, Charsets.US_ASCII)
        assertTrue(line.endsWith(" efelingo@phone\u0000"))
        val blob = Base64.getDecoder().decode(line.substringBefore(' '))
        assertEquals(524, blob.size)
        assertEquals(64, ByteBuffer.wrap(blob).order(ByteOrder.LITTLE_ENDIAN).int)
    }

    @Test fun signatureVerifiesWithPublicKey() {
        val key = AdbKey(tempKeyDir())
        val token = ByteArray(20) { it.toByte() }
        val verified = Signature.getInstance("NONEwithRSA").run {
            initVerify(decodePublicKey(key.publicKey))
            update(SHA1_DIGEST_INFO + token)
            verify(key.sign(token))
        }
        assertTrue(verified)
    }
}
