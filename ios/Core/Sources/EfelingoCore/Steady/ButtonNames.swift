// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/steady/ButtonNames.kt.
import Foundation

/// The controller's buttons in a text (R1, L2, R3, ✕, ○, △, □): in every game they stay as they are, never translated
/// ("R3 Meditate" is "R3 Meditasyon yap", not "tr3 ..."), and they are drawn in a colour of their own.
public enum ButtonNames {
    /// A text split round the buttons in front of its words ("L1 + R1 Spartan Rage"); only `body` is translated.
    public struct Parts: Equatable {
        public let lead: String
        public let body: String
    }

    /// A piece of a text to draw: a button, or the words between buttons.
    public struct Piece: Equatable {
        public let text: String
        public let button: Bool
        public init(_ text: String, _ button: Bool) { self.text = text; self.button = button }
    }

    private static let SHAPES = "✕×✖⨯○◯●□▢◻■△▲"
    private static let bracketIcons = ["[]": "□", "()": "○"]
    private static let joins: Set<String> = ["+", "/", "&"]

    /// A stick or shoulder button, with at most a crumb of its picture stuck to it: "R3", "tR3", "(L2)", "R2:".
    private static let stick = Pattern(#"^[^\p{L}\p{N}]{0,2}\p{Ll}?([RL][1-3])[^\p{L}\p{N}]{0,2}$"#)

    /// Where a button stands in a Turkish text: a stick button (a suffix may follow, "R2'yi"), ✕ written "X", a shape.
    private static let mark = Pattern(#"(?<![\p{L}\p{N}])(?:[RL][1-3](?!\p{N})|X(?![\p{L}\p{N}]))|["# + SHAPES + "]")

    /// The button `token` stands for, written as the games write it; nil for a word.
    public static func button(_ token: String) -> String? {
        if let icon = bracketIcons[token] { return icon }
        if token.count == 1 && (SHAPES.contains(token) || token == "X") { return token }
        return stick.find(token)?[1]
    }

    /// The buttons in front of `text`'s words, and the words. A text that is only buttons has no words.
    public static func split(_ text: String) -> Parts {
        let tokens = text.trimmed.split(whereSeparator: \.isWhitespace).map(String.init)
        var lead: [String] = []
        var taken = 0
        for (n, token) in tokens.enumerated() {
            if let name = button(token) {
                lead.append(name)
                taken = n + 1
            } else if joins.contains(token) && !lead.isEmpty {
                lead.append(token)
            } else {
                break
            }
        }
        while let last = lead.last, joins.contains(last) { lead.removeLast() }
        if lead.isEmpty { return Parts(lead: "", body: text.trimmed) }
        return Parts(lead: lead.joined(separator: " "), body: tokens.dropFirst(taken).joined(separator: " "))
    }

    /// `turkish` with the stick buttons of `english` written as the game writes them ("r2'yi" → "R2'yi", "tr3" → "R3").
    public static func keep(_ english: String, _ turkish: String) -> String {
        var out = turkish
        var done: Set<String> = []
        for token in english.split(whereSeparator: \.isWhitespace) {
            guard let name = button(String(token)), name.count == 2, done.insert(name).inserted else { continue }
            out = Pattern(#"(?<![\p{L}\p{N}])\p{L}?(?i:"# + name + #")(?!\p{N})"#).replace(out, with: name)
        }
        return out
    }

    /// Where the buttons stand in `text`, to give them their own colour.
    public static func marks(_ text: String) -> [Range<String.Index>] {
        mark.regex.matches(in: text, range: NSRange(text.startIndex..., in: text)).compactMap { Range($0.range, in: text) }
    }

    /// `text` in pieces of words and buttons, in order; together they make the text again.
    public static func pieces(_ text: String) -> [Piece] {
        var out: [Piece] = []
        var at = text.startIndex
        for range in marks(text) {
            if range.lowerBound > at { out.append(Piece(String(text[at..<range.lowerBound]), false)) }
            out.append(Piece(String(text[range]), true))
            at = range.upperBound
        }
        if at < text.endIndex || out.isEmpty { out.append(Piece(String(text[at...]), false)) }
        return out
    }
}
