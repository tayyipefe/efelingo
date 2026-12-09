// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import java.nio.ByteBuffer

/** Result of a native pairing or session start; the native side (cpp/play-jni.c) fills the fields. */
class NativeOutcome {
    /** 0 success, 1 the PS5 refused or failed, 2 no answer, -1 could not start. */
    @JvmField var code: Int = -1
    /** The reason the PS5 gave (such as 0x80108b02), else 0. */
    @JvmField var reason: Int = 0
    @JvmField var nickname: String? = null
    @JvmField var registKey: ByteArray? = null
    @JvmField var morning: ByteArray? = null
    /** The PS5's MAC address (6 bytes; the same as the host id in the search). */
    @JvmField var serverMac: ByteArray? = null
    /** libchiaki's error lines, one per line. */
    @JvmField var errors: String? = null

    val errorLines: List<String> get() = errors?.split('\n')?.filter { it.isNotBlank() } ?: emptyList()
}

/** Session events come from libchiaki's thread. */
fun interface NativeSessionListener {
    fun onEvent(type: Int, reason: Int, text: String?)
}

/**
 * Decoded frames come from the decoder's output thread: [buffer] is the Y plane and is valid only during the call.
 * Copy and return quickly; the decoder gives no new frame meanwhile.
 */
fun interface NativeFrameListener {
    /** [chroma]: after the Y plane [buffer] also holds the half-size U and V planes. */
    fun onFrame(buffer: ByteBuffer, width: Int, height: Int, rowStride: Int, colorFormat: Int, chroma: Boolean)
}

/** JNI bridge to libchiaki (src/main/cpp/play-jni.c). Only the phone build type carries the library. */
object NativeBridge {
    const val EVENT_CONNECTED = 1
    /** reason 1: the previous PIN was wrong. */
    const val EVENT_LOGIN_PIN = 2
    const val EVENT_QUIT = 3
    const val QUIT_STOPPED = 1
    const val QUIT_IN_USE = 2
    const val QUIT_REFUSED = 3
    const val QUIT_NETWORK = 4
    const val QUIT_OTHER = 5
    /** Remote Play on the PS5 crashed (CHIAKI_QUIT_REASON_SESSION_REQUEST_RP_CRASH). */
    const val QUIT_RP_CRASHED = 6
    /** Pairing over PSN was refused (CHIAKI_QUIT_REASON_PSN_REGIST_FAILED); QUIT_REFUSED is only a TCP refusal. */
    const val QUIT_PSN_REGIST_FAILED = 7
    /** The PS5 closed the stream itself (remote disconnect or shutdown); the text is the PS5's reason. */
    const val QUIT_CONSOLE_CLOSED = 8

    /** Whether the native library could be loaded (false in the TV and debug builds and in JVM tests). */
    val available: Boolean by lazy {
        try {
            System.loadLibrary("efelingo-play")
            init() == 0
        } catch (error: UnsatisfiedLinkError) {
            false
        }
    }

    @JvmStatic private external fun init(): Int
    /** [kinds]: bits of the kinds searched for (1 PS5, 2 PS4). */
    @JvmStatic external fun discover(targets: Array<String>, timeoutMs: Int, kinds: Int): Array<String>?
    /** [ps5] false wakes a PS4 (its port and protocol). */
    @JvmStatic external fun wake(host: String, credential: Long, ps5: Boolean): Int
    /**
     * [target]: the libchiaki target. [broadcast]: the pairing search goes from an unbound socket and the answer is taken
     * from whatever address it comes ([host] 255.255.255.255 asks the whole network).
     */
    @JvmStatic external fun register(host: String, accountId: ByteArray, pin: Int, target: Int, broadcast: Boolean, outcome: NativeOutcome)
    /** [ps5] false connects to a PS4 (H.264). */
    @JvmStatic external fun sessionStart(
        host: String, registKey: ByteArray, morning: ByteArray, accountId: ByteArray, width: Int, height: Int, ps5: Boolean,
        frameListener: NativeFrameListener,
        /** Start with the other decoder kind (software/hardware) than the maker-based choice (no picture last time). */
        swapDecoder: Boolean,
        listener: NativeSessionListener, outcome: NativeOutcome,
    ): Long
    @JvmStatic external fun sessionStop(ptr: Long)
    /** Sends the login PIN the PS5 asked for (ASCII digits); 0 is success. Not to be called from the event callback. */
    @JvmStatic external fun sessionSetLoginPin(ptr: Long, pin: ByteArray): Int
    @JvmStatic external fun sessionErrors(ptr: Long): String?
    @JvmStatic external fun sessionFrames(ptr: Long): Long
}
