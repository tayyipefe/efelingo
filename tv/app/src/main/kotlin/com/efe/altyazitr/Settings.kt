package com.efe.altyazitr

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import com.efe.altyazitr.play.NativeBridge
import java.io.File

const val TAG = "AltyaziTR"

/** Everything the player chose. Stays on this device. */
class Settings(private val context: Context) {
    private val prefs = context.getSharedPreferences("settings", Context.MODE_PRIVATE)

    private fun text(key: String, usual: String) = prefs.getString(key, usual) ?: usual
    private fun put(key: String, value: String) = prefs.edit().putString(key, value).apply()

    /** solo: reads this screen | screen: shows what others send | reader: reads here, shows on the TV */
    var task: String get() = text("task", if (context.packageManager.hasSystemFeature(PackageManager.FEATURE_LEANBACK)) "screen" else "solo"); set(v) = put("task", v)
    var style: String get() = text("style", "soft"); set(v) = put("style", v)
    var place: String get() = text("stand", "below"); set(v) = put("stand", v)
    /** How far the Turkish was dragged from its usual place, or where it stands when fixed (see Place). */
    var move: Float get() = prefs.getFloat("move", 0f); set(v) = prefs.edit().putFloat("move", v).apply()
    val placeNow: Place get() = Place.saved(place, move)
    /** On a screen that waits for a laptop: BAŞLAT was pressed. */
    var playing: Boolean get() = prefs.getBoolean("playing", false); set(v) = prefs.edit().putBoolean("playing", v).apply()
    /** Everything the laptop translates, or only what is said. */
    var all: Boolean get() = prefs.getBoolean("all", true); set(v) = prefs.edit().putBoolean("all", v).apply()
    /** Her şeyi çevir on the phone that reads the PS5: the whole screen is translated all the time, not only on a press. */
    var wholeAlways: Boolean get() = prefs.getBoolean("wholeAlways", false); set(v) = prefs.edit().putBoolean("wholeAlways", v).apply()
    var english: Boolean get() = prefs.getBoolean("english", false); set(v) = prefs.edit().putBoolean("english", v).apply()
    /** In "Okuyucu" the phone's screen turns black when the PS5's picture first comes. */
    var dimOnStart: Boolean get() = prefs.getBoolean("dimOnStart", true); set(v) = prefs.edit().putBoolean("dimOnStart", v).apply()
    /** The evening reminder of the Öğren page; off until the player turns it on. */
    var remind: Boolean get() = prefs.getBoolean("remind", false); set(v) = prefs.edit().putBoolean("remind", v).apply()
    /** Whether the player was asked once, at the first goal met, if the evening reminder may come. */
    var remindAsked: Boolean get() = prefs.getBoolean("remind_asked", false); set(v) = prefs.edit().putBoolean("remind_asked", v).apply()
    /** Dublaj: off | device | gemini (DubText); the Turkish of spoken lines read aloud. */
    var dub: String get() = text("dub", DubText.OFF); set(v) = put("dub", v)
    /** normal | fast | faster; "Hızlı" chosen in 2.0 or 2.1 (dubFast) stays fast. */
    var dubSpeed: String get() = prefs.getString("dubSpeed", null) ?: if (prefs.getBoolean("dubFast", false)) "fast" else "normal"
        set(v) = put("dubSpeed", v)
    /** many: each character its own voice | one */
    var dubVoices: String get() = text("dubVoices", "many"); set(v) = put("dubVoices", v)
    var size: Int get() = prefs.getInt("size", 100); set(v) = prefs.edit().putInt("size", v).apply()
    /** The colours of the Turkish in its dark box (see TalkColors); the notebook paper keeps its own pens. */
    var textColor: String get() = text("textColor", TalkColors.TEXT); set(v) = put("textColor", v)
    var nameColor: String get() = text("nameColor", TalkColors.NAME); set(v) = put("nameColor", v)
    var boxColor: String get() = text("boxColor", TalkColors.BOX); set(v) = put("boxColor", v)
    var game: String get() = text("game", ""); set(v) = put("game", v)
    var area: String get() = text("area", "low"); set(v) = put("area", v)
    var method: String get() = text("method", "plain"); set(v) = put("method", v)
    /** ps5: the picture straight from the PS5 (phone build) | screen: a recording of this screen */
    var source: String get() = text("source", if (NativeBridge.available) "ps5" else "screen"); set(v) = put("source", v)
    var watch: Boolean get() = prefs.getBoolean("watch", false); set(v) = prefs.edit().putBoolean("watch", v).apply()
    var key: Int get() = prefs.getInt("key", 0); set(v) = prefs.edit().putInt("key", v).apply()
    var geminiKey: String get() = text("gemini", ""); set(v) = put("gemini", v)
    /** What trying the key told last (GeminiCheck.verdict); "" when it was not tried since it was saved. */
    var geminiCheck: String get() = text("geminiCheck", ""); set(v) = put("geminiCheck", v)
    /** phone: this device translates as CouchSubs does | gemini | laptop; this device steps in when they cannot. */
    var translator: String get() = text("translator", "phone"); set(v) = put("translator", v)
    /** Where Öğren's word meanings come from: "gemini" (the teacher, reads the line) or "phone"; at first as the translator. */
    var meanings: String get() = text("meanings", if (translator == "gemini") "gemini" else "phone"); set(v) = put("meanings", v)
    var laptop: String get() = text("laptop", ""); set(v) = put("laptop", v)          // address:port
    var laptopToken: String get() = text("laptopToken", ""); set(v) = put("laptopToken", v)
    var laptopName: String get() = text("laptopName", ""); set(v) = put("laptopName", v)
    var tv: String get() = text("tv", ""); set(v) = put("tv", v)                      // address:port
    var tvCode: String get() = text("tvCode", ""); set(v) = put("tvCode", v)
    var tvName: String get() = text("tvName", ""); set(v) = put("tvName", v)
    var filmSeen: Long get() = prefs.getLong("film", 0); set(v) = prefs.edit().putLong("film", v).apply()

