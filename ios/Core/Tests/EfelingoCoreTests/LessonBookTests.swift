// SPDX-License-Identifier: AGPL-3.0-only
// The cases of LessonBookTest.kt and AnkiFileTest.kt of the Android app: the game's lines and their words, kept on the
// phone to learn English from, and the file Anki reads.
import Foundation
import XCTest
@testable import EfelingoCore

final class LessonBookTests: XCTestCase {
    private var time: Int64 = 1_000_000

    private func book(_ file: URL? = nil) -> LessonBook { LessonBook(file: file, clock: { [unowned self] in self.time }) }

    private func tempFile() -> URL {
        FileManager.default.temporaryDirectory.appendingPathComponent("lessons-\(UUID().uuidString).json")
    }

    func testTheCardsAreTheWordsWithAMeaningAndALineToShowThem() {
        let book = book()
        book.record("The ship is leaving without us.", "Gemi bizsiz gidiyor.")
        book.define("ship", "Gemi")
        book.define("leaving", "leaving")
        XCTAssertEqual(book.cards(), [LessonBook.Card(word: "ship", meaning: "gemi", english: "The ship is leaving without us.",
                                                      turkish: "Gemi bizsiz gidiyor.")])
    }

    func testTheWordsWithAMeaningAreCounted() {
        let book = book()
        book.record("The ship is leaving without us.", "Gemi bizsiz gidiyor.")
        XCTAssertEqual(book.known(), 0)
        book.define("ship", "Gemi")
        book.define("leaving", "leaving")
        XCTAssertEqual(book.known(), 1)
    }

    func testALineIsKeptWithoutItsSpeaker() {
        let book = book()
        XCTAssertTrue(book.record("CAL - I have a bad feeling about this.", "CAL: İçimde kötü bir his var."))
        XCTAssertEqual(book.lines().map(\.english), ["I have a bad feeling about this."])
        XCTAssertEqual(book.lines().map(\.turkish), ["İçimde kötü bir his var."])
    }

    func testTheSameLineTwiceIsKeptOnce() {
        let book = book()
        XCTAssertTrue(book.record("Stay close to me.", "Yanımdan ayrılma."))
        XCTAssertFalse(book.record("stay close to me", "Yanımdan ayrılma"))
        XCTAssertEqual(book.lines().count, 1)
        XCTAssertEqual(book.frequent(5).first { $0.word == "close" }?.count, 1)
    }

    func testANewerTurkishOfTheSameLineTakesThePlaceOfTheOldOne() {
        let book = book()
        XCTAssertTrue(book.record("Stay close to the ship.", "Gemiye yakın."))
        XCTAssertTrue(book.record("Stay close to the ship.", "Gemiye yakın dur."))
        XCTAssertEqual(book.lines().map(\.turkish), ["Gemiye yakın dur."])
        XCTAssertEqual(book.frequent(5).first { $0.word == "ship" }?.count, 1)
    }

    func testALineThatGrewTakesThePlaceOfItsStart() {
        let book = book()
        XCTAssertTrue(book.record("Stay close to the", "Yakın dur"))
        time += 2_000
        XCTAssertTrue(book.record("Stay close to the ship.", "Gemiye yakın dur."))
        XCTAssertEqual(book.lines().map { "\($0.english) | \($0.turkish)" }, ["Stay close to the ship. | Gemiye yakın dur."])
        XCTAssertEqual(book.frequent(5).first { $0.word == "close" }?.count, 1)
        XCTAssertEqual(book.frequent(5).first { $0.word == "ship" }?.count, 1)
        XCTAssertFalse(book.record("Stay close to the", "Yakın dur"))     // the start read once more is not kept again
    }

    func testAnotherLineWithTheSameStartMuchLaterIsKeptOnItsOwn() {
        let book = book()
        book.record("Stay close to the", "Yakın dur")
        time += 5 * 60_000
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        XCTAssertEqual(book.lines().count, 2)
    }

