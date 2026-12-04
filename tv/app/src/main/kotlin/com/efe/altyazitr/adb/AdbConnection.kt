// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
// The protocol: AOSP packages/modules/adb (protocol.txt). Google's adb tool is not shipped.
package com.efe.altyazitr.adb

import java.io.ByteArrayOutputStream
import java.io.Closeable
import java.io.EOFException
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.ConnectException
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketTimeoutException
import java.nio.ByteBuffer
import java.nio.ByteOrder

enum class AdbProblem { REFUSED, TIMEOUT, APPROVAL_TIMEOUT, PROTOCOL }

class AdbException(val problem: AdbProblem, detail: String? = null) : IOException("$problem${detail?.let { ": $it" } ?: ""}")

/** An adb frame: a 24-byte little-endian header and the data. */
internal class AdbPacket(val command: Int, val arg0: Int, val arg1: Int, val payload: ByteArray = ByteArray(0)) {
    companion object {
        const val CNXN = 0x4E584E43
        const val AUTH = 0x48545541
        const val OPEN = 0x4E45504F
        const val OKAY = 0x59414B4F
        const val WRTE = 0x45545257
        const val CLSE = 0x45534C43
        const val STLS = 0x534C5453
        private const val MAX_PAYLOAD = 1024 * 1024

        fun encode(packet: AdbPacket): ByteArray {
            var sum = 0
            for (b in packet.payload) sum += b.toInt() and 0xFF
            return ByteBuffer.allocate(24 + packet.payload.size).order(ByteOrder.LITTLE_ENDIAN)
                .putInt(packet.command).putInt(packet.arg0).putInt(packet.arg1).putInt(packet.payload.size)
                .putInt(sum).putInt(packet.command xor -1).put(packet.payload).array()
        }

        /** Reads one frame; adbd 0x01000001 and later send a zero checksum, so only the magic and the length are checked. */
        fun read(input: InputStream): AdbPacket {
            val header = readExactly(input, 24)
            val buffer = ByteBuffer.wrap(header).order(ByteOrder.LITTLE_ENDIAN)
            val command = buffer.int
            val arg0 = buffer.int
            val arg1 = buffer.int
            val length = buffer.int
            buffer.int
            val magic = buffer.int
            if (magic != command xor -1 || length < 0 || length > MAX_PAYLOAD) throw IOException("broken adb frame")
            return AdbPacket(command, arg0, arg1, if (length > 0) readExactly(input, length) else ByteArray(0))
        }

        private fun readExactly(input: InputStream, size: Int): ByteArray {
            val result = ByteArray(size)
            var read = 0
            while (read < size) {
                val n = input.read(result, read, size - read)
                if (n < 0) throw EOFException("the television closed the link")
                read += n
            }
            return result
        }
    }
}

/**
 * An adb client over plain TCP (the television's network debugging, port 5555): the RSA handshake, with the "allow"
 * question on the television the first time, and services opened one after another. Every call blocks.
 */
class AdbConnection private constructor(private val socket: Socket) : Closeable {
    private val input: InputStream = socket.getInputStream().buffered()
    private val output: OutputStream = socket.getOutputStream()
    private var nextLocalId = 1
    private var maxData = 4096

    companion object {
        const val DEFAULT_PORT = 5555
        /** An `am start` writes a few lines; a device that keeps writing is not read further. */
        const val MAX_SHELL_OUTPUT = 64 * 1024
        private const val TOKEN_SIZE = 20
        private const val VERSION = 0x01000001
        private const val OFFERED_MAX_DATA = 256 * 1024
        private const val AUTH_TOKEN = 1
        private const val AUTH_SIGNATURE = 2
        private const val AUTH_PUBLICKEY = 3

        /**
         * Connects and gets the television's approval.
         * @param onApprovalNeeded the television sees this phone for the first time and asks whether to allow it.
         * @param approvalTimeoutMs how long the person has to answer on the television.
         */
        fun connect(host: String, port: Int = DEFAULT_PORT, key: AdbKey, onApprovalNeeded: () -> Unit = {},
                    approvalTimeoutMs: Long = 90_000, connectTimeoutMs: Int = 3_000): AdbConnection {
            val socket = Socket()
            try {
                socket.connect(InetSocketAddress(host, port), connectTimeoutMs)
                socket.tcpNoDelay = true
            } catch (error: IOException) {
                runCatching { socket.close() }
                throw AdbException(if (error is ConnectException) AdbProblem.REFUSED else AdbProblem.TIMEOUT, error.message)
            }
            val connection = AdbConnection(socket)
            try {
                connection.handshake(key, onApprovalNeeded, approvalTimeoutMs)
                return connection
            } catch (error: Exception) {
                connection.close()
                throw error
            }
        }
    }

    private fun send(packet: AdbPacket) {
        output.write(AdbPacket.encode(packet))
        output.flush()
    }

