// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of Patch (Overlay.kt) and Patches.kt of the Android app.
import Foundation

/// The Turkish of one text of the PS5 screen, where its English stood: `box` is a share of the picture, `background`
/// the colour next to it, `top` and `bottom` the colours over and under it from left to right, `ink` its letters' colour,
/// `blur` the game behind it. Colours are ARGB. `english` stays on the phone.
public struct Patch: Equatable {
    public var turkish: String
    public var box: Box
    public var background: UInt32
    public var english: String
    public var top: [UInt32]
    public var bottom: [UInt32]
    public var ink: UInt32?
    public var lineHeight: Float
    public var blur: Blur?

    public init(_ turkish: String, _ box: Box, _ background: UInt32, english: String = "", top: [UInt32] = [],
                bottom: [UInt32] = [], ink: UInt32? = nil, lineHeight: Float = 0, blur: Blur? = nil) {
        self.turkish = turkish
        self.box = box
        self.background = background
        self.english = english
        self.top = top
        self.bottom = bottom
        self.ink = ink
        self.lineHeight = lineHeight
        self.blur = blur
    }
}

/// The translated texts of a whole screen as they travel from the phone to the television; the English stays behind.
public enum Patches {
    public static let MOST = 60
    public static let LONGEST = 300
    /// How long Ekranı çevir's Turkish stays on the television (seconds).
    public static let WHOLE_SECONDS = 20.0
    private static let EDGES = 2 * Backdrop.STEPS

    /// Colours go as the signed numbers Android reads (opaque white is -1).
    static func number(_ color: UInt32) -> Int { Int(Int32(bitPattern: color)) }

    public static func toJson(_ patches: [Patch]) -> [[String: Any]] {
        patches.map { p in
            var o: [String: Any] = ["turkish": p.turkish, "bg": number(p.background),
                                    "box": [Double(p.box.x), Double(p.box.y), Double(p.box.w), Double(p.box.h)]]
            if !p.top.isEmpty && p.top.count == p.bottom.count {
                o["top"] = p.top.map(number)
                o["bot"] = p.bottom.map(number)
            }
            if let ink = p.ink { o["ink"] = number(ink) }
            if p.lineHeight > 0 { o["lh"] = Double(p.lineHeight) }
            if let blur = p.blur {
                o["blur"] = blur.encode()
                o["bw"] = blur.width
            }
            return o
        }
    }

    public static func from(_ json: Any?) -> [Patch] {
        guard let items = json as? [Any] else { return [] }
        var out: [Patch] = []
        for item in items {
            if out.count == MOST { break }
            guard let o = item as? [String: Any] else { continue }
            let turkish = String((o["turkish"] as? String ?? "").prefix(LONGEST))
            guard let box = box(o["box"]) else { continue }
            if turkish.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { continue }
            let (top, bottom) = edges(o)
            let ink = o["ink"] != nil ? color(o["ink"]) : nil
            let line = Float(double(o["lh"]) ?? 0)
            let blur = Blur.decode(int(o["bw"]) ?? 0, o["blur"] as? String)
            out.append(Patch(turkish, box, color(o["bg"]), top: top, bottom: bottom, ink: ink,
                             lineHeight: line > 0 && line < 0.5 ? line : 0, blur: blur))
        }
        return out
    }

    /// At most EDGES colours a side, the same number on both.
    private static func edges(_ o: [String: Any]) -> ([UInt32], [UInt32]) {
        guard let top = o["top"] as? [Any], let bottom = o["bot"] as? [Any], top.count == bottom.count,
              (2...EDGES).contains(top.count) else { return ([], []) }
        return (top.map(color), bottom.map(color))
    }

    /// Four shares of the picture, each kept inside 0...1.
    private static func box(_ value: Any?) -> Box? {
        guard let values = value as? [Any], values.count == 4 else { return nil }
        let v = values.map { Float(min(max(double($0) ?? 0, 0), 1)) }
        return Box(v[0], v[1], v[2], v[3])
    }

    private static func color(_ value: Any?) -> UInt32 { UInt32(truncatingIfNeeded: int(value) ?? 0) }

    static func double(_ value: Any?) -> Double? {
        if let d = value as? Double { return d.isFinite ? d : nil }
        if let i = value as? Int { return Double(i) }
        if let n = value as? NSNumber { return n.doubleValue.isFinite ? n.doubleValue : nil }
        return nil
    }

    static func int(_ value: Any?) -> Int? {
        if let i = value as? Int { return i }
        guard let d = double(value), abs(d) < 9e15 else { return nil }
        return Int(d)
    }
}
