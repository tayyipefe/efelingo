// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/play/PlayStore.kt.
import EfelingoCore
import Foundation
import Security

/// What the iPhone keeps for the PS5 link, in the app's own folder (play.json, locked while the phone is locked after a
/// start): the PSN account ID (base64) and the pairing with the PS5 (its keys). Nothing of it goes to the log or the
/// screen. The file is written whole each time, so a crash mid-write leaves the old one.
final class PlayStore {
    private let file: URL
    private let lock = NSLock()
    private var data: [String: Any]

    init() {
        let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        file = folder.appendingPathComponent("play.json")
        data = (try? Data(contentsOf: file)).flatMap { (try? JSONSerialization.jsonObject(with: $0)) as? [String: Any] } ?? [:]
    }

    var accountId: [UInt8]? {
        get { lock.lock(); defer { lock.unlock() }; return Psn.accountIdFromBase64(data["accountId"] as? String) }
        set { change { $0["accountId"] = newValue.map(Psn.accountIdText) } }
    }

    /// The pairing with the PS5; a moved PS5 is saved again with its new address.
    var console: RegisteredConsole? {
        get {
            lock.lock(); defer { lock.unlock() }
            return (data["console"] as? [String: Any]).flatMap { RegisteredConsole.from(json: $0) }
        }
        set { change { $0["console"] = newValue?.json } }
    }

    /// Drops everything kept for the PS5 link.
    func forget() { change { $0.removeAll() } }

    private func change(_ edit: (inout [String: Any]) -> Void) {
        lock.lock(); defer { lock.unlock() }
        edit(&data)
        guard let bytes = try? JSONSerialization.data(withJSONObject: data) else { return }
        try? bytes.write(to: file, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
    }
}

/// The choices of the person, kept in the app's settings on this iPhone only.
final class Settings {
    private let defaults = UserDefaults.standard

    /// "phone" (Apple's translation in the iPhone) or "gemini".
    var translator: String {
        get { defaults.string(forKey: "translator") ?? (AppleEngine.supported ? "phone" : "gemini") }
        set { defaults.set(newValue, forKey: "translator") }
    }
    /// Where Öğren's word meanings come from: "gemini" (the teacher, reads the line) or "phone"; at first as the translator.
    var meanings: String {
        get { defaults.string(forKey: "meanings") ?? (translator == "gemini" ? "gemini" : "phone") }
        set { defaults.set(newValue, forKey: "meanings") }
    }
    /// The player's own Gemini key, in the iPhone's Keychain (this device only, readable while it is unlocked); never
    /// shown, never logged.
    var geminiKey: String {
        get { Keychain.read("geminiKey") ?? "" }
        set {
            Keychain.write("geminiKey", newValue.trimmingCharacters(in: .whitespacesAndNewlines))
            defaults.removeObject(forKey: "geminiKey")
        }
    }
    /// The television: "address:port", "" when none (the Turkish then stands on the iPhone only).
    var tv: String {
        get { defaults.string(forKey: "tv") ?? "" }
        set { defaults.set(newValue, forKey: "tv") }
    }
    var tvName: String {
        get { defaults.string(forKey: "tvName") ?? "" }
        set { defaults.set(newValue, forKey: "tvName") }
    }
    /// The 4-digit code on the television's screen.
    var tvCode: String {
        get { defaults.string(forKey: "tvCode") ?? "" }
        set { defaults.set(newValue.trimmingCharacters(in: .whitespacesAndNewlines), forKey: "tvCode") }
    }
    /// The part of the picture that is read: "low" (usual), "lower" or "wide".
    var area: String {
        get { defaults.string(forKey: "area") ?? "low" }
        set { defaults.set(newValue, forKey: "area") }
    }

    /// The game chosen on "Oyun seç" (its name in games.json); "" is every game.
    var game: String {
        get { defaults.string(forKey: "game") ?? "" }
        set { defaults.set(newValue, forKey: "game") }
    }

    /// Her şeyi çevir: false is "Basınca" (the whole screen only on Ekranı çevir), true is "Her zaman" (by itself).
    var wholeAlways: Bool {
        get { defaults.bool(forKey: "wholeAlways") }
        set { defaults.set(newValue, forKey: "wholeAlways") }
    }

    /// The evening reminder of the Öğren page, off until the person turns it on.
    var remind: Bool {
        get { defaults.bool(forKey: "remind") }
        set {
            defaults.set(newValue, forKey: "remind")
            remindAsked = true
        }
    }

