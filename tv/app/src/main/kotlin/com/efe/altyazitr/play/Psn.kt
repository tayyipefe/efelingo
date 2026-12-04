// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import java.net.URLDecoder
import java.util.Base64

/** Where a PSN sign-in ended and why; each is told to the person differently. */
enum class PsnFailure { NO_CODE, REFUSED, RATE_LIMITED, HTTP, NETWORK, BAD_RESPONSE }

class PsnException(val failure: PsnFailure, val status: Int? = null, val detail: String? = null) :
    IOException("PSN sign-in failed: $failure${status?.let { " (HTTP $it)" } ?: ""}${detail?.let { " $it" } ?: ""}")

/**
 * The PSN account ID that PS5 pairing needs. The person signs in on Sony's own page (PsnLoginActivity); this app
 * never sees the password. The flow and the client values come from chiaki-ng (gui/src/psnaccountid.cpp) by way of
 * CouchSubs' PsnAccount. The access token is used once and dropped; only the 8-byte account ID is kept.
 */
object Psn {
    private const val CLIENT_ID = "ba495a24-818c-472b-b12d-ff231c1b5745"
    private const val CLIENT_SECRET = "mvaiZkRsAsI1IBkY"
    private const val TOKEN_URL = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/token"
    private const val AUTHORIZE_URL = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/authorize"
    private const val SCOPE =
        "psn:clientapp referenceDataService:countryConfig.read pushNotification:webSocket.desktop.connect sessionManager:remotePlaySession.system.update"

    const val REDIRECT_PREFIX = "https://remoteplay.dl.playstation.net/remoteplay/redirect"

    /** Sony's sign-in page, opened in the app's own web view. */
    fun authorizeUrl(): String = "$AUTHORIZE_URL?" + query(
        listOf(
            "service_entity" to "urn:service-entity:psn",
            "response_type" to "code",
            "client_id" to CLIENT_ID,
            "redirect_uri" to REDIRECT_PREFIX,
            "scope" to SCOPE,
            "request_locale" to "en_US",
            "ui" to "pr",
            "service_logo" to "ps",
            "layout_type" to "popup",
            "smcid" to "remoteplay",
            "prompt" to "always",
            "PlatformPrivacyWs1" to "minimal",
        )
    )

    fun isRedirect(url: String) = url.startsWith(REDIRECT_PREFIX)

    /** Google refuses to sign in inside a web view ("disallowed_useragent"), so Sony's "Google" button cannot work here. */
    fun isGoogleSignIn(url: String): Boolean {
        val host = try { URI(url).host } catch (_: Exception) { null } ?: return false
        return host.equals("accounts.google.com", ignoreCase = true)
    }

    /** The one-time code in the address Sony sends the page to after the sign-in. */
    fun codeFromRedirect(url: String): String? = if (isRedirect(url)) queryValue(url, "code") else null

    /** Sony's error when it did not finish the sign-in (such as "access_denied: ..."), else null. */
    fun errorFromRedirect(url: String): String? {
        if (!isRedirect(url)) return null
        val error = queryValue(url, "error")?.takeIf { it.isNotEmpty() } ?: return null
        val description = queryValue(url, "error_description")?.replace('+', ' ')
        return error + if (description.isNullOrEmpty()) "" else ": $description"
    }

    /** The account ID (8 bytes) for a one-time code. Blocks on the network: never on the main thread. */
    fun accountId(code: String): ByteArray {
        try {
            val token = json(
                "POST", TOKEN_URL,
                query(listOf("grant_type" to "authorization_code", "code" to code, "scope" to SCOPE, "redirect_uri" to REDIRECT_PREFIX)),
            )
            val accessToken = token.opt("access_token") as? String ?: run {
                val error = sonyError(token)
                throw if (error == null) PsnException(PsnFailure.BAD_RESPONSE)
                else PsnException(if (looksRateLimited(error)) PsnFailure.RATE_LIMITED else PsnFailure.REFUSED, detail = error)
            }
            val info = json("GET", "$TOKEN_URL/${encode(accessToken)}", null)
            val userId = when (val value = info.opt("user_id")) {
                is String -> value
                is Number -> value.toString()
                else -> null
            }
            return userId?.let(::accountIdBytes) ?: throw PsnException(PsnFailure.BAD_RESPONSE)
        } catch (error: PsnException) {
            throw error
        } catch (error: IOException) {
            throw PsnException(PsnFailure.NETWORK, detail = error.message)
        }
    }

    /** The decimal user_id as 8 little-endian bytes. */
    fun accountIdBytes(userId: String): ByteArray? {
        if (userId.isEmpty() || !userId.all { it in '0'..'9' }) return null
        val value = try { java.lang.Long.parseUnsignedLong(userId) } catch (_: NumberFormatException) { return null }
        return ByteArray(8) { index -> (value ushr (8 * index)).toByte() }
    }

