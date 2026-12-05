// SPDX-License-Identifier: AGPL-3.0-only
// The cases of TalkTrackerTest.kt and ConversationTest.kt of the Android app, for the Swift port.
import XCTest
@testable import EfelingoCore

final class TalkTrackerTests: XCTestCase {
    private let box = Box(0.3, 0.85, 0.4, 0.04)
    private func read(_ text: String) -> [Line] { text.isEmpty ? [] : [Line(text, box)] }

    func testATextIsTakenWhenItStandsStill() {
        let tracker = TalkTracker()
        XCTAssertTrue(tracker.feed(read("We have to find"), 0.0).isEmpty)
        XCTAssertTrue(tracker.feed(read("We have to find the map before"), 0.2).isEmpty, "it still grows")
        let said = tracker.feed(read("We have to find the map before"), 0.4)
        XCTAssertEqual(said.map(\.english), ["We have to find the map before"])
        XCTAssertEqual(said.first?.bornAt ?? -1, 0.0, accuracy: 1e-6)
    }

    func testASlowDeviceTakesAWholeSentenceAtTheFirstLook() {
        let tracker = TalkTracker()
        let said = tracker.feed(read("We have to find the map."), 0.0, slow: true)
        XCTAssertEqual(said.map(\.english), ["We have to find the map."])
        XCTAssertTrue(tracker.feed(read("We have to find the map."), 1.2, slow: true).isEmpty, "only once")
        XCTAssertTrue(TalkTracker().feed(read("We have to find the"), 0.0, slow: true).isEmpty, "it may still grow")
    }

    func testItIsTakenOnlyOnce() {
        let tracker = TalkTracker()
        _ = tracker.feed(read("We have to find the map."), 0.0)
        XCTAssertEqual(tracker.feed(read("We have to find the map."), 0.2).count, 1)
        XCTAssertTrue(tracker.feed(read("We have to find the mep."), 0.4).isEmpty)
    }

    func testOneMissedReadingIsForgiven() {
        let tracker = TalkTracker()
        _ = tracker.feed(read("We have to find the map."), 0.0)
        let talk = tracker.feed(read("We have to find the map."), 0.2)[0]
        _ = tracker.feed(read(""), 0.4)
        XCTAssertNil(talk.goneAt)
        _ = tracker.feed(read(""), 0.6)
        XCTAssertEqual(talk.goneAt ?? -1, 0.4, accuracy: 1e-6)
    }

    func testANewTextEndsTheOldOne() {
        let tracker = TalkTracker()
        _ = tracker.feed(read("We have to find the map."), 0.0)
        let old = tracker.feed(read("We have to find the map."), 0.2)[0]
        _ = tracker.feed(read("They are close behind us now."), 1.0)
        let new = tracker.feed(read("They are close behind us now."), 1.2)[0]
        XCTAssertEqual(old.goneAt ?? -1, 1.0, accuracy: 1e-6)
        XCTAssertEqual(new.bornAt, 1.0, accuracy: 1e-6)
    }

    func testATextThatGrewIsTheSameTalkWithMoreWords() {
        let tracker = TalkTracker()
        _ = tracker.feed(read("We have to find the map,"), 0.0)
        let talk = tracker.feed(read("We have to find the map,"), 0.2)[0]
        _ = tracker.feed(read("We have to find the map, before they do."), 0.6)
        let again = tracker.feed(read("We have to find the map, before they do."), 0.8)[0]
        XCTAssertTrue(talk === again)
        XCTAssertEqual(again.english, "We have to find the map, before they do.")
        XCTAssertEqual(again.version, 2)
    }

    func testTheSameSentenceLaterIsANewTalk() {
        let tracker = TalkTracker()
        for i in 0..<2 { _ = tracker.feed(read("Follow me, quickly!"), 0.2 * Double(i)) }
        for i in 0..<3 { _ = tracker.feed(read(""), 1.0 + 0.2 * Double(i)) }
        _ = tracker.feed(read("Follow me, quickly!"), 5.0)
        XCTAssertEqual(tracker.feed(read("Follow me, quickly!"), 5.2).count, 1)
    }

