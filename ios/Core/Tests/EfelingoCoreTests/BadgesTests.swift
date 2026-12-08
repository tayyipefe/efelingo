// SPDX-License-Identifier: AGPL-3.0-only
// The cases of BadgesTest.kt and the new ones of LearnTextTest.kt, ProgressTest.kt and ReminderTest.kt of the Android
// app: the badges, the home screen box and the one question about the evening reminder.
import Foundation
import XCTest
@testable import EfelingoCore

final class BadgesTests: XCTestCase {
    private let day: Int64 = 86_400_000
    private lazy var time: Int64 = 20_000 * day + 10 * 3_600_000        // ten in the morning
    private let utc = TimeZone(identifier: "UTC")!

    private func progress(_ file: URL? = nil) -> LearnProgress {
        LearnProgress(file: file, clock: { [unowned self] in self.time }, zone: utc)
    }

    private func ids(_ list: [Badges.Badge]) -> [String] { list.map(\.id) }

    func testNothingIsEarnedAtTheStart() {
        XCTAssertEqual(ids(Badges.earned(Badges.Stats(best: 0, learned: 0, met: 0))), [])
    }

    func testEachKindIsEarnedByItsOwnCount() {
        XCTAssertEqual(ids(Badges.earned(Badges.Stats(best: 9, learned: 12, met: 150))), ["streak-3", "streak-7", "learned-10", "met-100"])
    }

    func testOnlyBadgesNotKeptYetAreNew() {
        XCTAssertEqual(ids(Badges.fresh(Badges.Stats(best: 7, learned: 0, met: 0), kept: ["streak-3"])), ["streak-7"])
    }

    func testAKeptBadgeStaysEvenWhenItsCountFallsBack() {
        XCTAssertEqual(ids(Badges.shown(Badges.Stats(best: 0, learned: 4, met: 0), kept: ["learned-10"])), ["learned-10"])
    }

    func testTheNextBadgeOfEachKindIsTheNearestOneNotEarned() {
        let next = Badges.next(Badges.Stats(best: 9, learned: 12, met: 150)).map { "\($0.badge.id) \($0.now)" }
        XCTAssertEqual(next, ["streak-14 9", "learned-50 12", "met-500 150"])
    }

    func testAKindWithEveryBadgeEarnedHasNoNext() {
        XCTAssertFalse(Badges.next(Badges.Stats(best: 500, learned: 0, met: 0)).contains { $0.badge.kind == .streak })
    }

    func testTheBadgesSayHowManyAndWhatComesNext() {
        XCTAssertEqual(LearnText.badges(Badges.Stats(best: 9, learned: 12, met: 150), kept: ["streak-3", "streak-7", "met-100"]),
                       "Rozet: 4 / \(Badges.ALL.count). Sıradaki: 2 haftalık seri (9 / 14 gün), 50 kelime öğren (12 / 50), oyunda 500 kelime gör (150 / 500).")
    }

    func testWithoutBadgesItSaysHowToEarnOne() {
        XCTAssertEqual(LearnText.badges(Badges.Stats(best: 0, learned: 0, met: 0), kept: []),
                       "Rozet yok. Sıradaki: 3 günlük seri (0 / 3 gün), 10 kelime öğren (0 / 10), oyunda 100 kelime gör (0 / 100).")
    }

    func testANewBadgeIsCheered() {
        XCTAssertEqual(LearnText.cheer(Badges.ALL.filter { $0.id == "streak-7" }), "Yeni rozet: 1 haftalık seri!")
        XCTAssertEqual(LearnText.cheer(Badges.ALL.filter { $0.id == "learned-10" }), "Yeni rozet: 10 kelime öğrendin!")
    }

    func testTheHomeScreenBoxTellsTheStreakAndToday() {
        XCTAssertEqual(LearnText.box(LearnProgress.Today(right: 3, goal: 10, streak: 4, best: 4, freezes: 0, xp: 30)),
                       ["4", "günlük seri", "Bugün 3 / 10"])
        XCTAssertEqual(LearnText.box(LearnProgress.Today(right: 0, goal: 5, streak: 0, best: 2, freezes: 0, xp: 0)),
                       ["0", "seri yok", "Bugün 0 / 5"])
        XCTAssertEqual(LearnText.box(LearnProgress.Today(right: 12, goal: 10, streak: 5, best: 5, freezes: 0, xp: 120)),
                       ["5", "günlük seri", "Bugün tamam"])
    }

    func testTheReminderIsOfferedOnceWhenItIsOff() {
        XCTAssertTrue(Reminder.offer(on: false, asked: false))
        XCTAssertFalse(Reminder.offer(on: false, asked: true))
        XCTAssertFalse(Reminder.offer(on: true, asked: false))
    }

    func testEarnedBadgesAreKeptInTheFileAndClearedWithIt() {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent("progress-\(UUID().uuidString).json")
        progress(file).keep(["streak-3", "learned-10"])
        let again = progress(file)
        XCTAssertEqual(again.badges(), ["streak-3", "learned-10"])
        again.clear()
        XCTAssertEqual(again.badges(), [])
    }

    func testTheBoxOfTheHomeScreenTellsTodayAndTomorrow() {
        let p = progress()
        p.goal = 5
        for _ in 0..<5 { p.answered(right: true) }
        let box = p.box()
        XCTAssertEqual(box.today(now: time, zone: utc), p.today())
        // the next morning: nothing answered yet, yesterday's streak still stands
        XCTAssertEqual(box.today(now: time + day, zone: utc), LearnProgress.Today(right: 0, goal: 5, streak: 1, best: 1, freezes: 0, xp: 0))
        // two days later without a freeze: the streak is gone
        XCTAssertEqual(box.today(now: time + 2 * day, zone: utc).streak, 0)
    }

    func testTheBoxGoesThroughJson() throws {
        let p = progress()
        p.answered(right: true)
        let box = p.box()
        XCTAssertEqual(try JSONDecoder().decode(StreakBox.self, from: JSONEncoder().encode(box)), box)
    }
}
