// SPDX-License-Identifier: AGPL-3.0-only
import Foundation

/// The last few lines said in the game, given to Gemini so that "he", "it" and the tone are understood, as
/// talk_context.py on the computer and TalkContext.kt on the Android phone. Only lines of talks go in, never menus or
/// the line itself; it lives in memory only and starts empty with every game and every start.
public final class TalkContext {
    public static let MOST_LINES = 4
    public static let MOST_CHARS = 500
    public static let FEWEST_WORDS = 2
    public static let HEAD = "Önceki satırlar (yalnız bağlam için; bunları çevirme, cevaba katma):"

    private var kept: [String] = []
    private var game: String?
    private let lock = NSLock()

    public init() {}

    /// Another game than the last one: the talk begins anew.
    public func follow(game: String) {
        lock.lock(); defer { lock.unlock() }
        if self.game != game { kept.removeAll() }
        self.game = game
    }

    public func add(_ text: String) {
        // a single word ("OK", "Continue") or a button says nothing about the talk
        let words = text.split(whereSeparator: { $0.isWhitespace }).filter { word in
            word.filter(\.isLetter).count >= 2
                && ButtonNames.button(String(word).trimmingCharacters(in: CharacterSet(charactersIn: "[]"))) == nil
        }
        guard words.count >= Self.FEWEST_WORDS else { return }
        let key = squeeze(text)
        lock.lock(); defer { lock.unlock() }
        // the same line again, or a line that grew from it ("We need to" -> "We need to find the boat.")
        kept.removeAll { key.hasPrefix(squeeze($0)) }
        kept.append(text.trimmed)
        if kept.count > Self.MOST_LINES { kept.removeFirst(kept.count - Self.MOST_LINES) }
    }

    /// The newest lines that fit in MOST_CHARS, without the ones being translated now.
    public func lines(leaving: [String] = []) -> [String] {
        let left = Set(leaving.map(squeeze))
        lock.lock()
        let found = kept.filter { !left.contains(squeeze($0)) }
        lock.unlock()
        var out: [String] = []
        var room = Self.MOST_CHARS
        for line in found.reversed() {
            if line.count > room { break }
            out.insert(line, at: 0)
            room -= line.count
        }
        return out
    }

    public func clear() {
        lock.lock(); defer { lock.unlock() }
        kept.removeAll()
    }

    /// The question: the earlier lines apart from what is to be translated.
    public static func question(_ asked: String, _ lines: [String]) -> String {
        lines.isEmpty ? asked : ([HEAD] + lines.map { "- \($0)" } + ["Çevrilecek liste:", asked]).joined(separator: "\n")
    }
}
