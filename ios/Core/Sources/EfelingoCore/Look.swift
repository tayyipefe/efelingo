// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of Place.kt, Placing.kt and TalkColors.kt of the Android app: where the Turkish stands on the television,
// how it is dragged there on the drawn television of the Görünüm page, its size and its colours. The television draws
// it; the iPhone only chooses and sends.
import Foundation

private extension Float {
    func clamped(_ low: Float, _ high: Float) -> Float { Swift.min(Swift.max(self, low), high) }
}

/// Where the Turkish stands. All heights are shares of the screen; `move` shifts it, for "fixed" it is the place itself
/// (0 top, 1 bottom).
public struct Place: Equatable {
    public let kind: String
    public let move: Float

    public init(_ kind: String, _ move: Float = 0) {
        self.kind = kind
        self.move = move
    }

    public static let GAP: Float = 0.013
    public static let LOWEST: Float = 0.99
    private static let KINDS: Set<String> = ["below", "above", "fixed"]

    /// The top edge of a text that is `tall`; nil when it would cover the English.
    public func top(_ english: Box?, ceiling: Float?, tall: Float) -> Float? {
        let most = Swift.max(Place.LOWEST - tall, 0)
        let top: Float
        switch kind {
        case "fixed":
            return move.clamped(0, 1) * Swift.max(1 - tall, 0)
        case "top":
            top = 0.06
        case "bottom":
            top = most
        case "below":
            if let english {
                let under = english.bottom + Place.GAP + move
                if under > most { return nil }
                top = under
            } else {
                top = most + Swift.min(move, 0)
            }
        default:
            let edge = english.map { Swift.min($0.y, ceiling ?? $0.y) - Place.GAP } ?? 0.93
            top = edge - tall + move
        }
        return top.clamped(0, most)
    }

    /// The place kept on this device; the old "En üst" and "En alt" choices are fixed places now.
    public static func saved(_ kind: String, _ move: Float) -> Place {
        switch kind {
        case "top": return Place("fixed", 0)
        case "bottom": return Place("fixed", 1)
        default: return Place(kind, move)
        }
    }

    /// A place another device sent; nil for an unknown kind.
    public static func sent(_ kind: String, _ move: Double) -> Place? {
        guard KINDS.contains(kind) else { return nil }
        return Place(kind, move.isNaN ? 0 : Float(Swift.min(Swift.max(move, -1), 1)))
    }
}

/// The Görünüm page: the Turkish is dragged on a drawn television and stands there over the game.
public enum Placing {
    public static let SMALLEST = 60
    public static let LARGEST = 180

    /// Where a game's English subtitle usually stands, for the drawn television.
    public static let SAMPLE_ENGLISH = Box(0.2, 0.78, 0.6, 0.05)
    public static let SAMPLE_TURKISH = "CAL: İçimde bu konuda kötü bir his var. Yanımdan ayrılma."
    public static let SAMPLE_ENGLISH_TEXT = "CAL - I have a bad feeling about this. Stay close to me."

    /// The place of a Turkish text `tall` high whose top was left at `top` (shares of the screen). Following, it keeps
    /// that distance under or over the English, never on it and never off the screen; fixed, it stays there.
    public static func dragged(follow: Bool, top: Float, tall: Float, english: Box) -> Place {
        if !follow { return Place("fixed", (top / Swift.max(1 - tall, 0.01)).clamped(0, 1)) }
        if top + tall / 2 < english.centerY {
            let usual = english.y - Place.GAP - tall
            return Place("above", (top - usual).clamped(Swift.min(0, -usual), 0))
        }
        let usual = english.bottom + Place.GAP
        return Place("below", (top - usual).clamped(0, Swift.max(0, Place.LOWEST - tall - usual)))
    }

    /// The Turkish was moved from `place` (its top at `top`) by `by`. Following, one more step where it can go no
    /// further toward the English carries it to the English's other side.
    public static func nudged(_ place: Place, follow: Bool, top: Float, tall: Float, by: Float, english: Box) -> Place {
        let next = dragged(follow: follow, top: top + by, tall: tall, english: english)
        if !follow || next != place { return next }
        if place.kind == "below" && by < 0 && place.move == 0 { return Place("above", 0) }
        if place.kind == "above" && by > 0 && place.move == 0 { return Place("below", 0) }
        return next
    }

    public static func sized(_ size: Int) -> Int {
        Swift.min(Swift.max(Int((Float(size) / 10).rounded()) * 10, SMALLEST), LARGEST)
    }

    public static func sizeName(_ size: Int) -> String {
        switch size {
        case ..<90: return "küçük"
        case ..<115: return "orta"
        case ..<140: return "büyük"
        default: return "çok büyük"
        }
    }

    public static func label(_ kind: String, _ size: Int) -> String {
        let place = kind == "below" || kind == "above" ? "İngilizceyi takip eder" : "Sabit yerde"
        return "\(place), \(sizeName(size))"
    }
}

/// How the sender wants the Turkish to look on the television; what it leaves out, the television's own settings decide.
public struct Look: Equatable {
    public var size: Int?
    public var style: String?
    public var english: Bool?
    public var text: String?
    public var name: String?
    public var box: String?

    public init(size: Int? = nil, style: String? = nil, english: Bool? = nil, text: String? = nil, name: String? = nil,
                box: String? = nil) {
        self.size = size
        self.style = style
        self.english = english
        self.text = text
        self.name = name
        self.box = box
    }