    func testOurOwnTurkishIsNotReadBack() {
        let tracker = TalkTracker()
        tracker.own = "Gizli haritayi onlardan once bulmaliyiz."
        for i in 0..<3 { XCTAssertTrue(tracker.feed(read("Gizli haritayi onlardan once bulmaliyiz."), 0.2 * Double(i)).isEmpty) }
    }

    func testOurOwnTurkishOfAMomentAgoIsNotReadBackEither() {
        let tracker = TalkTracker()
        tracker.own = "Gizli haritayi onlardan once bulmaliyiz."
        tracker.own = "Beni takip et!"
        tracker.own = ""
        for i in 0..<3 { XCTAssertTrue(tracker.feed(read("Gizli haritayi onlardan once bulmaliyiz."), 0.2 * Double(i)).isEmpty) }
    }

    func testFinishedSentenceGoesOutOnFirstLook() {
        XCTAssertEqual(TalkTracker().feed(read("We need to move."), 0.0, slow: true).count, 1)
    }

    func testUnfinishedLineWaitsForSecondLook() {
        let t = TalkTracker()
        XCTAssertEqual(t.feed(read("We need to move"), 0.0, slow: true).count, 0)
        XCTAssertEqual(t.feed(read("We need to move"), 0.1, slow: true).count, 1)
    }

    func testMeaningChangingRereadIsANewTalk() {
        let t = TalkTracker()
        _ = t.feed(read("I can do it."), 0.0, slow: true)
        XCTAssertEqual(t.feed(read("I can't do it."), 0.1, slow: true).map(\.english), ["I can't do it."])
    }

    func testSpellingNoiseIsNotANewTalk() {
        let t = TalkTracker()
        _ = t.feed(read("I can't do it."), 0.0, slow: true)
        XCTAssertTrue(t.feed(read("I cant do it."), 0.1, slow: true).isEmpty)
    }

    func testTheOldTalkEndsWhenTheMeaningChanged() {
        let t = TalkTracker()
        let old = t.feed(read("I can do it."), 0.0, slow: true)[0]
        _ = t.feed(read("I can't do it."), 0.1, slow: true)
        XCTAssertEqual(old.goneAt ?? -1, 0.1, accuracy: 1e-6)
    }

    func testFlickeringMarkDoesNotSpam() {
        let t = TalkTracker()
        var said = 0
        for i in 0..<12 {
            said += t.feed(read(i % 2 == 0 ? "You did it all by yourself!" : "You did it all by yourself"), 0.1 * Double(i), slow: true).count
        }
        XCTAssertEqual(said, 1)
    }

    func testTwoSpeakersWithOverlappingWordsAreBothTranslated() {
        let cases = [
            ("Where are you going?", "Where are you going, boy?"),
            ("Where are you going, boy?", "Where are you going?"),
            ("We need to leave this place before the sun goes down.", "We need to leave this place before the sun goes down, boy."),
        ]
        for (first, second) in cases {
            let t = TalkTracker()
            var said: [String] = []
            for (i, text) in [first, first, second, second].enumerated() {
                said += t.feed(LineCleaner.clean(read(text)), 0.1 * Double(i), slow: true).map(\.english)
            }
            XCTAssertEqual(said, [first, second])
        }
    }

    func testFlickeringHudDoesNotSpam() {
        let t = TalkTracker()
        let sent = (0..<20).reduce(0) { sum, i in
            sum + t.feed(LineCleaner.clean(read(i % 2 == 0 ? "24 / 120" : "")), 0.1 * Double(i), slow: true).count
        }
        XCTAssertEqual(sent, 0)
        let prompt = TalkTracker()
        let prompts = (0..<20).reduce(0) { sum, i in
            sum + prompt.feed(LineCleaner.clean(read(i % 2 == 0 ? "Press ✕ to open the map" : "")), 0.1 * Double(i), slow: true).count
        }
        XCTAssertEqual(prompts, 0)
    }
}

