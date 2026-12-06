// SPDX-License-Identifier: AGPL-3.0-only
// The cases of PlaceTest.kt, PlacingTest.kt and TalkColorsTest.kt of the Android app: where the Turkish stands on the
// television, how it is dragged there on the drawn television, its size and its colours, and how they travel to the TV.
import XCTest
@testable import EfelingoCore

final class PlaceTests: XCTestCase {
    private let english = Box(0.25, 0.80, 0.5, 0.06)

    func testBelowStandsRightUnderTheEnglish() throws {
        let top = try XCTUnwrap(Place("below").top(english, ceiling: nil, tall: 0.06))
        XCTAssertTrue(top > english.bottom && top < english.bottom + 0.03)
    }

    func testBelowNeverCoversTheEnglishWhenThereIsNoRoom() {
        XCTAssertNil(Place("below").top(Box(0.25, 0.88, 0.5, 0.08), ceiling: nil, tall: 0.06))
    }

    func testAboveEndsBeforeTheEnglish() throws {
        let top = try XCTUnwrap(Place("above").top(english, ceiling: nil, tall: 0.06))
        XCTAssertTrue(top + 0.06 < english.y && top + 0.06 > english.y - 0.03)
    }

    func testAboveKeepsRoomForALongerSentence() throws {
        let usual = try XCTUnwrap(Place("above").top(english, ceiling: nil, tall: 0.06))
        let higher = try XCTUnwrap(Place("above").top(english, ceiling: 0.70, tall: 0.06))
        XCTAssertEqual(usual - 0.1, higher, accuracy: 0.001)
    }

    func testAMoveShiftsIt() throws {
        let usual = try XCTUnwrap(Place("below").top(english, ceiling: nil, tall: 0.04))
        XCTAssertEqual(usual + 0.03, try XCTUnwrap(Place("below", 0.03).top(english, ceiling: nil, tall: 0.04)), accuracy: 0.001)
        XCTAssertEqual(usual - 0.005, try XCTUnwrap(Place("below", -0.005).top(english, ceiling: nil, tall: 0.04)), accuracy: 0.001)
    }

    func testAFixedPlaceDoesNotCareAboutTheEnglish() throws {
        XCTAssertEqual(0, try XCTUnwrap(Place("fixed", 0).top(english, ceiling: nil, tall: 0.06)), accuracy: 0.001)
        XCTAssertEqual(0.94, try XCTUnwrap(Place("fixed", 1).top(nil, ceiling: nil, tall: 0.06)), accuracy: 0.001)
    }

    func testEveryPlaceStaysOnTheScreen() {
        for kind in ["below", "above", "fixed", "top", "bottom"] {
            for move: Float in [-5, 0, 5] {
                for box in [nil, english] {
                    guard let top = Place(kind, move).top(box, ceiling: nil, tall: 0.2) else { continue }
                    XCTAssertTrue(top >= 0 && top + 0.2 <= 1, "\(kind) \(move) \(top)")
                }
            }
        }
    }

    func testWithoutAPlaceOfTheEnglishItStandsAtTheBottom() {
        for kind in ["below", "above"] { XCTAssertGreaterThan(Place(kind).top(nil, ceiling: nil, tall: 0.06) ?? 0, 0.8) }
    }

    func testWhatTheLaptopSendsIsChecked() {
        XCTAssertEqual(Place("fixed", 0.4), Place.sent("fixed", 0.4))
        XCTAssertEqual(Place("below", 1), Place.sent("below", 99))
        XCTAssertEqual(Place("below", 0), Place.sent("below", .nan))
        XCTAssertNil(Place.sent("anything", 0))
        XCTAssertNil(Place.sent("", 0))
    }
}

final class PlacingTests: XCTestCase {
    private let english = Box(0.2, 0.7, 0.6, 0.05)
    private let tall: Float = 0.06

    private func shownAt(_ place: Place, _ over: Box? = nil) -> Float {
        place.top(over ?? english, ceiling: nil, tall: tall) ?? -1
    }

    func testDraggedUnderTheEnglishItStaysThatFarUnderIt() {
        let place = Placing.dragged(follow: true, top: 0.80, tall: tall, english: english)
        XCTAssertEqual(place.kind, "below")
        XCTAssertEqual(shownAt(place), 0.80, accuracy: 1e-4)
    }

    func testDraggedOverTheEnglishItGoesAboveIt() {
        let place = Placing.dragged(follow: true, top: 0.55, tall: tall, english: english)
        XCTAssertEqual(place.kind, "above")
        XCTAssertEqual(shownAt(place), 0.55, accuracy: 1e-4)
    }

