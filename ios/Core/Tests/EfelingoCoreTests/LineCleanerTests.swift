// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// The cases of steady/LineCleanerTest.kt of the Android app (CouchSubs' StabilizerTest cases), for the Swift port.
import XCTest
@testable import EfelingoCore

final class LineCleanerTests: XCTestCase {
    private let box = Box(0.3, 0.85, 0.4, 0.04)
    private func clean(_ text: String) -> [String] { LineCleaner.clean([Line(text, box)]).map(\.text) }

    func testGarbledWordsAreRemoved() {
        XCTAssertEqual(OcrNoise.clean("Across the deep waters, Pbo ou$3e went, hoping a boat would carry him home."),
                       "Across the deep waters, Pbo went, hoping a boat would carry him home.")
        XCTAssertEqual(OcrNoise.clean("Across the deep waters2aljd O went, Hoping a boat."), "Across the deep waters O went, Hoping a boat.")
        XCTAssertEqual(OcrNoise.clean("He left 3e, at dawn."), "He left, at dawn.")
        XCTAssertEqual(clean("He left 3e, at dawn."), ["He left, at dawn."])
    }

    func testUsualTokensAreKept() {
        for line in [
            "Turn on the PS5 now.", "Hold R2-D2 still.", "It costs $500.", "Meet me at 3:00pm.", "The 2nd gate is 100m away.",
            "Run at 60fps, 4K.", "Score x2!", "Year 1984.", "I can't — wait…", "\"Kratos!\" she said.", "Mk2 rifle, 9.5kg.",
            "L1 + R1 Spartan Rage",
        ] {
            XCTAssertEqual(OcrNoise.clean(line), line)
        }
    }

    func testStrayPunctuationAndBoxEdgesAreRemoved() {
        let cases = [
            "?! Where do you think you're going?": "Where do you think you're going?",
            "Where do you think you're going ?!": "Where do you think you're going?!",
            "Get in the car, Enzo. ?!": "Get in the car, Enzo.",
            "Wait, ?! Don Salieri wants you.": "Wait, Don Salieri wants you.",
            ". Get in the car.": "Get in the car.",
            "| Get in the car, Enzo.": "Get in the car, Enzo.",
            "Get in the car, Enzo. |": "Get in the car, Enzo.",
            "Leave it. l": "Leave it.",
        ]
        for (line, expected) in cases { XCTAssertEqual(OcrNoise.clean(line), expected, line) }
    }

    func testMisreadPronounBecomesI() {
        let cases = [
            "l don't know, Don Salieri.": "I don't know, Don Salieri.",
            "| don't know.": "I don't know.",
            "l'm telling you, l saw him.": "I'm telling you, I saw him.",
            "|'ll be right back.": "I'll be right back.",
            "You and l've been here before.": "You and I've been here before.",
        ]
        for (line, expected) in cases { XCTAssertEqual(OcrNoise.clean(line), expected, line) }
    }

    func testRealPunctuationIsKept() {
        for line in [
            "What?! The door opened by itself!", "- Where? - Home.", "Wait... what?", "I... I don't know.", "\"Run!\" he said.",
            "So, you're Enzo?", "... and then he left.", "Wait ... what?", "I said no!", "Leave it, I said.", "Press L to aim.",
        ] {
            XCTAssertEqual(OcrNoise.clean(line), line)
        }
    }

    func testReadingDropsLinesThatWereOnlyNoise() {
        let lines = [Line("We go now.", box), Line("ou$3e 2aljd", Box(0.3, 0.9, 0.4, 0.04))]
        XCTAssertEqual(LineCleaner.clean(lines).map(\.text), ["We go now."])
    }

    func testBoxIsKept() {
        let place = Box(0.4, 0.8, 0.2, 0.07)
        XCTAssertEqual(LineCleaner.clean([Line("l don't know.", place)]), [Line("I don't know.", place)])
    }