    func testOnlyATurkishOfTheEnglishAsItStandsNowIsAnAnswerToIt() {
        let talk = Talk("Stay close to the", Box(0, 0, 0.5, 0.05), 0)
        let conversation = Conversation()
        conversation.add(talk)
        conversation.answer(talk, "Yakın dur", 1)
        XCTAssertTrue(talk.answersItsEnglish)
        talk.english = "Stay close to the ship."
        talk.version = 2
        XCTAssertFalse(talk.answersItsEnglish)          // still the Turkish of its start
        conversation.answer(talk, "Gemiye yakın dur.", 2)
        XCTAssertTrue(talk.answersItsEnglish)
    }

    func testALineWithoutWordsToLearnOrWithoutTurkishIsNotKept() {
        let book = book()
        XCTAssertFalse(book.record("", ""))
        XCTAssertFalse(book.record("Oh, okay, yes.", "Ah, tamam, evet."))
        XCTAssertFalse(book.record("Stay close to me.", ""))
        XCTAssertTrue(book.lines().isEmpty)
    }

    func testLittleWordsAndNamesAreNotWordsToLearn() {
        XCTAssertEqual(LessonBook.keys("Stay close to me, Merrin. I don't trust Kaz."), ["stay", "close", "trust"])
    }

    func testAShoutedLineStillHasWords() {
        XCTAssertEqual(LessonBook.keys("STAY CLOSE TO ME!"), ["stay", "close"])
    }

    func testACurlyApostropheIsAnApostrophe() {
        XCTAssertEqual(LessonBook.keys("We’re leaving."), ["leaving"])
    }

    func testEveryWordOfTheLineIsShownInOrder() {
        let words = LessonBook.tokens("Stay close, Merrin.")
        XCTAssertEqual(words.map(\.text), ["Stay", "close", "Merrin"])
        XCTAssertEqual(words.map(\.key), ["stay", "close", nil])
    }

    func testNewWordsLeaveOutTheMostCommonOnes() {
        XCTAssertEqual(LessonBook.fresh("I have a bad feeling about this."), ["feeling"])
    }

    func testTheLastLineShowsFourWordsTheLessCommonFirst() {
        XCTAssertEqual(LessonBook.lastWords("I have a bad feeling about this tomb."), ["feeling", "tomb", "bad", "about"])
    }

    func testTheMostHeardWordsLeaveOutTheCommonOnes() {
        let book = book()
        book.record("I have a bad feeling.", "Kötü bir his var.")
        book.record("A bad feeling again.", "Yine kötü bir his.")
        book.record("Find the tomb.", "Mezarı bul.")
        XCTAssertEqual(book.frequentFresh(2).map(\.word), ["feeling", "tomb"])
    }

    func testTheOldestLinesGoWhenTheBookIsFull() {
        let book = book()
        for n in 0..<(LessonBook.MOST_LINES + 5) { book.record("Remember number word\(n) carefully.", "Sayı \(n)") }
        XCTAssertEqual(book.lines().count, LessonBook.MOST_LINES)
        XCTAssertEqual(book.lines().first?.english, "Remember number word5 carefully.")
    }

    func testTheBookStaysOnThePhoneBetweenRuns() {
        let file = tempFile()
        defer { try? FileManager.default.removeItem(at: file) }
        let first = book(file)
        first.record("Stay close to me.", "Yanımdan ayrılma.")
        first.define("close", "Yakın.")
        first.answer("close", right: true)
        let again = book(file)
        XCTAssertEqual(again.lines().map(\.english), ["Stay close to me."])
        XCTAssertEqual(again.meaning("close"), "yakın")
        XCTAssertEqual(again.box("close"), 1)
    }

    func testAWordTheTranslatorKeepsAsItIsHasNoMeaning() {
        let book = book()
        book.record("Open the airlock.", "Hava kilidini aç.")
        book.define("airlock", "Airlock")
        XCTAssertNil(book.meaning("airlock"))
        XCTAssertFalse(book.undefined(10).contains("airlock"))
    }

