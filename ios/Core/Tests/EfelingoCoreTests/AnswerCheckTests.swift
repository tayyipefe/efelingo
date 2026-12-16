// SPDX-License-Identifier: AGPL-3.0-only
import XCTest
@testable import EfelingoCore

/// The cases of aNoteInEnglishOrALabelIsNoTranslationEither in TranslatorTest.kt and of test_answer_check.py.
final class AnswerCheckTests: XCTestCase {
    func testANoteOfTheModelIsNoTranslation() {
        for note in ["Üzgünüm, bu metni çeviremem.", "I cannot translate this.", "Çeviri: Gitmeliyiz.",
                     "As an AI language model I can't."] {
            XCTAssertFalse(differs(note, "We have to go."), note)
        }
    }

    func testATurkishAnswerIsATranslation() {
        XCTAssertTrue(differs("Gitmeliyiz.", "We have to go."))
    }
}