    private fun handshake(key: AdbKey, onApprovalNeeded: () -> Unit, approvalTimeoutMs: Long) {
        socket.soTimeout = 10_000
        send(AdbPacket(AdbPacket.CNXN, VERSION, OFFERED_MAX_DATA, "host::\u0000".toByteArray(Charsets.US_ASCII)))
        var signed = false
        var waitingForApproval = false
        while (true) {
            val packet = try {
                AdbPacket.read(input)
            } catch (error: IOException) {
                // a link that closed or went quiet while the question was on the television: nobody allowed it
                val problem = when {
                    waitingForApproval -> AdbProblem.APPROVAL_TIMEOUT
                    error is SocketTimeoutException -> AdbProblem.TIMEOUT
                    else -> AdbProblem.PROTOCOL
                }
                throw AdbException(problem, error.message ?: error.javaClass.simpleName)
            }
            when {
                packet.command == AdbPacket.CNXN -> {
                    maxData = minOf(OFFERED_MAX_DATA, if (packet.arg1 <= 0) 4096 else packet.arg1)
                    socket.soTimeout = 30_000
                    return
                }
                // wireless debugging's TLS port: only plain network debugging is used
                packet.command == AdbPacket.STLS -> throw AdbException(AdbProblem.PROTOCOL, "TLS asked")
                // adbd's token is 20 random bytes; anything else is not signed
                packet.command == AdbPacket.AUTH && packet.arg0 == AUTH_TOKEN && packet.payload.size != TOKEN_SIZE ->
                    throw AdbException(AdbProblem.PROTOCOL, "token of ${packet.payload.size} bytes")
                packet.command == AdbPacket.AUTH && packet.arg0 == AUTH_TOKEN && !signed -> {
                    signed = true
                    send(AdbPacket(AdbPacket.AUTH, AUTH_SIGNATURE, 0, key.sign(packet.payload)))
                }
                packet.command == AdbPacket.AUTH && packet.arg0 == AUTH_TOKEN -> {
                    // the signature was not known: the television sees this key for the first time and asks the person
                    if (waitingForApproval) throw AdbException(AdbProblem.APPROVAL_TIMEOUT, "asked for the key again")
                    send(AdbPacket(AdbPacket.AUTH, AUTH_PUBLICKEY, 0, key.publicKey))
                    waitingForApproval = true
                    socket.soTimeout = approvalTimeoutMs.coerceIn(1L, Int.MAX_VALUE.toLong()).toInt()
                    onApprovalNeeded()
                }
                else -> throw AdbException(AdbProblem.PROTOCOL, "unexpected frame %08x".format(packet.command))
            }
        }
    }

    /** An open service; the television's data comes in order through [read]. */
    private inner class Channel(val localId: Int) : Closeable {
        var remoteId = 0
        private val pending = ArrayDeque<ByteArray>()
        var closed = false
            private set

        fun read(): ByteArray? {
            while (pending.isEmpty()) {
                if (closed) return null
                pump()
            }
            return pending.removeFirst()
        }

        /** The data up to [limit] bytes; what comes after it is not read. */
        fun readAll(limit: Int): ByteArray {
            val all = ByteArrayOutputStream()
            while (all.size() < limit) all.write(read() ?: break)
            val bytes = all.toByteArray()
            return if (bytes.size > limit) bytes.copyOf(limit) else bytes
        }

        fun pump() {
            val packet = AdbPacket.read(input)
            when (packet.command) {
                AdbPacket.OKAY -> if (packet.arg1 == localId && remoteId == 0) remoteId = packet.arg0
                AdbPacket.WRTE -> if (packet.arg1 == localId) {
                    if (remoteId == 0) remoteId = packet.arg0
                    pending.addLast(packet.payload)
                    send(AdbPacket(AdbPacket.OKAY, localId, packet.arg0))
                } else send(AdbPacket(AdbPacket.CLSE, packet.arg1, packet.arg0))
                AdbPacket.CLSE -> if (packet.arg1 == localId || packet.arg1 == 0) {
                    closed = true
                    runCatching { send(AdbPacket(AdbPacket.CLSE, localId, packet.arg0)) }
                }
                else -> Unit
            }
        }

        override fun close() {
            if (closed) return
            closed = true
            runCatching { send(AdbPacket(AdbPacket.CLSE, localId, remoteId)) }
        }
    }

    /** Opens a service (`shell:…`) and waits for the television to take it; [IOException] when it does not. */
    private fun open(service: String): Channel {
        val channel = Channel(nextLocalId++)
        send(AdbPacket(AdbPacket.OPEN, channel.localId, 0, (service + "\u0000").toByteArray(Charsets.UTF_8)))
        while (channel.remoteId == 0) {
            if (channel.closed) throw IOException("the television did not open $service")
            channel.pump()
        }
        return channel
    }

    /** Runs a shell command on the television and gives all it wrote. */
    fun shell(command: String): String = open("shell:$command").use { channel -> String(channel.readAll(MAX_SHELL_OUTPUT), Charsets.UTF_8) }

    override fun close() {
        runCatching { socket.close() }
    }
}
