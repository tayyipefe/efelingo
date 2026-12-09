// SPDX-License-Identifier: AGPL-3.0-only
// The iPhone's side of Luma.toArgb of the Android app: its decoder gives full-range brightness and colour planes.
import Foundation

/// The colour of one pixel of the PS5 picture, from its brightness (Y) and colour (Cb, Cr), full range, BT.709.
public enum FrameColour {
    public static func argb(_ y: Int, _ cb: Int, _ cr: Int) -> UInt32 {
        let l = Float(y)
        let u = Float(cb - 128)
        let v = Float(cr - 128)
        func level(_ value: Float) -> UInt32 { UInt32(min(max(value.rounded(), 0), 255)) }
        let r = level(l + 1.5748 * v)
        let g = level(l - 0.1873 * u - 0.4681 * v)
        let b = level(l + 1.8556 * u)
        return 0xFF00_0000 | r << 16 | g << 8 | b
    }
}
