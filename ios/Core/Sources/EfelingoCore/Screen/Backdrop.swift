// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of Backdrop.kt of the Android app, and of EyeService.around().
import Foundation

/// What lies behind an English text of the game, for its Turkish: the colours just above and just below it, from left
/// to right, to wipe the English with, and the colour of its letters. `pixel` gives an ARGB colour of the picture.
public enum Backdrop {
    public static let STEPS = 12
    private static let ACROSS = 24
    private static let DOWN = 8
    private static let STANDS_OUT = 90

    public static func edges(_ pixel: (Int, Int) -> UInt32, width: Int, height: Int, box: Box) -> (top: [UInt32], bottom: [UInt32]) {
        let above = inside(Int(box.y * Float(height)) - 2, height)
        let below = inside(Int(box.bottom * Float(height)) + 2, height)
        func row(_ y: Int) -> [UInt32] {
            (0..<STEPS).map { n in
                let x = inside(Int((box.x + box.w * (Float(n) + 0.5) / Float(STEPS)) * Float(width)), width)
                return middle([x - 1, x, x + 1].map { pixel(inside($0, width), y) })
            }
        }
        return (row(above), row(below))
    }

    /// The letters' colour: the samples farthest from the background around them; nil when no letters stand out.
    public static func ink(_ pixel: (Int, Int) -> UInt32, width: Int, height: Int, box: Box, top: [UInt32], bottom: [UInt32])
        -> UInt32? {
        if top.count != STEPS || bottom.count != STEPS { return nil }
        var samples: [(color: UInt32, far: Int)] = []
        samples.reserveCapacity(ACROSS * DOWN)
        for j in 0..<DOWN {
            for i in 0..<ACROSS {
                let fx = (Float(i) + 0.5) / Float(ACROSS)
                let fy = (Float(j) + 0.5) / Float(DOWN)
                let x = inside(Int((box.x + fx * box.w) * Float(width)), width)
                let y = inside(Int((box.y + fy * box.h) * Float(height)), height)
                let n = min(max(Int(fx * Float(STEPS)), 0), STEPS - 1)
                let color = pixel(x, y)
                samples.append((color, distance(color, mix(top[n], bottom[n], fy))))
            }
        }
        // the farthest fifth, the earlier one first among equals (as Kotlin's sortedByDescending)
        let far = samples.enumerated().sorted { a, b in
            a.element.far == b.element.far ? a.offset < b.offset : a.element.far > b.element.far
        }.prefix(max(1, samples.count / 5)).map(\.element)
        if far[far.count / 2].far < STANDS_OUT { return nil }
        return middle(far.map(\.color))
    }

    /// Each part (red, green, blue) on its own: its middle value; always opaque.
    public static func middle(_ colors: [UInt32]) -> UInt32 {
        if colors.isEmpty { return 0xFF00_0000 }
        func part(_ shift: UInt32) -> UInt32 { colors.map { ($0 >> shift) & 0xFF }.sorted()[colors.count / 2] }
        return 0xFF00_0000 | part(16) << 16 | part(8) << 8 | part(0)
    }

    /// The colour next to a text: the middle of the colours just over and under it.
    public static func around(_ pixel: (Int, Int) -> UInt32, width: Int, height: Int, box: Box) -> UInt32 {
        let y0 = Int(box.y * Float(height)) - 2
        let y1 = Int(box.bottom * Float(height)) + 2
        var spots: [UInt32] = []
        for n in 0...12 {
            let x = inside(Int((box.x + box.w * Float(n) / 12) * Float(width)), width)
            for y in [y0, y1] { spots.append(pixel(x, inside(y, height))) }
        }
        return middle(spots)
    }

    private static func inside(_ value: Int, _ size: Int) -> Int { min(max(value, 0), size - 1) }

    private static func mix(_ a: UInt32, _ b: UInt32, _ t: Float) -> UInt32 {
        func part(_ shift: UInt32) -> UInt32 {
            let pa = Float((a >> shift) & 0xFF)
            let pb = Float((b >> shift) & 0xFF)
            return UInt32(max(0, Int(pa + (pb - pa) * t)))
        }
        return 0xFF00_0000 | part(16) << 16 | part(8) << 8 | part(0)
    }

    private static func distance(_ a: UInt32, _ b: UInt32) -> Int {
        func part(_ c: UInt32, _ shift: UInt32) -> Int { Int((c >> shift) & 0xFF) }
        return abs(part(a, 16) - part(b, 16)) + abs(part(a, 8) - part(b, 8)) + abs(part(a, 0) - part(b, 0))
    }
}
