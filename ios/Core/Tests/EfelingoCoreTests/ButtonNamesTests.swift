// SPDX-License-Identifier: AGPL-3.0-only
// The cases of steady/ButtonNamesTest.kt, TranslatorTest.kt, LiveScreenTest.kt and TextLogicTest.kt of the Android app
// about the controller's buttons and menus, for the Swift port.
import XCTest
@testable import EfelingoCore

private struct NoConnection: Error {}

private final class Said: Engine {
    let name = "Gemini"
    let answer: String
    var seen: [String] = []
    init(_ answer: String) { self.answer = answer }
    func translate(_ texts: [String]) throws -> [String?] {
        seen += texts
        if answer == "!" { throw NoConnection() }
        return texts.map { _ in answer }
    }
}

final class ButtonNamesTests: XCTestCase {
    private func split(_ text: String) -> [String] {
        let parts = ButtonNames.split(text)
        return [parts.lead, parts.body]
    }

    private func marked(_ text: String) -> [String] { ButtonNames.marks(text).map { String(text[$0]) } }

    func testTheButtonsBeforeTheWordsAreNotTranslated() {
        XCTAssertEqual(["R3", "Meditate"], split("R3 Meditate"))
        XCTAssertEqual(["L1 + R1", "Spartan Rage"], split("L1 + R1 Spartan Rage"))
        XCTAssertEqual(["△", "Pick up"], split("△ Pick up"))
        XCTAssertEqual(["✕", "Investigate"], split("✕ Investigate"))
    }

    func testACrumbOfTheButtonsPictureIsLeftOut() {
        XCTAssertEqual(["R3", "Meditate"], split("tR3 Meditate"))
        XCTAssertEqual(["L2", "Aim"], split("(L2) Aim"))
        XCTAssertEqual(["□", "Reload"], split("[] Reload"))
    }

    func testATextWithoutButtonsInFrontStaysWhole() {
        XCTAssertEqual(["", "Press ✕ to jump"], split("Press ✕ to jump"))
        XCTAssertEqual(["", "Rest at the bonfire"], split("Rest at the bonfire"))
        XCTAssertEqual(["", "XP Boost"], split("XP Boost"))
        XCTAssertEqual(["", "Row 3 is empty"], split("Row 3 is empty"))
    }

    func testOnlyButtonsLeaveNothingToTranslate() {
        XCTAssertEqual(["L1 + R1", ""], split("L1 + R1"))
        XCTAssertEqual(["R2", ""], split("R2"))
    }

    func testTheTranslationGetsTheButtonsBackAsTheGamesWriteThem() {
        XCTAssertEqual("Nişan almak için R2'yi basılı tut", ButtonNames.keep("Hold R2 to aim", "Nişan almak için r2'yi basılı tut"))
        XCTAssertEqual("Meditasyon yap R3", ButtonNames.keep("Meditate R3", "Meditasyon yap tr3"))
        XCTAssertEqual("Zıplamak için ✕ tuşuna bas", ButtonNames.keep("Press ✕ to jump", "Zıplamak için ✕ tuşuna bas"))
        XCTAssertEqual("Daha fazla yakıt lazım", ButtonNames.keep("We need more fuel", "Daha fazla yakıt lazım"))
    }

    func testTheButtonsInATurkishTextAreFoundForTheirColour() {
        XCTAssertEqual(["R3"], marked("R3 Meditasyon yap"))
        XCTAssertEqual(["L1", "R1"], marked("L1 + R1 Spartalı Öfkesi"))
        XCTAssertEqual(["✕"], marked("Zıplamak için ✕ tuşuna bas"))
        XCTAssertEqual(["X"], marked("X'e basılı tut"))
        XCTAssertEqual(["R2", "△"], marked("R2'yi basılı tut, sonra △"))
        XCTAssertEqual([], marked("Xbox kolu ve R12 tüfeği"))
        XCTAssertEqual([], marked("Daha fazla yakıt lazım"))
    }

