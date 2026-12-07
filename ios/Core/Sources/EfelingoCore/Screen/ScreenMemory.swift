// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of ScreenMemory.kt (ScreenMemory, MemoryFiles) of the Android app.
import Foundation

/// Screens of one game translated before, kept on the phone: a screen seen again (the main menu, a map) gets its
/// Turkish at once, in the same places, before the reading has even begun. A screen is known by its small gray picture
/// (cells, as ChangeWatch sees it); the longest unused one goes when there are `most`.
public final class ScreenMemory {
    private struct Seen {
        let print: [UInt8]
        var patches: [Patch]
        var used: Int64
    }

    public static let MOST = 150
    private let file: URL?
    private let most: Int
    private let clock: () -> Int64
    private let lock = NSLock()
    private var seen: [Seen] = []

    public init(file: URL?, most: Int = MOST, clock: @escaping () -> Int64 = { Int64(Date().timeIntervalSince1970 * 1000) }) {
        self.file = file
        self.most = most
        self.clock = clock
        load()
    }

    public var size: Int { locked { seen.count } }

    public func find(_ cells: [Float]) -> [Patch]? {
        let print = Self.print(cells)
        return locked {
            guard let i = seen.firstIndex(where: { Self.alike($0.print, print) }) else { return nil }
            seen[i].used = clock()
            return seen[i].patches
        }
    }

    public func keep(_ cells: [Float], _ patches: [Patch]) {
        if patches.isEmpty { return }
        let print = Self.print(cells)
        locked { () -> Void in
            if let i = seen.firstIndex(where: { Self.alike($0.print, print) }) {
                seen[i].used = clock()
                if seen[i].patches == patches { return }       // nothing new to write
                seen[i].patches = patches
            } else {
                seen.append(Seen(print: print, patches: patches, used: clock()))
            }
            trim()
            save()
        }
    }

    public func clear() {
        locked { () -> Void in
            seen.removeAll()
            if let file { try? FileManager.default.removeItem(at: file) }
        }
    }

    private func locked<T>(_ work: () -> T) -> T {
        lock.lock()
        defer { lock.unlock() }
        return work()
    }

    private func trim() {
        while seen.count > most, let oldest = seen.indices.min(by: { seen[$0].used < seen[$1].used }) {
            seen.remove(at: oldest)
        }
    }

    private func load() {
        guard let file, let data = try? Data(contentsOf: file), let text = String(data: data, encoding: .utf8) else { return }
        for line in text.split(separator: "\n") {
            guard let o = (try? JSONSerialization.jsonObject(with: Data(line.utf8))) as? [String: Any],
                  let p = o["p"] as? String, let print = Data(base64Encoded: p) else { continue }
            let patches = Patches.from(o["t"])
            if !patches.isEmpty {
                seen.append(Seen(print: [UInt8](print), patches: patches, used: Int64(Patches.int(o["u"]) ?? 0)))
            }
        }
        trim()
    }

    private func save() {
        guard let file else { return }
        var text = ""
        for s in seen {
            let o: [String: Any] = ["p": Data(s.print).base64EncodedString(), "t": Patches.toJson(s.patches), "u": s.used]
            guard let data = try? JSONSerialization.data(withJSONObject: o) else { continue }
            text += String(decoding: data, as: UTF8.self) + "\n"
        }
        try? FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? Data(text.utf8).write(to: file, options: .atomic)
    }

    public static func print(_ cells: [Float]) -> [UInt8] { cells.map { $0.isNaN ? 0 : UInt8(min(max($0, 0), 255)) } }

    /// The same screen: hardly a place differs much, and on the whole they differ little.
    public static func alike(_ a: [UInt8], _ b: [UInt8]) -> Bool {
        if a.count != b.count || a.isEmpty { return false }
        var far = 0
        var sum = 0
        for i in a.indices {
            let d = abs(Int(a[i]) - Int(b[i]))
            sum += d
            if d > 14 { far += 1 }
        }
        return far <= max(1, a.count / 50) && sum <= 5 * a.count
    }

    /// The file of one game ("" is Her oyun): a plain name whatever the game is called; the same as on Android.
    public static func fileName(_ game: String) -> String {
        var hash: Int32 = 0
        for unit in (game.isEmpty ? "-" : game).utf16 { hash = hash &* 31 &+ Int32(unit) }
        return "screens-" + String(UInt32(bitPattern: hash), radix: 16) + ".jsonl"
    }
}

/// The translations and screens the phone keeps: counted, and cleared on request. The Öğren notebook stays.
public enum MemoryFiles {
    public struct Tally: Equatable {
        public let translations: Int
        public let screens: Int
        public init(translations: Int, screens: Int) {
            self.translations = translations
            self.screens = screens
        }
    }

    private static let CACHES = ["cache.jsonl", "cache-phone.jsonl"]

    public static func tally(_ dir: URL) -> Tally {
        Tally(translations: CACHES.reduce(0) { $0 + lines(dir.appendingPathComponent($1)) },
              screens: screenFiles(dir).reduce(0) { $0 + lines($1) })
    }

    public static func clear(_ dir: URL) {
        for name in CACHES { try? FileManager.default.removeItem(at: dir.appendingPathComponent(name)) }
        for file in screenFiles(dir) { try? FileManager.default.removeItem(at: file) }
    }

    /// The folder of the screen files, under `dir`.
    public static func screens(_ dir: URL) -> URL { dir.appendingPathComponent("screens") }

    private static func screenFiles(_ dir: URL) -> [URL] {
        let names = (try? FileManager.default.contentsOfDirectory(atPath: screens(dir).path)) ?? []
        return names.filter { $0.hasPrefix("screens-") && $0.hasSuffix(".jsonl") }.map { screens(dir).appendingPathComponent($0) }
    }

    private static func lines(_ file: URL) -> Int {
        guard let data = try? Data(contentsOf: file) else { return 0 }
        return data.reduce(0) { $1 == 0x0A ? $0 + 1 : $0 }
    }
}
