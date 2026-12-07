// SPDX-License-Identifier: AGPL-3.0-only
// What PatchPainter.draw decides on the Android phone, for the iPhone's Ekranı çevir picture: what lies behind the
// Turkish, the colour of its letters and their size.
import XCTest
@testable import EfelingoCore

final class PatchLookTests: XCTestCase {
    private let box = Box(0.1, 0.2, 0.3, 0.05)

    func testLuminanceGoesFromBlackToWhite() {
        XCTAssertEqual(0, PatchLook.luminance(0xFF00_0000), accuracy: 1e-6)
        XCTAssertEqual(1, PatchLook.luminance(0xFFFF_FFFF), accuracy: 1e-6)
        XCTAssertTrue(PatchLook.luminance(0xFF00_FF00) > PatchLook.luminance(0xFFFF_0000))
    }

    func testLettersAreWhiteOnADarkGameAndDarkOnALightOne() {
        XCTAssertEqual(0xFFFF_FFFF, PatchLook.letters(Patch("Devam et", box, 0xFF10_1010)))
        XCTAssertEqual(PatchLook.DARK, PatchLook.letters(Patch("Devam et", box, 0xFFF0_F0F0)))
    }

    func testTheGamesOwnLetterColourStaysWhenItReads() {
        let dark: [UInt32] = [0xFF10_2040, 0xFF10_2040]
        let patch = Patch("Devam et", box, 0xFF10_2040, top: dark, bottom: dark, ink: 0xFFFF_D000)
        XCTAssertTrue(PatchLook.wipes(patch))
        XCTAssertEqual(0xFF10_2040, PatchLook.behind(patch))
        XCTAssertEqual(0xFFFF_D000, PatchLook.letters(patch))
    }

    func testALetterColourThatDoesNotReadIsLeftOut() {
        let dark: [UInt32] = [0xFF10_2040, 0xFF10_2040]
        XCTAssertEqual(0xFFFF_FFFF, PatchLook.letters(Patch("Devam et", box, 0xFF10_2040, top: dark, bottom: dark, ink: 0xFF18_3050)))
    }

    func testTheBlurDecidesWhatLiesBehind() {
        let white = Blur(1, 1, [255, 255, 255])
        let patch = Patch("Devam et", box, 0xFF00_0000, top: [1, 2], bottom: [3, 4], blur: white)
        XCTAssertFalse(PatchLook.wipes(patch))
        XCTAssertEqual(0xFFFF_FFFF, PatchLook.behind(patch))
        XCTAssertEqual(PatchLook.DARK, PatchLook.letters(patch))
    }

    func testTheEnglishStandsOnThePlainBox() {
        let patch = Patch("Devam et", box, 0xFF00_0000, english: "Continue", blur: Blur(1, 1, [255, 255, 255]))
        XCTAssertEqual(0xFF00_0000, PatchLook.behind(patch, english: true))
        XCTAssertEqual(0xFFFF_FFFF, PatchLook.letters(patch, english: true))
    }

    func testTheLettersAreAsTallAsTheGamesButNeverHuge() {
        XCTAssertEqual(0.04 * 0.88, PatchLook.letterShare(Patch("Devam et", box, 0, lineHeight: 0.04)), accuracy: 1e-6)
        XCTAssertEqual(0.06, PatchLook.letterShare(Patch("Devam et", box, 0, lineHeight: 0.2)), accuracy: 1e-6)
        XCTAssertEqual(0.05, PatchLook.letterShare(Patch("Devam et", Box(0, 0, 0.3, 0.2), 0)), accuracy: 1e-6)
        XCTAssertEqual(0.03, PatchLook.letterShare(Patch("Devam et", Box(0, 0, 0.3, 0.03), 0)), accuracy: 1e-6)
    }
}