    func testATextIsCutIntoPiecesOfWordsAndButtons() {
        XCTAssertEqual([ButtonNames.Piece("R3", true), ButtonNames.Piece(" Meditasyon yap", false)], ButtonNames.pieces("R3 Meditasyon yap"))
        XCTAssertEqual([ButtonNames.Piece("Gidelim", false)], ButtonNames.pieces("Gidelim"))
        XCTAssertEqual([ButtonNames.Piece("Bas ", false), ButtonNames.Piece("✕", true)], ButtonNames.pieces("Bas ✕"))
    }

    // MARK: the translator

    func testTheButtonsInFrontAreNotSentToBeTranslated() {
        let engine = Said("Meditasyon yap")
        XCTAssertEqual("R3 Meditasyon yap", Translator(cache: TextCache(file: nil), engines: [engine]).translate("R3 Meditate")?.text)
        XCTAssertEqual(["Meditate"], engine.seen)
    }

    func testAButtonInsideTheTextComesBackAsTheGameWritesIt() {
        let t = Translator(cache: TextCache(file: nil), engines: [Said("Nişan almak için r2'yi basılı tut")])
        XCTAssertEqual("Nişan almak için R2'yi basılı tut", t.translate("Hold R2 to aim")?.text)
    }

    func testOnlyButtonsAreNotTranslated() {
        let engine = Said("Bir şey")
        XCTAssertNil(Translator(cache: TextCache(file: nil), engines: [engine]).translate("L1 + R1"))
        XCTAssertEqual([], engine.seen)
    }

    func testTheMemoryKeepsTheWordsWithoutTheirButton() {
        let cache = TextCache(file: nil)
        _ = Translator(cache: cache, engines: [Said("Meditasyon yap")]).translate("R3 Meditate")
        XCTAssertEqual(Answer(text: "L3 Meditasyon yap", engine: "Bellek"),
                       Translator(cache: cache, engines: [Said("!")]).translate("L3 Meditate"))
    }

    func testGeminiIsToldToLeaveTheButtons() {
        XCTAssertTrue(GeminiRequest.rules(GamePack()).contains("Kol düğmelerini (R1, R2, R3, L1, L2, L3, ✕, ○, △, □, X)"))
    }

    // MARK: menus

    func testAMenuUnderTheMiddleIsNoTalk() {
        let lines = [
            Line("Continue", Box(0.42, 0.66, 0.16, 0.04)),
            Line("New Game", Box(0.42, 0.71, 0.16, 0.04)),
            Line("Load Game", Box(0.42, 0.76, 0.16, 0.04)),
            Line("Quit to Desktop", Box(0.42, 0.81, 0.16, 0.04)),
        ]
        XCTAssertEqual([], joinTalks(lines).map(\.text))
    }

    func testTwoShortRowsThatAreSaidStayOneTalk() {
        let lines = [Line("Where are you?", Box(0.42, 0.85, 0.16, 0.04)), Line("Over here!", Box(0.44, 0.90, 0.12, 0.04))]
        XCTAssertEqual(["Where are you? Over here!"], joinTalks(lines).map(\.text))
    }

    func testTheMenuInTheSubtitlesPlaceIsTranslatedToo() {
        // a main menu low on the screen is read with the subtitles, but nobody says it
        let items = [
            Line("Continue", Box(0.42, 0.66, 0.16, 0.04)),
            Line("New Game", Box(0.42, 0.74, 0.16, 0.04)),
            Line("Options", Box(0.42, 0.82, 0.16, 0.04)),
            Line("R3 Meditate", Box(0.05, 0.9, 0.12, 0.03)),
        ]
        XCTAssertEqual(["Continue", "New Game", "Options", "R3 Meditate"], LiveScreen().texts(items, talks: items).map(\.text))
    }

    // MARK: colours

    func testTheButtonsStandOutOnEveryBackground() {
        let onDark = Patch("R3 Meditasyon yap", Box(0.1, 0.1, 0.2, 0.05), 0xFF10_1010)
        let onLight = Patch("R3 Meditasyon yap", Box(0.1, 0.1, 0.2, 0.05), 0xFFF0_F0F0)
        XCTAssertEqual(0xFFFF_B230, PatchLook.buttons(onDark))
        XCTAssertEqual(0xFFA3_480A, PatchLook.buttons(onLight))
    }
}
