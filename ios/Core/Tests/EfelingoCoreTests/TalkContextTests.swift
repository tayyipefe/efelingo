// SPDX-License-Identifier: AGPL-3.0-only
import XCTest
@testable import EfelingoCore

/// The cases of TalkContextTest.kt and test_talk_context.py.
final class TalkContextTests: XCTestCase {
    func testOnlyTheNewestLinesAreKept() {
        let context = TalkContext()
        for n in 0..<(TalkContext.MOST_LINES + 3) { context.add("This is line number \(n).") }
        XCTAssertEqual(context.lines(), (3..<(TalkContext.MOST_LINES + 3)).map { "This is line number \($0)." })
    }

    func testALineSaidAgainIsKeptOnce() {
        let context = TalkContext()
        context.add("We need to find the boat."); context.add("Where is it?"); context.add("We need to  find the boat!")
        XCTAssertEqual(context.lines(), ["Where is it?", "We need to  find the boat!"])
    }

    func testALineThatGrewReplacesItsBeginning() {
        let context = TalkContext()
        context.add("We need to"); context.add("We need to find the boat.")
        XCTAssertEqual(context.lines(), ["We need to find the boat."])
    }

    func testTheLineBeingTranslatedIsNotItsOwnContext() {
        let context = TalkContext()
        context.add("Where is it?"); context.add("We need to find the boat.")
        XCTAssertEqual(context.lines(leaving: ["We need to find the boat."]), ["Where is it?"])
    }

    func testNoiseAndSingleWordsAreNotContext() {
        let context = TalkContext()
        for noise in ["", "  ", "OK", "[X]", "~~ ## ~~", "12/40"] { context.add(noise) }
        XCTAssertEqual(context.lines(), [])
    }

    func testAnotherGameStartsWithoutContext() {
        let context = TalkContext()
        context.follow(game: "A")
        context.add("We need to find the boat.")
        context.follow(game: "A")
        XCTAssertEqual(context.lines().count, 1)
        context.follow(game: "B")
        XCTAssertEqual(context.lines(), [])
    }

    func testTheQuestionNamesTheContextAndTheTextsApart() {
        let question = TalkContext.question("[\"Where is it?\"]", ["We need to find the boat."])
        XCTAssertTrue(question.hasSuffix("Çevrilecek liste:\n[\"Where is it?\"]"))
        XCTAssertTrue(question.contains("- We need to find the boat."))
        XCTAssertEqual(TalkContext.question("[]", []), "[]")
    }

    func testTheRulesSayTheContextIsNotTranslated() {
        let rules = GeminiRequest.rules(GamePack())
        XCTAssertTrue(rules.contains("Önceki satırlar"), rules)
        XCTAssertTrue(rules.hasSuffix("onları da çevir."), rules)
    }

    func testTheGeminiRequestCarriesTheContext() throws {
        let body = GeminiRequest.body(["Where is it?"], context: ["We need to find the boat."])
        let text = String(data: body, encoding: .utf8) ?? ""
        XCTAssertTrue(text.contains("We need to find the boat."))
    }
}