    private static let STYLES: Set<String> = ["soft", "paper"]

    /// The message `body` with this look in it.
    public func into(_ body: [String: Any]) -> [String: Any] {
        var out = body
        if let size { out["size"] = size }
        if let style { out["style"] = style }
        if let english { out["withEnglish"] = english }
        if let text { out["textColor"] = text }
        if let name { out["nameColor"] = name }
        if let box { out["boxColor"] = box }
        return out
    }

    public static func from(_ body: [String: Any]) -> Look {
        let size = (body["size"] as? Int).flatMap { (Placing.SMALLEST...Placing.LARGEST).contains($0) ? $0 : nil }
        let style = (body["style"] as? String).flatMap { STYLES.contains($0) ? $0 : nil }
        let text = (body["textColor"] as? String).flatMap { TalkColors.isText($0) ? $0 : nil }
        let name = (body["nameColor"] as? String).flatMap { TalkColors.isName($0) ? $0 : nil }
        let box = (body["boxColor"] as? String).flatMap { TalkColors.isBox($0) ? $0 : nil }
        return Look(size: size, style: style, english: body["withEnglish"] as? Bool, text: text, name: name, box: box)
    }
}

/// The colours a person gives the Turkish on the Görünüm page: its letters, the speaker's name and the box behind it.
/// Plain ARGB numbers, the same as on Android.
public enum TalkColors {
    public struct Choice: Equatable {
        public let key: String
        public let name: String
    }

    public static let TEXT = "white"
    public static let NAME = "gold"
    public static let BOX = "dark"
    /// No box: the letters get a dark edge so they still read over a bright game.
    public static let NONE = "none"
    /// The game behind the Turkish, blurred; a plain box when that picture is not known.
    public static let BLUR = "blur"
    /// The notebook paper of the "paper" style, offered on the same row as the boxes.
    public static let PAPER = "paper"

    public static let TEXTS = [Choice(key: "white", name: "Beyaz"), Choice(key: "yellow", name: "Sarı"),
                               Choice(key: "cyan", name: "Turkuaz"), Choice(key: "green", name: "Yeşil"),
                               Choice(key: "pink", name: "Pembe")]
    public static let NAMES = [Choice(key: "gold", name: "Altın"), Choice(key: "orange", name: "Turuncu"),
                               Choice(key: "red", name: "Kırmızı"), Choice(key: "cyan", name: "Turkuaz"),
                               Choice(key: "green", name: "Yeşil"), Choice(key: "white", name: "Beyaz")]
    public static let BOXES = [Choice(key: "dark", name: "Koyu"), Choice(key: "black", name: "Siyah"),
                               Choice(key: "navy", name: "Lacivert"), Choice(key: "wine", name: "Bordo"),
                               Choice(key: BLUR, name: "Bulanık"), Choice(key: NONE, name: "Saydam")]
    public static let BACKS = BOXES + [Choice(key: PAPER, name: "Defter")]

    private static func argb(_ a: UInt32, _ r: UInt32, _ g: UInt32, _ b: UInt32) -> UInt32 {
        (a << 24) | (r << 16) | (g << 8) | b
    }

    private static let texts: [String: UInt32] = [
        "white": argb(255, 255, 255, 255), "yellow": argb(255, 0xff, 0xe1, 0x4d), "cyan": argb(255, 0x7f, 0xe7, 0xf2),
        "green": argb(255, 0xa6, 0xec, 0x8f), "pink": argb(255, 0xff, 0xae, 0xd0),
    ]
    private static let names: [String: UInt32] = [
        "gold": argb(255, 0xff, 0xd1, 0x66), "orange": argb(255, 0xff, 0x9f, 0x43), "red": argb(255, 0xff, 0x6b, 0x6b),
        "cyan": argb(255, 0x5c, 0xd6, 0xf0), "green": argb(255, 0x7d, 0xe0, 0x6e), "white": argb(255, 255, 255, 255),
    ]
    private static let boxes: [String: UInt32] = [
        "dark": argb(178, 12, 14, 18), "black": argb(220, 0, 0, 0), "navy": argb(205, 18, 34, 82),
        "wine": argb(205, 82, 18, 34), BLUR: argb(165, 20, 22, 28),
    ]

    public static func text(_ key: String?) -> UInt32 { key.flatMap { texts[$0] } ?? texts[TEXT]! }
    public static func name(_ key: String?) -> UInt32 { key.flatMap { names[$0] } ?? names[NAME]! }
    /// nil for NONE: the Turkish stands on the game with an edge round its letters.
    public static func box(_ key: String?) -> UInt32? {
        if key == NONE { return nil }
        return key.flatMap { boxes[$0] } ?? boxes[BOX]!
    }

    public static func isText(_ key: String?) -> Bool { key.map { texts[$0] != nil } ?? false }
    public static func isName(_ key: String?) -> Bool { key.map { names[$0] != nil } ?? false }
    public static func isBox(_ key: String?) -> Bool { key == NONE || (key.map { boxes[$0] != nil } ?? false) }

    /// The "Arka plan" row's choice: the notebook paper, or the colour of the box.
    public static func back(style: String, box: String) -> String {
        if style == PAPER { return PAPER }
        return isBox(box) ? box : BOX
    }
}