    func testWordsWithoutMeaningComeMostSeenFirst() {
        let book = book()
        book.record("Stay close.", "Yakın dur.")
        book.record("Come close.", "Yaklaş.")
        XCTAssertEqual(book.undefined(10).first, "close")
        book.define("close", "yakın")
        XCTAssertFalse(book.undefined(10).contains("close"))
    }

    func testOnlyWordsNotYetAskedOfTheTranslatorAreMissing() {
        let book = book()
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        book.define("ship", "gemi")
        book.define("stay", "Stay")
        XCTAssertEqual(book.missing(["stay", "close", "ship", "elsewhere"]), ["close"])
    }

    func testARightAnswerWaitsLongerEachTimeAndAWrongOneComesBackNow() {
        let book = book()
        book.record("Stay close.", "Yakın dur.")
        book.answer("close", right: true)
        XCTAssertEqual(book.box("close"), 1)
        XCTAssertEqual(book.due("close"), time + LessonBook.WAITS[1])
        book.answer("close", right: true)
        XCTAssertEqual(book.box("close"), 2)
        XCTAssertEqual(book.due("close"), time + LessonBook.WAITS[2])
        book.answer("close", right: false)
        XCTAssertEqual(book.box("close"), 0)
        XCTAssertEqual(book.due("close"), time)
    }

    private func fiveWords() -> LessonBook {
        let book = book()
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        book.record("Trust the force.", "Güce güven.")
        book.record("Find the hidden tomb.", "Gizli mezarı bul.")
        for (word, meaning) in [("stay", "kal"), ("close", "yakın"), ("ship", "gemi"), ("trust", "güven"), ("force", "güç"),
                                ("find", "bul"), ("hidden", "gizli"), ("tomb", "mezar")] {
            book.define(word, meaning)
        }
        return book
    }

    func testTheQuizAsksAWordWithThreeOtherMeanings() throws {
        let book = fiveWords()
        var random = SeededRandom(seed: 7)
        let quiz = try XCTUnwrap(book.quiz(&random))
        XCTAssertEqual(quiz.options.count, 4)
        XCTAssertEqual(Set(quiz.options).count, 4)
        XCTAssertEqual(quiz.options[quiz.answer], book.meaning(quiz.word))
        XCTAssertTrue(LessonBook.keys(quiz.line.english).contains(quiz.word))
    }

    func testNoQuizWithFewerThanFourMeanings() {
        let book = book()
        book.record("Trust the force.", "Güce güven.")
        book.define("trust", "güven")
        book.define("force", "güç")
        var random = SeededRandom(seed: 1)
        XCTAssertNil(book.quiz(&random))
    }

    func testAWordAnsweredWrongIsAskedFirst() {
        let book = fiveWords()
        for word in ["stay", "close", "ship", "force", "find", "hidden", "tomb"] { book.answer(word, right: true) }
        book.answer("trust", right: false)
        var random = SeededRandom(seed: 3)
        XCTAssertEqual(book.quiz(&random)?.word, "trust")
    }

    func testTheWordJustAskedIsNotAskedAgainAtOnce() {
        let book = fiveWords()
        book.answer("trust", right: false)
        var random = SeededRandom(seed: 3)
        let quiz = book.quiz(&random, avoid: ["trust"])
        XCTAssertNotNil(quiz)
        XCTAssertNotEqual(quiz?.word, "trust")
    }

    func testAmongNewWordsTheMostSeenIsAskedFirst() {
        let book = fiveWords()
        book.record("Get to the ship now.", "Hemen gemiye git.")
        var random = SeededRandom(seed: 5)
        XCTAssertEqual(book.quiz(&random)?.word, "ship")
    }

    func testAnAnswerTellsWhenTheWordIsJustLearned() {
        let book = fiveWords()
        XCTAssertFalse(book.answer("ship", right: true))
        XCTAssertFalse(book.answer("ship", right: true))
        XCTAssertTrue(book.answer("ship", right: true))
        XCTAssertFalse(book.answer("ship", right: true))
        XCTAssertFalse(book.answer("tomb", right: false))
    }