    /** The stored form, the same as the desktop apps': base64. */
    fun accountIdText(bytes: ByteArray): String = Base64.getEncoder().encodeToString(bytes)

    /** A base64 account ID: whitespace is dropped and it must decode to exactly 8 bytes (12 characters). */
    fun accountIdFromBase64(text: String?): ByteArray? {
        val trimmed = text?.filterNot(Char::isWhitespace) ?: return null
        if (trimmed.length != 12) return null
        return try { Base64.getDecoder().decode(trimmed).takeIf { it.size == 8 } } catch (_: IllegalArgumentException) { null }
    }

    /** What the person reads when the sign-in failed. */
    fun problemText(error: Throwable): String = when ((error as? PsnException)?.failure) {
        PsnFailure.REFUSED -> "Sony girişi kabul etmedi. Yeniden dene."
        PsnFailure.RATE_LIMITED -> "Sony çok fazla deneme olduğunu söyledi. Biraz bekleyip yeniden dene."
        PsnFailure.NETWORK -> "Sony'ye ulaşılamadı. İnternet bağlantısını kontrol et."
        PsnFailure.NO_CODE -> "Sony girişi tamamlamadı. Yeniden dene."
        else -> "Sony'den beklenmeyen bir cevap geldi. Biraz sonra yeniden dene."
    }

    private fun looksRateLimited(text: String?) =
        text != null && listOf("too many", "too_many", "rate limit").any { text.contains(it, ignoreCase = true) }

    private val basicAuth: String
        get() = "Basic " + Base64.getEncoder().encodeToString("$CLIENT_ID:$CLIENT_SECRET".toByteArray(Charsets.UTF_8))

    private fun json(method: String, url: String, form: String?): JSONObject {
        val connection = URL(url).openConnection() as HttpURLConnection
        try {
            connection.requestMethod = method
            connection.connectTimeout = 30_000
            connection.readTimeout = 30_000
            connection.useCaches = false
            connection.setRequestProperty("Authorization", basicAuth)
            if (form != null) {
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
                connection.outputStream.use { it.write(form.toByteArray(Charsets.UTF_8)) }
            }
            val status = connection.responseCode
            val body = (if (status >= 400) connection.errorStream else connection.inputStream)
                ?.use { String(it.readBytes(), Charsets.UTF_8) } ?: ""
            if (status !in 200..299) {
                val error = errorBody(body)
                val failure = when {
                    status == 429 || looksRateLimited(error) -> PsnFailure.RATE_LIMITED
                    status == 400 || status == 401 || status == 403 -> PsnFailure.REFUSED
                    else -> PsnFailure.HTTP
                }
                throw PsnException(failure, status, error)
            }
            return try { JSONObject(body) } catch (_: JSONException) { throw PsnException(PsnFailure.BAD_RESPONSE) }
        } finally {
            connection.disconnect()
        }
    }

    private fun errorBody(text: String): String? {
        if (text.isBlank()) return null
        try {
            sonyError(JSONObject(text))?.let { return it }
        } catch (_: JSONException) {
        }
        return text.trim().take(200)
    }

    private fun sonyError(root: JSONObject): String? {
        fun text(name: String): String? = when (val value = root.opt(name)) {
            is String -> value
            is Number -> value.toString()
            else -> null
        }
        val error = text("error")?.takeIf { it.isNotEmpty() } ?: return null
        val description = text("error_description")
        val code = text("error_code")
        return error + (if (description.isNullOrEmpty()) "" else ": $description") + (if (code.isNullOrEmpty()) "" else " ($code)")
    }

    private fun queryValue(url: String, wanted: String): String? {
        val raw = try { URI(url).rawQuery } catch (_: Exception) { url.substringAfter('?', "") } ?: return null
        for (pair in raw.split('&').filter { it.isNotEmpty() }) {
            val separator = pair.indexOf('=')
            val name = URLDecoder.decode(if (separator < 0) pair else pair.substring(0, separator), "UTF-8")
            if (name == wanted) {
                return if (separator < 0) "" else URLDecoder.decode(pair.substring(separator + 1).replace("+", "%2B"), "UTF-8")
            }
        }
        return null
    }

    /** Encodes like the Mac app's URLComponents: characters allowed in a query (":" and "/" too) stay as they are. */
    private fun query(items: List<Pair<String, String>>) = items.joinToString("&") { encode(it.first) + "=" + encode(it.second) }

    private fun encode(text: String): String {
        val result = StringBuilder(text.length)
        for (byte in text.toByteArray(Charsets.UTF_8)) {
            val c = (byte.toInt() and 0xff).toChar()
            if (c in 'a'..'z' || c in 'A'..'Z' || c in '0'..'9' || c in "-._~:/?@!$'()*,;") result.append(c)
            else result.append('%').append("%02X".format(byte.toInt() and 0xff))
        }
        return result.toString()
    }
}