    func testFollowingNeverCoversTheEnglish() {
        let place = Placing.dragged(follow: true, top: 0.72, tall: tall, english: english)
        XCTAssertEqual(shownAt(place), english.bottom + Place.GAP, accuracy: 1e-4)
    }

    func testFollowingStaysOnTheScreen() {
        let place = Placing.dragged(follow: true, top: 0.98, tall: tall, english: english)
        XCTAssertNotNil(place.top(english, ceiling: nil, tall: tall))
        XCTAssertEqual(shownAt(place), Place.LOWEST - tall, accuracy: 1e-4)
    }

    func testAFixedPlaceStaysWhereItWasLeftWhereverTheEnglishIs() {
        let place = Placing.dragged(follow: false, top: 0.3, tall: tall, english: english)
        XCTAssertEqual(place.kind, "fixed")
        XCTAssertEqual(shownAt(place), 0.3, accuracy: 1e-4)
        XCTAssertEqual(shownAt(place, Box(0.1, 0.1, 0.5, 0.05)), 0.3, accuracy: 1e-4)
    }

    func testTheArrowsCarryTheTurkishOverTheEnglish() {
        let under = Place("below", 0)
        let over = Placing.nudged(under, follow: true, top: shownAt(under), tall: tall, by: -0.02, english: english)
        XCTAssertEqual(over, Place("above", 0))
        XCTAssertEqual(Placing.nudged(over, follow: true, top: shownAt(over), tall: tall, by: 0.02, english: english), under)
    }

    func testTheArrowsMoveAFixedPlaceStepByStep() {
        let place = Placing.dragged(follow: false, top: 0.3, tall: tall, english: english)
        let moved = Placing.nudged(place, follow: false, top: 0.3, tall: tall, by: 0.02, english: english)
        XCTAssertEqual(shownAt(moved), 0.32, accuracy: 1e-4)
    }

    func testTheOldTopAndBottomChoicesBecomeFixedPlaces() {
        XCTAssertEqual(Place.saved("bottom", 0), Place("fixed", 1))
        XCTAssertEqual(Place.saved("top", 0.4), Place("fixed", 0))
        XCTAssertEqual(Place.saved("below", 0.1), Place("below", 0.1))
    }

    func testTheSizeStaysBetweenSmallAndHuge() {
        XCTAssertEqual(Placing.sized(20), Placing.SMALLEST)
        XCTAssertEqual(Placing.sized(400), Placing.LARGEST)
        XCTAssertEqual(Placing.sized(108), 110)
    }

    func testTheRowSaysWhereAndHowBig() {
        XCTAssertEqual(Placing.label("below", 100), "İngilizceyi takip eder, orta")
        XCTAssertEqual(Placing.label("fixed", 155), "Sabit yerde, çok büyük")
        XCTAssertEqual(Placing.label("above", 80), "İngilizceyi takip eder, küçük")
    }

    func testALookTravelsToTheTelevision() {
        let look = Look(size: 125, style: "paper", english: true)
        XCTAssertEqual(Look.from(look.into(["turkish": "Merhaba"])), look)
    }

    func testASenderWithoutALookLeavesTheTelevisionItsOwn() {
        XCTAssertEqual(Look.from(["turkish": "Merhaba", "english": "Hello"]), Look())
    }

    func testAStrangeLookIsIgnored() {
        XCTAssertEqual(Look.from(["size": 999, "style": "neon"]), Look())
    }

    func testTheColoursTravelToTheTelevision() {
        let look = Look(size: 110, style: "soft", english: false, text: "yellow", name: "cyan", box: TalkColors.NONE)
        XCTAssertEqual(Look.from(look.into(["turkish": "Merhaba"])), look)
    }

    func testAStrangeColourIsIgnored() {
        XCTAssertEqual(Look.from(["textColor": "neon", "nameColor": 5, "boxColor": "paper"]), Look())
    }

    func testTheTelevisionGetsThePlaceAndTheLookWithTheLine() {
        let body = TvLink.subtitle(english: "Hello", turkish: "Merhaba", box: nil, code: "1234", place: Place("above", 0.1),
                                   look: Look(size: 125, style: "paper", english: true))
        XCTAssertEqual(body["place"] as? String, "above")
        XCTAssertEqual(body["move"] as? Double ?? 0, 0.1, accuracy: 1e-6)
        XCTAssertEqual(body["size"] as? Int, 125)
        XCTAssertEqual(body["style"] as? String, "paper")
        XCTAssertEqual(body["withEnglish"] as? Bool, true)
        XCTAssertEqual(body["code"] as? String, "1234")
    }

