// SPDX-License-Identifier: AGPL-3.0-only
// The choices of PatchPainter.draw (Patches.kt) of the Android app, for the iPhone's own drawing.
import Foundation

/// How the Turkish of one text of the PS5 screen looks: what lies behind it and the colour and size of its letters.
public enum PatchLook {
    /// Near black letters on a light game.
    public static let DARK: UInt32 = 0xFF14_161A
    private static let OPAQUE: UInt32 = 0xFF00_0000

    /// The light of a colour as people see it (0 black, 1 white), as Android's Color.luminance.
    public static func luminance(_ color: UInt32) -> Double {
        func linear(_ shift: UInt32) -> Double {
            let c = Double((color >> shift) & 0xFF) / 255
            return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4)
        }
        return 0.2126 * linear(16) + 0.7152 * linear(8) + 0.0722 * linear(0)
    }

    /// The English is wiped with the colours over and under it (when there is no blur).
    public static func wipes(_ patch: Patch, english: Bool = false) -> Bool {
        !english && patch.blur == nil && patch.top.count >= 2 && patch.top.count == patch.bottom.count
    }

    /// The colour the letters stand on; with `english` the plain box of the English.
    public static func behind(_ patch: Patch, english: Bool = false) -> UInt32 {
        if !english, let blur = patch.blur { return blur.average() }
        if wipes(patch, english: english) { return Backdrop.middle(patch.top + patch.bottom) }
        return patch.background | OPAQUE
    }

    /// The game's own letter colour when it reads on the background; otherwise white or near black.
    public static func letters(_ patch: Patch, english: Bool = false) -> UInt32 {
        let under = luminance(behind(patch, english: english))
        if wipes(patch, english: english), let ink = patch.ink, abs(luminance(ink | OPAQUE) - under) >= 0.3 { return ink | OPAQUE }
        return under < 0.4 ? 0xFFFF_FFFF : DARK
    }

    /// The controller's buttons in the Turkish ("R3", "✕"): amber on light letters, a deep amber on dark ones.
    public static func buttons(_ patch: Patch, english: Bool = false) -> UInt32 {
        luminance(letters(patch, english: english)) > 0.5 ? 0xFFFF_B230 : 0xFFA3_480A
    }

    /// The letters' height as a share of the picture's height: the game's own, never huge.
    public static func letterShare(_ patch: Patch) -> Float {
        patch.lineHeight > 0 ? min(patch.lineHeight * 0.88, 0.06) : min(patch.box.h, 0.05)
    }
}
