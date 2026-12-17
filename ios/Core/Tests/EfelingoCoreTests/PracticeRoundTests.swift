// SPDX-License-Identifier: AGPL-3.0-only
// The cases of RoundTest.kt of the Android app: Kısa pratik's round of five.
import XCTest
@testable import EfelingoCore

final class PracticeRoundTests: XCTestCase {
    func testARoundIsFiveExercises() {
        var round = PracticeRound()
        for _ in 0..<4 { round.finish() }
        XCTAssertFalse(round.over)
        round.finish()
        XCTAssertTrue(round.over)
    }

    func testTheCounterShowsTheExerciseOnTheScreen() {
        var round = PracticeRound()
        XCTAssertEqual(round.shown(waiting: true), "1 / 5")
        round.finish()
        XCTAssertEqual(round.shown(waiting: false), "1 / 5")
        XCTAssertEqual(round.shown(waiting: true), "2 / 5")
    }

    func testTheCounterNeverGoesPastTheEnd() {
        var round = PracticeRound()
        for _ in 0..<7 { round.finish() }
        XCTAssertEqual(round.shown(waiting: true), "5 / 5")
        XCTAssertEqual(round.finished, 5)
    }

    func testRightAnswersAfterTheEndAreNotCounted() {
        var round = PracticeRound()
        round.rightAnswer()
        for _ in 0..<5 { round.finish() }
        round.rightAnswer()
        XCTAssertEqual(round.summary(), "5 / 5 tamam. Bu turda 1 doğru.")
    }

    func testOneMoreRoundStartsFromTheFirst() {
        var round = PracticeRound()
        for _ in 0..<5 { round.rightAnswer(); round.finish() }
        round.again()
        XCTAssertFalse(round.over)
        XCTAssertEqual(round.right, 0)
        XCTAssertEqual(round.shown(waiting: true), "1 / 5")
    }

    func testPracticeSaysTheRoundAndTheWordsLearned() {
        XCTAssertEqual(LearnText.practice(learned: 0), "5 soru, kelime sına")
        XCTAssertEqual(LearnText.practice(learned: 12), "5 soru, kelime sına; 12 kelime öğrenildi")
    }

    func testTheTeacherIsSaidWithWhatLeavesThePhone() {
        XCTAssertTrue(LearnText.teacherOn.contains("Google"))
    }
}