    func testButtonPromptsAreNotSubtitles() {
        XCTAssertTrue(ButtonPrompts.isPrompt("R2 Swing"))
        XCTAssertTrue(ButtonPrompts.isPrompt("△ Pick up"))
        XCTAssertTrue(ButtonPrompts.isPrompt("Press ✕ to jump"))
        XCTAssertFalse(ButtonPrompts.isPrompt("We go now, boy."))
        for line in [
            "Press to threaten the teller", "Press  to open the map", "Use to select your binoculars",
            "Hold to open your loadout", "Press @ to open the map", "Press D to greet Joey",
            "Hold I LI to open your loadout", "Press RE to go back to your weapons and equipment",
            "Press (9 0 to stop focusing", "Release 2 and R2 to breathe out", "Hold + to look at Joey",
            "Press [RB] to take cover", "Use ⓁⓇ to steer the boat", "Hold △ to enter", "Press © to call Lucia",
            "PRESS to VAULT over obstacles", "Press to heal.", "Release Li To Use", "Use i to follow Dutch",
            "0 0 00 0 Press • to open the index",
        ] {
            XCTAssertTrue(ButtonPrompts.isPrompt(line), line)
        }
        for line in [
            "Press the button, Jason!", "Hold on to something.", "HOLD ON TO IT", "Use it to open the door.",
            "Hold up, Floyd. I'm coming down there.", "Use a rope to climb down.", "Hold to your course, men.",
            "Jason: Press to the left", "Use me to get inside.", "\"Press to the wall,\" he said", "Hold to it",
            "Hold on, Momma Bear!", "Press on, we're almost there.",
        ] {
            XCTAssertFalse(ButtonPrompts.isPrompt(line), line)
        }
        XCTAssertTrue(clean("Press ✕ to jump").isEmpty)
        XCTAssertTrue(clean("Press @ to open the map").isEmpty)
        XCTAssertEqual(clean("We go now, boy."), ["We go now, boy."])
    }

    func testGlyphReadAsDigitIsAPrompt() {
        for line in ["(8) Investigate", "(8 Investigate", "X' Investigate", "i x) Investigate", "Back Next (A)",
                     "0 Language Settings R Scroll", "0 Disagree Language Settings R Scroll", "(X) Rest"] {
            XCTAssertTrue(ButtonPrompts.isPrompt(line), line)
        }
        for line in ["1 can do that.", "0, we should leave now.", "I Understand", "A little help", "(8) Investigate this place, now.",
                     "Geppetto: (8) Investigate", "together we advance (4)", "8 men came to the hotel", "X marks the spot on the map",
                     "(Sighs) Okay", "- Hey there"] {
            XCTAssertFalse(ButtonPrompts.isPrompt(line), line)
        }
    }

    func testActionLabelsAreNotSubtitles() {
        let alone = Box(0.4, 0.8, 0.2, 0.07)
        for label in ["TAKE AMMO PACK (0/3)", "SIT", "FRESHEN UP", "• ADD TO TRUNK", "> REMOVE FROM TRUNK",
                      "D STASH", "A TURN ON", "BEAST", "BENCH PRESS"] {
            XCTAssertTrue(ButtonPrompts.isActionLabel(label), label)
            XCTAssertEqual(LineCleaner.clean([Line(label, alone)]), [], label)
        }
        for speech in ["Yes.", "Okay.", "Why?", "OKAY.", "WHAT?", "Talk to Andy", "はい",
                       "EXCLUSIVE: LEONIDA'S TOP SPOTS FOR A DECENT CATCH"] {
            XCTAssertFalse(ButtonPrompts.isActionLabel(speech), speech)
        }
        for speech in ["Yes.", "Okay.", "Why?", "OKAY.", "WHAT?", "Talk to Andy", "EXCLUSIVE: LEONIDA'S TOP SPOTS FOR A DECENT CATCH"] {
            XCTAssertEqual(LineCleaner.clean([Line(speech, alone)]).map(\.text), [speech], speech)
        }
        let wrapped = [Line("I TOLD YOU", Box(0.42, 0.7, 0.16, 0.07)), Line("NOT TO GO THERE.", Box(0.4, 0.78, 0.2, 0.07))]
        XCTAssertEqual(LineCleaner.clean(wrapped).map(\.text), ["I TOLD YOU", "NOT TO GO THERE."])
    }
}
