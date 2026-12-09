// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of Blur.kt of the Android app.
import Foundation

/// A small picture of a place of the game, every cell the average colour of its piece: drawn big and soft behind the
/// Turkish, it is the game there, blurred, with the English only a smear. `rgb` holds three bytes a cell, row by row.
public struct Blur: Equatable {
    public let width: Int
    public let height: Int
    public let rgb: [UInt8]

    /// Most cells of the blur of one text: a few hundred bytes.
    public static let WIDEST = 32
    public static let TALLEST = 12
    /// The blur of a whole frame behind a subtitle.
    public static let SHEET_WIDE = 80
    public static let SHEET_TALL = 45

    public init(_ width: Int, _ height: Int, _ rgb: [UInt8]) {
        precondition(width > 0 && height > 0 && rgb.count == 3 * width * height)
        self.width = width
        self.height = height
        self.rgb = rgb
    }

    public func color(_ x: Int, _ y: Int) -> UInt32 {
        let i = 3 * (min(max(y, 0), height - 1) * width + min(max(x, 0), width - 1))
        return 0xFF00_0000 | UInt32(rgb[i]) << 16 | UInt32(rgb[i + 1]) << 8 | UInt32(rgb[i + 2])
    }

    public func average() -> UInt32 {
        let cells = width * height
        func part(_ k: Int) -> UInt32 {
            var sum = 0
            for n in 0..<cells { sum += Int(rgb[3 * n + k]) }
            return UInt32((sum + cells / 2) / cells)
        }
        return 0xFF00_0000 | part(0) << 16 | part(1) << 8 | part(2)
    }

    public func encode() -> String { Data(rgb).base64EncodedString() }

    /// The picture `scale` times bigger, each cell running smoothly into the next, then blurred `radius` pixels more:
    /// its width and its ARGB pixels.
    public func soft(scale: Int, radius: Int) -> (width: Int, pixels: [UInt32]) {
        let w = width * scale
        let h = height * scale
        var parts = [[Float]](repeating: [Float](repeating: 0, count: w * h), count: 3)
        for y in 0..<h {
            let gy = min(max((Float(y) + 0.5) / Float(scale) - 0.5, 0), Float(height - 1))
            let y0 = Int(gy.rounded(.down))
            let y1 = min(y0 + 1, height - 1)
            let ty = gy - Float(y0)
            for x in 0..<w {
                let gx = min(max((Float(x) + 0.5) / Float(scale) - 0.5, 0), Float(width - 1))
                let x0 = Int(gx.rounded(.down))
                let x1 = min(x0 + 1, width - 1)
                let tx = gx - Float(x0)
                for k in 0..<3 {
                    func at(_ cx: Int, _ cy: Int) -> Float { Float(rgb[3 * (cy * width + cx) + k]) }
                    let top = at(x0, y0) + (at(x1, y0) - at(x0, y0)) * tx
                    let bottom = at(x0, y1) + (at(x1, y1) - at(x0, y1)) * tx
                    parts[k][y * w + x] = top + (bottom - top) * ty
                }
            }
        }
        for k in 0..<3 {
            Self.box(&parts[k], w, h, radius, across: true)
            Self.box(&parts[k], w, h, radius, across: false)
        }
        let pixels = (0..<(w * h)).map { i in
            0xFF00_0000 | Self.level(parts[0][i]) << 16 | Self.level(parts[1][i]) << 8 | Self.level(parts[2][i])
        }
        return (w, pixels)
    }

    /// Nil for anything that is not `width` cells a row of three bytes each, or is bigger than allowed.
    public static func decode(_ width: Int, _ text: String?, widest: Int = WIDEST, tallest: Int = TALLEST) -> Blur? {
        guard let text, !text.isEmpty, width >= 1, width <= widest, let data = Data(base64Encoded: text) else { return nil }
        let bytes = [UInt8](data)
        if bytes.isEmpty || bytes.count % (3 * width) != 0 { return nil }
        let height = bytes.count / (3 * width)
        return (1...tallest).contains(height) ? Blur(width, height, bytes) : nil
    }

