// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/play/PlayStore.kt.
import EfelingoCore
import Foundation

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
    /// The player's own Gemini key; never shown in full, never logged.
    var geminiKey: String {
        get { defaults.string(forKey: "geminiKey") ?? "" }
        set { defaults.set(newValue.trimmingCharacters(in: .whitespacesAndNewlines), forKey: "geminiKey") }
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

    /// Top and bottom of the part of the picture that is read.
    var band: (top: Float, bottom: Float) {
        switch area {
        case "lower": return (0.74, 1)
        case "wide": return (0.45, 1)
        default: return (0.58, 1)
        }
    }
}