    func testMatchingTakesFiveWordsWithDifferentMeaningsTheWeakOnesFirst() throws {
        let book = fiveWords()
        for word in ["stay", "close", "ship", "force", "find", "hidden", "tomb"] { book.answer(word, right: true) }
        book.answer("trust", right: false)
        var random = SeededRandom(seed: 4)
        let pairs = try XCTUnwrap(book.pairs(&random))
        XCTAssertEqual(pairs.count, 5)
        XCTAssertEqual(Set(pairs.map(\.meaning)).count, 5)
        XCTAssertTrue(pairs.contains(LessonBook.Pair(word: "trust", meaning: "güven")))
        for pair in pairs { XCTAssertEqual(book.meaning(pair.word), pair.meaning) }
    }

    func testNoMatchingWithFewerThanFourMeanings() {
        let book = book()
        book.record("Trust the force.", "Güce güven.")
        book.define("trust", "güven")
        book.define("force", "güç")
        var random = SeededRandom(seed: 1)
        XCTAssertNil(book.pairs(&random))
    }

    func testTheNewWordsOfTheWeekAreTheOnesFirstHeardSinceThen() {
        let book = book()
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        let since = time + 1
        time += 5_000
        book.record("Trust the ship.", "Gemiye güven.")
        XCTAssertEqual(book.newWords(since: since), 1)     // trust; ship was heard before
        XCTAssertEqual(book.newWords(since: 0), 4)
    }

    func testTheTallyCountsLinesWordsAndLearnedWords() {
        let book = fiveWords()
        for _ in 0..<3 { book.answer("ship", right: true) }
        XCTAssertEqual(book.tally(), LessonBook.Tally(lines: 3, words: 8, learned: 1))
    }

    func testClearingEmptiesTheBookAndItsFile() {
        let file = tempFile()
        defer { try? FileManager.default.removeItem(at: file) }
        let book = book(file)
        book.record("Stay close to me.", "Yanımdan ayrılma.")
        book.clear()
        XCTAssertTrue(book.lines().isEmpty)
        XCTAssertFalse(FileManager.default.fileExists(atPath: file.path))
        XCTAssertEqual(self.book(file).tally().lines, 0)
    }

    func testABrokenFileStartsAnEmptyBook() throws {
        let file = tempFile()
        defer { try? FileManager.default.removeItem(at: file) }
        try Data("{not json".utf8).write(to: file)
        XCTAssertEqual(book(file).tally(), LessonBook.Tally(lines: 0, words: 0, learned: 0))
    }
}

final class AnkiFileTests: XCTestCase {
    private func lines(_ cards: [LessonBook.Card]) -> [String] {
        AnkiFile.write(cards).components(separatedBy: "\n")
    }

    func testTheFileTellsAnkiHowToReadIt() {
        let lines = lines([LessonBook.Card(word: "leaving", meaning: "ayrılmak", english: "The ship is leaving without us.",
                                           turkish: "Gemi bizsiz gidiyor.")])
        XCTAssertEqual(Array(lines.prefix(4)), ["#separator:tab", "#html:true", "#deck:Efelingo", "#tags:efelingo"])
        XCTAssertEqual(lines[4], "leaving\tayrılmak<br><i>The ship is leaving without us.</i><br>Gemi bizsiz gidiyor.")
    }

    func testMarksAndTabsInTheTextsDoNotBreakTheFile() {
        let line = lines([LessonBook.Card(word: "a<b", meaning: "x\ty", english: "Tom & Jerry\nrun", turkish: "")])[4]
        XCTAssertEqual(line, "a&lt;b\tx y<br><i>Tom &amp; Jerry run</i>")
    }

    func testAWordWithoutAnExampleHasOnlyItsMeaning() {
        XCTAssertEqual(lines([LessonBook.Card(word: "ship", meaning: "gemi", english: "", turkish: "")])[4], "ship\tgemi")
    }
}
