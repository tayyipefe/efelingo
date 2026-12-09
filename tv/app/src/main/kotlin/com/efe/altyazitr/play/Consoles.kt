// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.json.JSONObject
import java.net.Inet4Address
import java.net.NetworkInterface
import java.util.Base64

/**
 * A PS5 (or PS4) that answered the search. [hostId]: the console's lasting identity (the search answer's host-id, its
 * MAC address, 12 hex digits upper case), "" when the answer had none.
 */
data class ConsoleInfo(val host: String, val name: String, val hostId: String, val awake: Boolean, val ps5: Boolean)

/**
 * This phone's pairing with a console: the keys the console gave at pairing. The keys never go to the log or the
 * screen; [toString] is the name and address only.
 */
class RegisteredConsole(
    val host: String,
    val name: String,
    val hostId: String,
    val registKey: ByteArray,
    val morning: ByteArray,
    val ps5: Boolean,
) {
    /** The same pairing at a new address. */
    fun at(host: String) = RegisteredConsole(host, name, hostId, registKey, morning, ps5)

    /** The wake credential: the regist key's hex text up to its first zero byte. */
    val wakeCredential: Long?
        get() {
            val end = registKey.indexOf(0).let { if (it < 0) registKey.size else it }
            return try {
                java.lang.Long.parseUnsignedLong(String(registKey, 0, end, Charsets.US_ASCII), 16)
            } catch (_: NumberFormatException) {
                null
            }
        }

    fun toJson(): JSONObject = JSONObject().put("host", host).put("name", name).put("hostId", hostId)
        .put("registKey", Base64.getEncoder().encodeToString(registKey))
        .put("morning", Base64.getEncoder().encodeToString(morning))
        .put("ps5", ps5)

    override fun toString() = "$name ($host)"

    companion object {
        /** A stored pairing; null when it cannot be read. */
        fun fromJson(o: JSONObject): RegisteredConsole? = try {
            RegisteredConsole(
                o.getString("host"), o.getString("name"), o.optString("hostId", ""),
                Base64.getDecoder().decode(o.getString("registKey")), Base64.getDecoder().decode(o.getString("morning")),
                o.optBoolean("ps5", true),
            )
        } catch (_: Exception) {
            null
        }
    }
}

/** Why pairing failed, as the person reads it. */
enum class RegistrationFailure(val turkish: String) {
    WRONG_PIN("Kod kabul edilmedi. PS5'te yeni kod al ve tekrar yaz."),
    NOT_FOUND("PS5 bulunamadı. PS5 açık mı, telefon aynı Wi-Fi'da mı?"),
    OTHER("PS5 ile eşleşilemedi. PS5'i yeniden başlatıp tekrar dene."),
}

class RegistrationException(val failure: RegistrationFailure, val detail: String? = null) :
    Exception("pairing failed: $failure${detail?.let { " ($it)" } ?: ""}")

/** Finds, pairs with and wakes the console over libchiaki (NativeBridge); everything here blocks. */
object Consoles {
    private const val REGIST_FAILED = 0x80108b09.toInt()
    private const val SEARCH_ATTEMPTS = 3
    /** libchiaki's targets (common.h): the PS5, and the PS4 from system 8.0 on. */
    private const val TARGET_PS5 = 1_000_100
    private const val TARGET_PS4 = 1000
    /** Search kinds for play-jni.c: 1 PS5, 2 PS4. */
    private const val KINDS = 1 or 2

    /**
     * Asks every address of the phone's /24 home network (and [also], such as the saved address, when it lies outside)
     * whether it is a console. Takes about [timeoutMs]. Empty without the native library or a home network.
     */
    fun discover(timeoutMs: Int = 2_000, also: String? = null): List<ConsoleInfo> {
        if (!NativeBridge.available) return emptyList()
        val targets = (subnetAddresses() + listOfNotNull(also)).distinct()
        if (targets.isEmpty()) return emptyList()
        return NativeBridge.discover(targets.toTypedArray(), timeoutMs, KINDS)?.mapNotNull(::parse) ?: emptyList()
    }

    /** "address\tname\tawake(0/1)[\ttitle id\ttitle name[\thost-id[\tkind(4/5)\tsystem version]]]" from play-jni.c. */
    fun parse(line: String): ConsoleInfo? {
        val parts = line.split('\t')
        if (parts.size < 3) return null
        return ConsoleInfo(parts[0], parts[1], hostId(parts.getOrNull(5)), parts[2] == "1", parts.getOrNull(6) != "4")
    }

    /** Hex digits only, upper case; empty or all zeros is "". */
    fun hostId(raw: String?): String {
        val hex = raw?.uppercase()?.filter { it in '0'..'9' || it in 'A'..'F' } ?: return ""
        return if (hex.all { it == '0' }) "" else hex
    }

    /** The host ID from the MAC address the console gives at pairing. */
    fun hostIdFromMac(mac: ByteArray?): String = hostId(mac?.take(6)?.joinToString("") { "%02X".format(it.toInt() and 0xFF) })

    /**
     * Our console among the answers: by host ID when the pairing has one (another console at our old address is never
     * taken for ours); without it, the saved address, else the only one with the same name.
     */
    fun find(saved: RegisteredConsole, seen: List<ConsoleInfo>): ConsoleInfo? {
        val sameKind = seen.filter { it.ps5 == saved.ps5 }
        if (saved.hostId.isNotEmpty()) return sameKind.firstOrNull { it.hostId == saved.hostId }
        return sameKind.firstOrNull { it.host == saved.host }
            ?: sameKind.filter { it.name.trim().equals(saved.name.trim(), ignoreCase = true) }.singleOrNull()
    }