    func testWithoutAChoiceTheLineStandsUnderTheEnglish() {
        let body = TvLink.subtitle(english: "Hello", turkish: "Merhaba", box: nil, code: "1234")
        XCTAssertEqual(body["place"] as? String, "below")
        XCTAssertNil(body["size"])
    }
}

final class TalkColorsTests: XCTestCase {
    private func argb(_ a: UInt32, _ r: UInt32, _ g: UInt32, _ b: UInt32) -> UInt32 { (a << 24) | (r << 16) | (g << 8) | b }

    func testTheUsualColoursStayAsTheyWere() {
        XCTAssertEqual(TalkColors.text(TalkColors.TEXT), argb(255, 255, 255, 255))
        XCTAssertEqual(TalkColors.name(TalkColors.NAME), argb(255, 0xff, 0xd1, 0x66))
        XCTAssertEqual(TalkColors.box(TalkColors.BOX), argb(178, 12, 14, 18))
    }

    func testEveryChoiceHasItsOwnSolidColour() {
        let texts = TalkColors.TEXTS.map { TalkColors.text($0.key) }
        let names = TalkColors.NAMES.map { TalkColors.name($0.key) }
        XCTAssertEqual(Set(texts).count, texts.count)
        XCTAssertEqual(Set(names).count, names.count)
        for colour in texts + names { XCTAssertEqual(colour >> 24, 255) }
    }

    func testEveryBoxButNoneIsSeeThroughALittle() {
        let boxes = TalkColors.BOXES.filter { $0.key != TalkColors.NONE }.compactMap { TalkColors.box($0.key) }
        XCTAssertEqual(boxes.count, TalkColors.BOXES.count - 1)
        XCTAssertEqual(Set(boxes).count, boxes.count)
        for box in boxes { XCTAssertTrue((150...240).contains(box >> 24)) }
    }

    func testNoneLeavesTheLettersWithoutABox() {
        XCTAssertNil(TalkColors.box(TalkColors.NONE))
    }

    func testBlurIsABackgroundWithABoxForWhenThereIsNoPicture() {
        XCTAssertTrue(TalkColors.isBox(TalkColors.BLUR))
        XCTAssertTrue(TalkColors.BOXES.contains { $0.key == TalkColors.BLUR && $0.name == "Bulanık" })
        XCTAssertNotNil(TalkColors.box(TalkColors.BLUR))
    }

    func testAnUnknownColourFallsBackToTheUsualOne() {
        XCTAssertEqual(TalkColors.text("neon"), TalkColors.text(TalkColors.TEXT))
        XCTAssertEqual(TalkColors.name(nil), TalkColors.name(TalkColors.NAME))
        XCTAssertEqual(TalkColors.box("purple"), TalkColors.box(TalkColors.BOX))
    }

    func testOnlyKnownKeysAreTaken() {
        XCTAssertTrue(TalkColors.isText("yellow"))
        XCTAssertFalse(TalkColors.isText("neon"))
        XCTAssertTrue(TalkColors.isName("orange"))
        XCTAssertFalse(TalkColors.isName(""))
        XCTAssertTrue(TalkColors.isBox(TalkColors.NONE))
        XCTAssertFalse(TalkColors.isBox("paper"))
    }

    func testTheBackgroundRowJoinsTheBoxAndTheNotebookPaper() {
        XCTAssertEqual(TalkColors.back(style: "paper", box: "navy"), TalkColors.PAPER)
        XCTAssertEqual(TalkColors.back(style: "soft", box: "navy"), "navy")
        XCTAssertEqual(TalkColors.back(style: "soft", box: "neon"), TalkColors.BOX)
        XCTAssertEqual(TalkColors.BACKS.map(\.key), TalkColors.BOXES.map(\.key) + [TalkColors.PAPER])
    }

    func testTheLabelsAreShortAndTurkish() {
        for list in [TalkColors.TEXTS, TalkColors.NAMES, TalkColors.BACKS] {
            XCTAssertEqual(Set(list.map(\.name)).count, list.count)
            for choice in list { XCTAssertTrue((3...9).contains(choice.name.count), choice.name) }
        }
        XCTAssertEqual(TalkColors.TEXTS.first?.name, "Beyaz")
        XCTAssertEqual(TalkColors.TEXTS.first?.key, TalkColors.TEXT)
        XCTAssertEqual(TalkColors.NAMES.first?.key, TalkColors.NAME)
        XCTAssertEqual(TalkColors.BOXES.first?.key, TalkColors.BOX)
    }
}