    /// `region` of a picture of `width` x `height` (`pixel` gives an ARGB colour), in `cols` x `rows` averaged cells.
    public static func of(_ pixel: (Int, Int) -> UInt32, width: Int, height: Int, region: Box, cols: Int, rows: Int) -> Blur {
        var out = [UInt8](repeating: 0, count: 3 * cols * rows)
        for j in 0..<rows {
            let (y0, y1) = span(region.y + region.h * Float(j) / Float(rows), region.y + region.h * Float(j + 1) / Float(rows), height)
            let sy = max(1, (y1 - y0) / 4)
            for i in 0..<cols {
                let (x0, x1) = span(region.x + region.w * Float(i) / Float(cols), region.x + region.w * Float(i + 1) / Float(cols), width)
                let sx = max(1, (x1 - x0) / 4)
                var r = 0, g = 0, b = 0, n = 0
                var y = y0
                while y < y1 {
                    var x = x0
                    while x < x1 {
                        let c = pixel(x, y)
                        r += Int((c >> 16) & 0xFF)
                        g += Int((c >> 8) & 0xFF)
                        b += Int(c & 0xFF)
                        n += 1
                        x += sx
                    }
                    y += sy
                }
                let o = 3 * (j * cols + i)
                out[o] = UInt8((r + n / 2) / n)
                out[o + 1] = UInt8((g + n / 2) / n)
                out[o + 2] = UInt8((b + n / 2) / n)
            }
        }
        return Blur(cols, rows, out)
    }

    /// Where the blur of a text is taken: its place, with room around it and on the right for a longer Turkish.
    public static func around(_ box: Box, lineHeight: Float) -> Box {
        let line = lineHeight > 0 ? lineHeight : box.h
        let pad = 0.5 * line
        let left = clamp(box.x - pad, 0, 1)
        let top = clamp(box.y - 0.2 * box.h - pad, 0, 1)
        let right = clamp(box.right + max(0.25 * box.w, 0.06) + pad, left, 1)
        let bottom = clamp(box.bottom + 0.2 * box.h + pad, top, 1)
        return Box(left, top, right - left, bottom - top)
    }

    /// Cells about a third of a line tall: the letters melt, the colours stay.
    public static func cells(_ region: Box, lineHeight: Float, width: Int, height: Int) -> (cols: Int, rows: Int) {
        let line = (lineHeight > 0 ? lineHeight : region.h / 3) * Float(height)
        let cell = max(2, line / 3)
        let cols = Int(min(max((region.w * Float(width) / cell).rounded(.up), 2), Float(WIDEST)))
        let rows = Int(min(max((region.h * Float(height) / cell).rounded(.up), 2), Float(TALLEST)))
        return (cols, rows)
    }

    private static func clamp(_ value: Float, _ low: Float, _ high: Float) -> Float { min(max(value, low), high) }

    /// From a share to a pixel range of at least one pixel inside the picture.
    private static func span(_ from: Float, _ to: Float, _ size: Int) -> (Int, Int) {
        let a = min(max(Int((from * Float(size)).rounded(.down)), 0), size - 1)
        let b = min(max(Int((to * Float(size)).rounded(.down)), a + 1), size)
        return (a, b)
    }

    private static func level(_ value: Float) -> UInt32 { UInt32(min(max(value.rounded(), 0), 255)) }

    /// A box blur of `part` along its rows (`across`) or its columns; the edges average what they have.
    private static func box(_ part: inout [Float], _ w: Int, _ h: Int, _ radius: Int, across: Bool) {
        if radius <= 0 { return }
        let length = across ? w : h
        let lines = across ? h : w
        var line = [Float](repeating: 0, count: length)
        for l in 0..<lines {
            for p in 0..<length { line[p] = part[across ? l * w + p : p * w + l] }
            for p in 0..<length {
                let a = max(0, p - radius)
                let b = min(length - 1, p + radius)
                var sum: Float = 0
                for q in a...b { sum += line[q] }
                part[across ? l * w + p : p * w + l] = sum / Float(b - a + 1)
            }
        }
    }
}
