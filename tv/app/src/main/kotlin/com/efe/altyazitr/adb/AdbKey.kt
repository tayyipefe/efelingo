// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.adb

import java.io.File
import java.math.BigInteger
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.interfaces.RSAPrivateCrtKey
import java.security.interfaces.RSAPublicKey
import java.security.spec.PKCS8EncodedKeySpec
import java.security.spec.RSAPublicKeySpec
import java.util.Base64

/**
 * The phone's adb key: RSA 2048 in the app's own folder ([dir]/adbkey, PKCS#8). The television's "allow" goes to this
 * key; a new key would make the television ask again. It is never written anywhere else.
 */
class AdbKey(dir: File) {
    private val privateKey: RSAPrivateCrtKey = loadOrCreate(File(dir, "adbkey"))

    /** adb's public key: the 524-byte Android layout in base64, then " efelingo@phone" and a NUL. */
    val publicKey: ByteArray = run {
        val factory = KeyFactory.getInstance("RSA")
        val key = factory.generatePublic(RSAPublicKeySpec(privateKey.modulus, privateKey.publicExponent)) as RSAPublicKey
        (Base64.getEncoder().encodeToString(encode(key)) + " " + NAME + "\u0000").toByteArray(Charsets.US_ASCII)
    }

    /**
     * adb's signature (adbd auth.cpp, RSA_sign NID_sha1): the television's 20-byte token stands in for the SHA-1 digest
     * and is not hashed again. PKCS#1 v1.5 padding over the SHA-1 DigestInfo prefix and the token itself.
     */
    fun sign(token: ByteArray): ByteArray {
        val size = (privateKey.modulus.bitLength() + 7) / 8
        val digestInfo = byteArrayOf(0x30, 0x21, 0x30, 0x09, 0x06, 0x05, 0x2b, 0x0e, 0x03, 0x02, 0x1a, 0x05, 0x00, 0x04, 0x14) + token
        require(digestInfo.size <= size - 11) { "token too long" }
        val block = ByteArray(size)
        block[1] = 0x01
        for (i in 2 until size - digestInfo.size - 1) block[i] = 0xFF.toByte()
        digestInfo.copyInto(block, size - digestInfo.size)
        val signature = BigInteger(1, block).modPow(privateKey.privateExponent, privateKey.modulus).toByteArray()
        // the sign byte in front goes; a short result is padded with zeros
        val result = ByteArray(size)
        val start = maxOf(0, signature.size - size)
        signature.copyInto(result, size - (signature.size - start), start)
        return result
    }

    private companion object {
        const val NAME = "efelingo@phone"
        val lock = Any()

        /** A broken file is replaced; the writing is atomic, and two callers at once do not make two keys. */
        fun loadOrCreate(file: File): RSAPrivateCrtKey = synchronized(lock) {
            val factory = KeyFactory.getInstance("RSA")
            if (file.exists()) {
                runCatching { return factory.generatePrivate(PKCS8EncodedKeySpec(file.readBytes())) as RSAPrivateCrtKey }
            }
            val pair = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair()
            file.parentFile?.mkdirs()
            val temporary = File(file.path + ".tmp")
            temporary.writeBytes(pair.private.encoded)
            if (!temporary.renameTo(file)) {
                file.writeBytes(pair.private.encoded)
                temporary.delete()
            }
            pair.private as RSAPrivateCrtKey
        }

        /** Android's RSAPublicKey: word count, n0inv, modulus and R² (little-endian, 256 bytes each), exponent. */
        fun encode(key: RSAPublicKey): ByteArray {
            val size = 256
            val n = key.modulus
            val r32 = BigInteger.ONE.shiftLeft(32)
            val n0inv = r32.subtract(n.mod(r32).modInverse(r32))
            val rr = BigInteger.ONE.shiftLeft(size * 8).modPow(BigInteger.valueOf(2), n)
            val buffer = ByteBuffer.allocate(4 + 4 + size + size + 4).order(ByteOrder.LITTLE_ENDIAN)
            buffer.putInt(size / 4).putInt(n0inv.toInt())
            buffer.put(littleEndian(n, size)).put(littleEndian(rr, size))
            buffer.putInt(key.publicExponent.toInt())
            return buffer.array()
        }

        fun littleEndian(value: BigInteger, size: Int): ByteArray {
            val big = value.toByteArray()
            val result = ByteArray(size)
            for (i in 0 until minOf(size, big.size)) result[i] = big[big.size - 1 - i]
            return result
        }
    }
}
