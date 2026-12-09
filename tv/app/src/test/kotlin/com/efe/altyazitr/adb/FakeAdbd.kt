// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.adb

import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.math.BigInteger
import java.net.ServerSocket
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.file.Files
import java.security.KeyFactory
import java.security.SecureRandom
import java.security.interfaces.RSAPublicKey
import java.security.spec.RSAPublicKeySpec
import java.util.Base64
import javax.crypto.Cipher
import kotlin.concurrent.thread

internal fun tempKeyDir(): File = Files.createTempDirectory("adb").toFile()

/** adb's public key line ("base64 name\u0000") back to an RSA public key (the reverse of android_pubkey.c). */
internal fun decodePublicKey(payload: ByteArray): RSAPublicKey {
    val line = String(payload, Charsets.US_ASCII).trimEnd('\u0000')
    val blob = Base64.getDecoder().decode(line.substringBefore(' '))
    val buffer = ByteBuffer.wrap(blob).order(ByteOrder.LITTLE_ENDIAN)
    val words = buffer.int
    buffer.int
    val modulus = ByteArray(words * 4).also { buffer.get(it) }
    buffer.position(buffer.position() + words * 4)
    val exponent = buffer.int
    val spec = RSAPublicKeySpec(BigInteger(1, modulus.reversedArray()), BigInteger.valueOf(exponent.toLong()))
    return KeyFactory.getInstance("RSA").generatePublic(spec) as RSAPublicKey
}

internal val SHA1_DIGEST_INFO = byteArrayOf(0x30, 0x21, 0x30, 0x09, 0x06, 0x05, 0x2b, 0x0e, 0x03, 0x02, 0x1a, 0x05, 0x00, 0x04, 0x14)

/** adbd's check (RSA_verify, NID_sha1): the opened signature is the SHA-1 DigestInfo and the token itself. */
internal fun adbSignatureValid(key: RSAPublicKey, token: ByteArray, signature: ByteArray): Boolean = try {
    val plain = Cipher.getInstance("RSA/ECB/PKCS1Padding").run { init(Cipher.DECRYPT_MODE, key); doFinal(signature) }
    plain.contentEquals(SHA1_DIGEST_INFO + token)
} catch (error: Exception) {
    false
}

/** A port nothing listens on. */
internal fun closedPort(): Int = ServerSocket(0).use { it.localPort }

/**
 * A fake Android TV adbd over plain TCP: takes one connection, does the adb handshake (asking for approval when the key
 * is new) and writes what [services] gives for each service opened. [approve] false keeps silent after the public key,
 * as a TV whose question nobody answers.
 */
internal class FakeAdbd(
    /** Keys allowed before (the TV's adb_keys). */
    val authorized: MutableList<RSAPublicKey> = mutableListOf(),
    private val approve: Boolean = true,
    /** Asks for TLS as a wireless debugging port does. */
    private val tls: Boolean = false,
    private val services: (String) -> String = { "" },
    /** adbd's token is 20 bytes; another size is what a device that wants something else signed would send. */
    private val tokenSize: Int = 20,
    /** Instead of the reply, this many 64 KiB writes, as a device that never stops talking. */
    private val flood: Int = 0,
) {
    private val server = ServerSocket(0)
    val port get() = server.localPort
    val opened = mutableListOf<String>()
    @Volatile var approvalAsked = false
    private var failure: Throwable? = null
    private lateinit var worker: Thread

    fun start(): FakeAdbd {
        worker = thread(isDaemon = true) {
            try {
                server.accept().use { serve(it.getInputStream(), it.getOutputStream()) }
            } catch (error: java.io.IOException) {
                // the client went away
            } catch (error: Throwable) {
                failure = error
            } finally {
                server.close()
            }
        }
        return this
    }

    fun join() {
        worker.join(10_000)
        failure?.let { throw AssertionError("fake adbd", it) }
    }

    private fun send(output: OutputStream, packet: AdbPacket) {
        output.write(AdbPacket.encode(packet))
        output.flush()
    }

    private fun serve(input: InputStream, output: OutputStream) {
        val hello = AdbPacket.read(input)
        check(hello.command == AdbPacket.CNXN) { "CNXN expected" }
        if (tls) {
            send(output, AdbPacket(AdbPacket.STLS, 0x01000000, 0))
            while (input.read() >= 0) Unit
            return
        }
        val token = ByteArray(tokenSize).also { SecureRandom().nextBytes(it) }
        send(output, AdbPacket(AdbPacket.AUTH, 1, 0, token))
        var answer = AdbPacket.read(input)
        check(answer.command == AdbPacket.AUTH && answer.arg0 == 2) { "signature expected" }
        if (authorized.none { adbSignatureValid(it, token, answer.payload) }) {
            send(output, AdbPacket(AdbPacket.AUTH, 1, 0, token))
            answer = AdbPacket.read(input)
            check(answer.command == AdbPacket.AUTH && answer.arg0 == 3) { "public key expected" }
            approvalAsked = true
            if (!approve) {
                while (input.read() >= 0) Unit
                return
            }
            authorized += decodePublicKey(answer.payload)
        }
        send(output, AdbPacket(AdbPacket.CNXN, 0x01000001, 256 * 1024, "device::ro.product.name=fake;\u0000".toByteArray()))

        var nextRemote = 100
        while (true) {
            val packet = AdbPacket.read(input)
            if (packet.command != AdbPacket.OPEN) continue
            val service = String(packet.payload, Charsets.UTF_8).trimEnd('\u0000')
            opened += service
            val local = packet.arg0
            val remote = nextRemote++
            send(output, AdbPacket(AdbPacket.OKAY, remote, local))
            if (flood > 0) {
                repeat(flood) {
                    send(output, AdbPacket(AdbPacket.WRTE, remote, local, ByteArray(64 * 1024) { 'x'.code.toByte() }))
                    if (!okayOrClosed(input)) return
                }
                send(output, AdbPacket(AdbPacket.CLSE, remote, local))
                continue
            }
            val reply = services(service)
            if (reply.isNotEmpty()) {
                send(output, AdbPacket(AdbPacket.WRTE, remote, local, reply.toByteArray()))
                expectOkay(input)
            }
            send(output, AdbPacket(AdbPacket.CLSE, remote, local))
        }
    }

    /** Waits for the client's OKAY to a write; false when the client closed the service instead. */
    private fun okayOrClosed(input: InputStream): Boolean {
        while (true) {
            val packet = AdbPacket.read(input)
            if (packet.command == AdbPacket.OKAY) return true
            if (packet.command == AdbPacket.CLSE) return false
        }
    }

    /** Waits for the client's OKAY to our reply. */
    private fun expectOkay(input: InputStream) {
        while (true) {
            val packet = AdbPacket.read(input)
            if (packet.command == AdbPacket.OKAY) return
            check(packet.command == AdbPacket.WRTE) { "OKAY expected" }
        }
    }
}