final class ConversationTests: XCTestCase {
    private func talk(_ english: String, _ born: Double, gone: Double? = nil) -> Talk {
        let talk = Talk(english, Box(0.3, 0.85, 0.4, 0.04), born)
        talk.goneAt = gone
        return talk
    }

    func testTheTurkishStaysAsLongAsTheEnglish() {
        let c = Conversation()
        let one = talk("We have to go.", 0.0)
        c.add(one)
        XCTAssertNil(c.show(0.5))
        c.answer(one, "Gitmeliyiz.", 1)
        XCTAssertTrue(c.show(1.0) === one)
        XCTAssertTrue(c.show(9.0) === one)
        one.goneAt = 9.0
        XCTAssertTrue(c.show(9.9) === one, "the same time as the English")
        XCTAssertNil(c.show(10.5))
    }

    func testLateTurkishGetsTheSameTime() {
        let c = Conversation()
        let one = talk("We have to go.", 0.0, gone: 3.0)
        c.add(one)
        c.answer(one, "Gitmeliyiz.", 1)
        XCTAssertTrue(c.show(3.5) === one)
        XCTAssertTrue(c.show(6.0) === one, "it was there for three seconds")
        XCTAssertNil(c.show(6.9))
    }

    func testATurkishThatComesFarTooLateIsLeftOut() {
        let c = Conversation()
        let one = talk("We have to go.", 0.0, gone: 2.0)
        let two = talk("They are here.", 11.0)
        c.add(one)
        c.add(two)
        c.answer(one, "Gitmeliyiz.", 1)
        c.answer(two, "Buradalar.", 1)
        XCTAssertTrue(c.show(11.5) === two, "nine seconds after its English it would only be in the way")
    }

    func testWhenTheGameIsAheadReadingTimeIsEnough() {
        let c = Conversation()
        let one = talk("We have to go.", 0.0, gone: 6.0)
        let two = talk("They are here.", 6.0)
        c.add(one)
        c.add(two)
        c.answer(one, "Gitmeliyiz.", 1)
        c.answer(two, "Buradalar.", 1)
        XCTAssertTrue(c.show(5.8) === one)
        XCTAssertTrue(c.show(7.0) === one)
        XCTAssertTrue(c.show(8.2) === two, "it was late, so it does not stay six seconds more")
    }

    func testNothingThatWasSaidIsLost() {
        let c = Conversation()
        let one = talk("Wait.", 0.0, gone: 0.5)
        let two = talk("They are here.", 0.6)
        c.add(one)
        c.add(two)
        c.answer(two, "Buradalar.", 1)
        c.answer(one, "Bekle.", 1)
        XCTAssertTrue(c.show(1.0) === one)
        XCTAssertTrue(c.show(1.9) === one, "at least a second")
        XCTAssertTrue(c.show(2.1) === two)
    }

    func testATalkWithoutAnAnswerDoesNotBlockForever() {
        let c = Conversation()
        let one = talk("Wait.", 0.0, gone: 0.5)
        let two = talk("They are here.", 0.6)
        c.add(one)
        c.add(two)
        c.answer(two, "Buradalar.", 1)
        XCTAssertNil(c.show(1.0))
        XCTAssertTrue(c.show(6.2) === two)
    }

    func testAnAnswerToAnOlderReadingIsKeptUntilTheNewOneComes() {
        let c = Conversation()
        let one = talk("We have to go,", 0.0)
        c.add(one)
        c.answer(one, "Gitmeliyiz,", 1)
        one.english = "We have to go, now."
        one.version = 2
        XCTAssertEqual(c.show(1.0)?.turkish, "Gitmeliyiz,")
        c.answer(one, "Hemen gitmeliyiz.", 2)
        c.answer(one, "eski", 1)
        XCTAssertEqual(c.show(1.2)?.turkish, "Hemen gitmeliyiz.")
    }
}
