// SPDX-License-Identifier: AGPL-3.0-only
// The cases of ProgressTest.kt, DrillTest.kt, ReminderTest.kt and LearnTextTest.kt of the Android app: the daily
// streak, goal and points, the turns of the exercises, the evening reminder and what the Öğren page says.
import Foundation
import XCTest
@testable import EfelingoCore

final class LearnProgressTests: XCTestCase {
    private let day: Int64 = 86_400_000
    private lazy var time: Int64 = 20_000 * day + 10 * 3_600_000        // ten in the morning
    private let utc = TimeZone(identifier: "UTC")!

    private func progress(_ file: URL? = nil) -> LearnProgress {
        LearnProgress(file: file, clock: { [unowned self] in self.time }, zone: utc)
    }

    private func rightAnswers(_ p: LearnProgress, _ n: Int) { for _ in 0..<n { p.answered(right: true) } }

    private func tempFile() -> URL {
        FileManager.default.temporaryDirectory.appendingPathComponent("progress-\(UUID().uuidString).json")
    }

    func testARightAnswerGivesTenPointsAndAWrongOneNone() {
        let p = progress()
        p.answered(right: true)
        p.answered(right: false)
        XCTAssertEqual(p.today().xp, 10)
        XCTAssertEqual(p.today().right, 1)
    }

    func testTheStreakStartsWhenTheDailyGoalIsReached() {
        let p = progress()
        p.goal = 5
        rightAnswers(p, 4)
        XCTAssertEqual(p.today().streak, 0)
        XCTAssertFalse(p.goalMetToday())
        rightAnswers(p, 1)
        XCTAssertEqual(p.today().streak, 1)
        XCTAssertTrue(p.goalMetToday())
    }

    func testDaysInARowGrowTheStreakAndYesterdaysStillCountsThisMorning() {
        let p = progress()
        p.goal = 5
        rightAnswers(p, 5)
        time += day
        XCTAssertEqual(p.today().streak, 1)          // not lost before today is over
        rightAnswers(p, 5)
        XCTAssertEqual(p.today().streak, 2)
    }

    func testAMissedDayWithoutAFreezeEndsTheStreak() {
        let p = progress()
        p.goal = 5
        rightAnswers(p, 5)
        time += 2 * day
        XCTAssertEqual(p.today().streak, 0)
        rightAnswers(p, 5)
        XCTAssertEqual(p.today().streak, 1)
        XCTAssertEqual(p.today().best, 1)
    }

    func testSevenDaysEarnAFreezeThatSavesOneMissedDay() {
        let p = progress()
        p.goal = 5
        for _ in 0..<7 { rightAnswers(p, 5); time += day }
        XCTAssertEqual(p.today().freezes, 1)
        time += day                                  // one day missed
        XCTAssertEqual(p.today().streak, 7)
        rightAnswers(p, 5)
        XCTAssertEqual(p.today().streak, 8)
        XCTAssertEqual(p.today().freezes, 0)
    }

    func testNoMoreThanTwoFreezesAreKept() {
        let p = progress()
        p.goal = 5
        for _ in 0..<28 { rightAnswers(p, 5); time += day }
        XCTAssertEqual(p.today().freezes, 2)
    }

    func testTheWeekSumsTheLastSevenDays() {
        let p = progress()
        p.goal = 5
        rightAnswers(p, 5)
        p.answered(right: true, learned: true)
        time += 3 * day
        p.answered(right: false)
        time += 10 * day
        rightAnswers(p, 2)
        XCTAssertEqual(p.week(), LearnProgress.Week(right: 2, xp: 20, learned: 0, days: 0))
        time -= 10 * day
        XCTAssertEqual(p.week(), LearnProgress.Week(right: 6, xp: 60, learned: 1, days: 1))
    }

    func testOnlyTheGoalsOfFiveTenAndTwentyAreTaken() {
        let p = progress()
        XCTAssertEqual(p.goal, 10)
        p.goal = 7
        XCTAssertEqual(p.goal, 10)
        p.goal = 20
        XCTAssertEqual(p.goal, 20)
    }

    func testEverythingIsKeptInTheFile() {
        let file = tempFile()
        defer { try? FileManager.default.removeItem(at: file) }
        let p = progress(file)
        p.goal = 5
        rightAnswers(p, 5)
        let again = progress(file)
        XCTAssertEqual(again.goal, 5)
        XCTAssertEqual(again.today().streak, 1)
        XCTAssertEqual(again.today().xp, 50)
    }

    func testClearingStartsAgain() {
        let p = progress()
        p.goal = 5
        rightAnswers(p, 5)
        p.clear()
        XCTAssertEqual(p.today().streak, 0)
        XCTAssertEqual(p.today().xp, 0)
    }

    func testABrokenFileStartsAgainInsteadOfStoppingTheApp() throws {
        let file = tempFile()
        defer { try? FileManager.default.removeItem(at: file) }
        try Data("{not json".utf8).write(to: file)
        XCTAssertEqual(progress(file).today().streak, 0)
    }

    // MARK: the turns of the exercises

    func testTheKindsTakeTurns() {
        XCTAssertEqual((0..<8).map { Drill.kind($0, canSpeak: true, canMatch: true) },
                       [.card, .card, .listen, .match, .card, .card, .listen, .match])
    }