    /// Whether the person was asked once about the evening reminder, or turned it on or off themself.
    var remindAsked: Bool {
        get { defaults.bool(forKey: "remind_asked") }
        set { defaults.set(newValue, forKey: "remind_asked") }
    }

    /// Dublaj: "off", "device" (the iPhone's Turkish voice) or "gemini" (Google's voice), as on Android.
    var dub: String {
        get { defaults.string(forKey: "dub") ?? DubText.OFF }
        set { defaults.set(newValue, forKey: "dub") }
    }
    /// normal | fast | faster; "Hızlı" chosen in 0.11 or 0.12 (dubFast) stays fast.
    var dubSpeed: String {
        get { defaults.string(forKey: "dubSpeed") ?? (defaults.bool(forKey: "dubFast") ? "fast" : "normal") }
        set { defaults.set(newValue, forKey: "dubSpeed") }
    }
    /// "many": each character its own voice | "one"
    var dubVoices: String {
        get { defaults.string(forKey: "dubVoices") ?? "many" }
        set { defaults.set(newValue, forKey: "dubVoices") }
    }

    /// The screen turns black at the PS5's first picture (a touch wakes it), as "Başlayınca karart" on Android.
    var dimOnStart: Bool {
        get { defaults.object(forKey: "dimOnStart") as? Bool ?? true }
        set { defaults.set(newValue, forKey: "dimOnStart") }
    }

    /// How the Turkish looks on the television (the Görünüm page), kept as on Android.
    var tvLook: TvLook {
        get {
            TvLook(place: Place.saved(defaults.string(forKey: "stand") ?? "below", Float(defaults.object(forKey: "move") as? Double ?? 0)),
                   size: Placing.sized(defaults.object(forKey: "size") as? Int ?? 100),
                   style: defaults.string(forKey: "style") ?? "soft",
                   english: defaults.object(forKey: "english") as? Bool ?? false,
                   text: defaults.string(forKey: "textColor") ?? TalkColors.TEXT,
                   name: defaults.string(forKey: "nameColor") ?? TalkColors.NAME,
                   box: defaults.string(forKey: "boxColor") ?? TalkColors.BOX)
        }
        set {
            defaults.set(newValue.place.kind, forKey: "stand")
            defaults.set(Double(newValue.place.move), forKey: "move")
            defaults.set(newValue.size, forKey: "size")
            defaults.set(newValue.style, forKey: "style")
            defaults.set(newValue.english, forKey: "english")
            defaults.set(newValue.text, forKey: "textColor")
            defaults.set(newValue.name, forKey: "nameColor")
            defaults.set(newValue.box, forKey: "boxColor")
        }
    }

    /// Top and bottom of the part of the picture that is read.
    var band: (top: Float, bottom: Float) {
        switch area {
        case "lower": return (0.74, 1)
        case "wide": return (0.45, 1)
        default: return (0.58, 1)
        }
    }
}

/// The place, size and colours of the Turkish on the television.
struct TvLook: Equatable {
    var place: Place
    var size: Int
    var style: String
    var english: Bool
    var text: String
    var name: String
    var box: String

    var paper: Bool { style == TalkColors.PAPER }
    var follows: Bool { place.kind == "below" || place.kind == "above" }

    /// What goes to the television with every line.
    var sent: Look { Look(size: size, style: style, english: english, text: text, name: name, box: box) }
}

/// A secret of the person (the Gemini key) in the Keychain: it stays on this iPhone and is not in a backup.
private enum Keychain {
    private static let service = "com.efe.efelingo"

    private static func query(_ account: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: account]
    }

    static func read(_ account: String) -> String? {
        var ask = query(account)
        ask[kSecReturnData as String] = true
        ask[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        guard SecItemCopyMatching(ask as CFDictionary, &item) == errSecSuccess, let data = item as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    /// An empty value deletes the secret.
    static func write(_ account: String, _ value: String) {
        SecItemDelete(query(account) as CFDictionary)
        guard !value.isEmpty else { return }
        var add = query(account)
        add[kSecValueData as String] = Data(value.utf8)
        add[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        let status = SecItemAdd(add as CFDictionary, nil)
        if status != errSecSuccess { logger.warning("Gemini anahtarı saklanamadı (\(status))") }
    }
}
