package com.efe.altyazitr.play

import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.StandardCopyOption

/**
 * What the phone keeps for the PS5 link, in filesDir/play.json: the PSN account ID (8 bytes, as base64) and the pairing
 * with the PS5 (its keys). Nothing of it goes to the log or the screen; [describe] says only whether it is saved.
 * Each change is written to a temporary file that then replaces the old one, so a crash mid-write leaves the old file
 * whole.
 */
class PlayStore(private val file: File) {
    private var data: JSONObject = read()

    @get:Synchronized @set:Synchronized
    var accountId: ByteArray?
        get() = Psn.accountIdFromBase64(data.optString(ACCOUNT_ID, ""))
        set(value) {
            if (value == null) data.remove(ACCOUNT_ID) else data.put(ACCOUNT_ID, Psn.accountIdText(value))
            write()
        }

    /** The pairing with the PS5; a moved PS5 is saved again with its new address. */
    @get:Synchronized @set:Synchronized
    var console: RegisteredConsole?
        get() = data.optJSONObject(CONSOLE)?.let(RegisteredConsole::fromJson)
        set(value) {
            if (value == null) data.remove(CONSOLE) else data.put(CONSOLE, value.toJson())
            write()
        }

    /** "kayıtlı" or "yok" for each part, never the values. */
    fun describe(): String = "PSN: ${saved(accountId != null)} · PS5: ${saved(console != null)}"

    /** Drops everything kept for the PS5 link. */
    @Synchronized
    fun forget() {
        data = JSONObject()
        write()
    }

    private fun saved(yes: Boolean) = if (yes) "kayıtlı" else "yok"

    private fun read(): JSONObject = try {
        if (file.exists()) JSONObject(file.readText()) else JSONObject()
    } catch (_: JSONException) {
        JSONObject()
    } catch (_: IOException) {
        JSONObject()
    }

    private fun write() {
        val temporary = File(file.path + ".tmp")
        temporary.writeText(data.toString())
        try {
            Files.move(temporary.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
        } catch (_: AtomicMoveNotSupportedException) {
            Files.move(temporary.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING)
        }
    }

    private companion object {
        const val ACCOUNT_ID = "accountId"
        const val CONSOLE = "console"
    }
}