    /** The four digits others need before they may write on this screen. */
    val code: String get() = text("code", "").ifEmpty {
        "%04d".format(java.security.SecureRandom().nextInt(10000)).also { put("code", it) }
    }

    val deviceName: String get() = Build.MANUFACTURER.replaceFirstChar { it.uppercase() } + " " + Build.MODEL

    /** Top and bottom of the part of the picture that is read. */
    val band: Pair<Float, Float> get() = when (area) {
        "lower" -> 0.74f to 1f
        "wide" -> 0.45f to 1f
        else -> 0.58f to 1f
    }

    val packsFolder: File get() = File(context.filesDir, "packs").apply { mkdirs() }

    /** The packs that came with the app and those the laptop sent. */
    fun packs(): List<GamePack> {
        val shipped = (context.assets.list("") ?: emptyArray()).filter { it.endsWith(".json") }.map { name ->
            context.assets.open(name).use { it.readBytes().toString(Charsets.UTF_8) }
        }
        val sent = (packsFolder.listFiles() ?: emptyArray()).filter { it.extension == "json" }.map { it.readText() }
        return (shipped + sent).flatMap { GamePack.parseAll(it) }
            .groupBy { it.game }.map { (_, same) -> same.reduce { a, b -> a + b } }.filter { it.game.isNotEmpty() }.sortedBy { it.game }
    }

    fun savePack(game: String, json: String, patch: String) {
        val name = squeeze(game).ifEmpty { "oyun" }
        packsFolder.resolve("$name.json").writeText(json)
        packsFolder.resolve("$name.patch").apply { if (patch.isEmpty()) delete() else writeText(patch) }
    }

    /** The texts of the chosen game; a patch is large, so it is read only here. */
    fun pack(): GamePack {
        val pack = packs().firstOrNull { it.game == game } ?: return GamePack()
        val patch = packsFolder.resolve("${squeeze(game).ifEmpty { "oyun" }}.patch")
        return if (patch.exists()) pack.with(PatchTexts(PatchTexts.parse(patch.readText()))) else pack
    }
}