    /** The 8-digit code the PS5 shows; spaces, dashes and dots are skipped. Anything else, or not 8 digits: null. */
    fun pin(text: String): Int? {
        val digits = StringBuilder(8)
        for (c in text) {
            if (c.isWhitespace() || c in "-._") continue
            if (c !in '0'..'9') return null
            digits.append(c)
        }
        return if (digits.length == 8) digits.toString().toInt() else null
    }

    /** Pairs with the console at [host] using the code on its "Cihaz Bağla" screen (blocks, up to ~30 s a try). */
    fun register(host: String, accountId: ByteArray, pin: Int, ps5: Boolean = true): Result<RegisteredConsole> {
        require(accountId.size == 8) { "PSN account id must be 8 bytes" }
        if (!NativeBridge.available) return Result.failure(RegistrationException(RegistrationFailure.OTHER, "no native library"))
        val target = if (ps5) TARGET_PS5 else TARGET_PS4
        return registerWith(host, ps5, pause = { Thread.sleep(500) }) {
            NativeOutcome().also { NativeBridge.register(host, accountId, pin, target, false, it) }
        }
    }

    /** The pairing tries: an unanswered search is tried again (at most three times); any other end is final. */
    internal fun registerWith(host: String, ps5: Boolean, pause: () -> Unit, attempt: () -> NativeOutcome): Result<RegisteredConsole> {
        var last: RegistrationException? = null
        for (round in 1..SEARCH_ATTEMPTS) {
            val outcome = attempt()
            if (outcome.code == 0) {
                val registKey = outcome.registKey
                val morning = outcome.morning
                if (registKey != null && morning != null) {
                    return Result.success(RegisteredConsole(host, outcome.nickname ?: if (ps5) "PS5" else "PS4",
                        hostIdFromMac(outcome.serverMac), registKey, morning, ps5))
                }
                return Result.failure(RegistrationException(RegistrationFailure.OTHER, "no keys in the answer"))
            }
            last = RegistrationException(failure(outcome), outcome.errorLines.firstOrNull())
            if (!searchUnanswered(outcome) || round == SEARCH_ATTEMPTS) break
            pause()
        }
        return Result.failure(last ?: RegistrationException(RegistrationFailure.OTHER))
    }

    /** What a failed pairing means for the person (rules from CouchSubs' Registration.failureFrom). */
    fun failure(outcome: NativeOutcome): RegistrationFailure {
        val lines = outcome.errorLines
        fun any(vararg needles: String) = lines.any { line -> needles.any { line.contains(it) } }
        return when {
            outcome.code == 1 && outcome.reason == REGIST_FAILED -> RegistrationFailure.WRONG_PIN
            outcome.code == 1 && outcome.reason != 0 -> RegistrationFailure.OTHER
            outcome.code == 2 -> RegistrationFailure.NOT_FOUND
            // the console answered the search but turned the pairing away: its "Cihaz Bağla" screen is closed
            any("search response") && any("Connection refused") -> RegistrationFailure.WRONG_PIN
            any("connect for request") -> RegistrationFailure.OTHER
            searchUnanswered(outcome) -> RegistrationFailure.NOT_FOUND
            else -> RegistrationFailure.OTHER
        }
    }

    private fun searchUnanswered(outcome: NativeOutcome): Boolean {
        if (outcome.code != 1 || outcome.reason != 0) return false
        val lines = outcome.errorLines
        fun any(vararg needles: String) = lines.any { line -> needles.any { line.contains(it) } }
        return any("search response", "connect for search", "send search", "Regist search failed", "Regist connect failed") &&
            !any("Connection refused", "connect for request")
    }

    /** Wakes the console from rest mode; false if the key is not a wake credential or the packet could not go. */
    fun wake(console: RegisteredConsole): Boolean {
        val credential = console.wakeCredential ?: return false
        if (!NativeBridge.available) return false
        return NativeBridge.wake(console.host, credential, console.ps5) == 0
    }

    /** The other addresses of the phone's /24 home network. */
    private fun subnetAddresses(): List<String> {
        val local = localIPv4() ?: return emptyList()
        val prefix = local.substringBeforeLast('.')
        return (1..254).map { "$prefix.$it" }.filter { it != local }
    }

    /** The first private IPv4 address (192.168/10/172.16-31), Wi-Fi first; mobile data and VPN are skipped. */
    private fun localIPv4(): String? = try {
        NetworkInterface.getNetworkInterfaces().toList()
            .filter { it.isUp && !it.isLoopback && !it.name.startsWith("rmnet") && !it.name.startsWith("tun") }
            .sortedBy { if (it.name.startsWith("wlan")) 0 else 1 }
            .flatMap { it.inetAddresses.toList() }
            .filterIsInstance<Inet4Address>()
            .mapNotNull { it.hostAddress }
            .firstOrNull(::isPrivate)
    } catch (_: Exception) {
        null
    }

    private fun isPrivate(address: String): Boolean {
        val parts = address.split('.').mapNotNull { it.toIntOrNull() }
        if (parts.size != 4) return false
        return parts[0] == 10 || (parts[0] == 192 && parts[1] == 168) || (parts[0] == 172 && parts[1] in 16..31)
    }
}