    func testWithoutAnEnglishVoiceThereIsNoListening() {
        XCTAssertEqual((0..<4).map { Drill.kind($0, canSpeak: false, canMatch: true) }, [.card, .card, .card, .match])
    }

    func testWithTooFewWordsThereIsNoMatching() {
        XCTAssertEqual((0..<4).map { Drill.kind($0, canSpeak: true, canMatch: false) }, [.card, .card, .listen, .card])
    }

    // MARK: the evening reminder

    func testItRingsAtEightThisEveningOrTomorrowWhenThatHasPassed() {
        let hour: Int64 = 3_600_000
        let midnight = 20_000 * day
        XCTAssertEqual(Reminder.nextAt(now: midnight + 10 * hour, zone: utc), midnight + 20 * hour)
        XCTAssertEqual(Reminder.nextAt(now: midnight + 21 * hour, zone: utc), midnight + day + 20 * hour)
    }

    func testNothingIsSaidWhenTodaysGoalIsMet() {
        XCTAssertNil(Reminder.text(LearnProgress.Today(right: 10, goal: 10, streak: 3, best: 3, freezes: 0, xp: 100)))
    }

    func testAStreakToKeepIsNamed() throws {
        let text = try XCTUnwrap(Reminder.text(LearnProgress.Today(right: 2, goal: 10, streak: 3, best: 5, freezes: 0, xp: 20)))
        XCTAssertTrue(text.contains("3 günlük"), text)
        XCTAssertTrue(text.contains("8 kelime"), text)
    }

    func testWithoutAStreakItInvitesToStartOne() throws {
        let text = try XCTUnwrap(Reminder.text(LearnProgress.Today(right: 0, goal: 5, streak: 0, best: 0, freezes: 0, xp: 0)))
        XCTAssertTrue(text.contains("5 kelime"), text)
    }

    // The iPhone cannot decide when the reminder rings, so the evenings are set ahead with their words.

    func testTheIPhonePlanStartsThisEveningWhenTheGoalIsOpen() {
        let hour: Int64 = 3_600_000
        let midnight = 20_000 * day
        let today = LearnProgress.Today(right: 2, goal: 10, streak: 3, best: 3, freezes: 0, xp: 20)
        let rings = Reminder.plan(now: midnight + 10 * hour, zone: utc, today: today)
        XCTAssertEqual(rings.count, 7)
        XCTAssertEqual(rings.map(\.at), (0..<7).map { midnight + Int64($0) * day + 20 * hour })
        XCTAssertEqual(rings[0].text, Reminder.text(today))
        XCTAssertEqual(rings[1].text, "Bugün 10 kelime bil, serin başlasın.")
    }

    func testAMetGoalMovesThePlanToTomorrowWithTheStreakToKeep() {
        let hour: Int64 = 3_600_000
        let midnight = 20_000 * day
        let today = LearnProgress.Today(right: 10, goal: 10, streak: 4, best: 4, freezes: 0, xp: 100)
        let rings = Reminder.plan(now: midnight + 10 * hour, zone: utc, today: today)
        XCTAssertEqual(rings.first?.at, midnight + day + 20 * hour)
        XCTAssertEqual(rings.first?.text, "4 günlük serini koru: bugünkü hedefine 10 kelime kaldı.")
    }

    func testLateInTheEveningWithoutAStreakThePlanStartsTomorrow() {
        let hour: Int64 = 3_600_000
        let midnight = 20_000 * day
        let today = LearnProgress.Today(right: 0, goal: 5, streak: 0, best: 0, freezes: 0, xp: 0)
        let rings = Reminder.plan(now: midnight + 21 * hour, zone: utc, today: today)
        XCTAssertEqual(rings.first?.at, midnight + day + 20 * hour)
        XCTAssertEqual(rings.first?.text, "Bugün 5 kelime bil, serin başlasın.")
    }

    // MARK: what the Öğren page says

    func testTodayTellsTheStreakTheGoalAndThePoints() {
        XCTAssertEqual(LearnText.today(LearnProgress.Today(right: 4, goal: 10, streak: 3, best: 5, freezes: 0, xp: 40)),
                       "Seri: 3 gün (en iyisi 5). Bugün 4 / 10 doğru, 40 puan.")
    }

    func testAMetGoalAndFreezesAreSaid() {
        XCTAssertEqual(LearnText.today(LearnProgress.Today(right: 10, goal: 10, streak: 7, best: 7, freezes: 1, xp: 100)),
                       "Seri: 7 gün. Bugünkü hedef tamam: 10 / 10 doğru, 100 puan. Seri koruyucu: 1.")
    }

    func testWithoutAStreakItSaysHowToStartOne() {
        XCTAssertEqual(LearnText.today(LearnProgress.Today(right: 0, goal: 5, streak: 0, best: 0, freezes: 0, xp: 0)),
                       "Seri yok. Kelime sına'da günde 5 doğru yap, seri başlasın.")
    }

    func testTheWeekTellsNewAndLearnedWordsAndPoints() {
        XCTAssertEqual(LearnText.week(LearnProgress.Week(right: 42, xp: 420, learned: 6, days: 3), newWords: 34),
                       "Bu hafta: oyunda 34 yeni kelime gördün, 6 kelime öğrendin, 420 puan topladın.")
    }
}
