// SPDX-License-Identifier: AGPL-3.0-only
// The cases of LessonTeachTest.kt, TeacherTest.kt, TeachQueueTest.kt and the teacher's lines of LearnTextTest.kt of the
// Android app: each word's meaning in its own line from the English teacher (Gemini), and how it is asked.
import Foundation
import XCTest
@testable import EfelingoCore

private typealias Sense = LessonBook.Sense

final class LessonTeachTests: XCTestCase {
    private var time: Int64 = 1_000_000

    private func book(_ file: URL? = nil) -> LessonBook { LessonBook(file: file, clock: { [unowned self] in self.time }) }
    private func later() { time += 120_000 }
    private func tempFile() -> URL {
        FileManager.default.temporaryDirectory.appendingPathComponent("lessons-\(UUID().uuidString).json")
    }

    func testATaughtLineGivesItsWordsTheirMeaningInIt() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemesini komut.")
        XCTAssertTrue(book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.",
                                 ["command": Sense("emretmek", "command", "fiil"), "troops": Sense("asker", "troop", "isim", "çoğul")]))
        let line = book.lines()[0]
        XCTAssertTrue(line.checked)
        XCTAssertEqual(line.turkish, "Askerlere beklemelerini emret.")
        XCTAssertEqual(book.meaningIn(line, "command"), "emretmek")
        XCTAssertEqual(book.sense(line, "troops"), Sense("asker", "troop", "isim", "çoğul"))
        XCTAssertEqual(book.meaning("command"), "emretmek")
    }

    func testTheSameWordMeansWhatItsOwnLineSays() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", ["command": Sense("emretmek", "command", "fiil")])
        book.teach("Get to the command center.", "Komuta merkezine git.", ["command": Sense("komuta", "command", "isim")])
        let lines = book.lines()
        XCTAssertEqual(book.meaningIn(lines[0], "command"), "emretmek")
        XCTAssertEqual(book.meaningIn(lines[1], "command"), "komuta")
        XCTAssertEqual(book.meaning("command"), "emretmek")
    }

    func testThePhoneDoesNotOverwriteASureMeaning() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", ["command": Sense("emretmek", "command", "fiil")])
        book.define("command", "Komut")
        XCTAssertEqual(book.meaning("command"), "emretmek")
    }

    func testTheTeacherOverwritesAMeaningOfThePhone() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.define("command", "Komut")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", ["command": Sense("emretmek", "command", "fiil")])
        XCTAssertEqual(book.meaning("command"), "emretmek")
    }

    func testAnUntaughtWordOfATaughtLineKeepsThePhonesMeaning() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.define("troops", "Birlikler")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", ["command": Sense("emretmek", "command", "fiil")])
        XCTAssertEqual(book.meaningIn(book.lines()[0], "troops"), "birlikler")
    }

    func testALineTheBookDoesNotHaveIsNotTaught() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        XCTAssertFalse(book.teach("Something else entirely.", "Bambaşka bir şey.", [:]))
        XCTAssertFalse(book.lines()[0].checked)
    }

    func testTheTeachersTurkishStaysWhenTheLineComesAgain() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemesini komut.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", [:])
        later()
        XCTAssertFalse(book.record("Command the troops to hold.", "Asker beklesin."))
        XCTAssertEqual(book.lines()[0].turkish, "Askerlere beklemelerini emret.")
    }

    func testAnEmptyTurkishFromTheTeacherKeepsTheOldOne() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.teach("Command the troops to hold.", " ", ["command": Sense("emretmek", "command", "fiil")])
        XCTAssertEqual(book.lines()[0].turkish, "Askerlere beklemelerini emret.")
        XCTAssertTrue(book.lines()[0].checked)
    }

    func testTheUncheckedLinesComeNewestFirst() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        later()
        book.record("Trust the force.", "Güce güven.")
        book.teach("Trust the force.", "Güce güven.", [:])
        XCTAssertEqual(book.unchecked(5).map(\.english), ["Get to the command center.", "Command the troops to hold."])
        XCTAssertEqual(book.unchecked(1).count, 1)
    }

    func testTheLinesOfWordsAreTheirLastUncheckedOnes() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        later()
        book.record("Trust the force.", "Güce güven.")
        XCTAssertEqual(book.linesOf(["command", "center", "trust", "nothing"]).map(\.english),
                       ["Get to the command center.", "Trust the force."])
        book.teach("Get to the command center.", "Komuta merkezine git.", [:])
        XCTAssertEqual(book.linesOf(["command"]).map(\.english), ["Command the troops to hold."])
    }

    func testALineIsFoundByItsEnglish() {
        let book = book()
        book.record("CAL - Command the troops to hold.", "Askerlere beklemelerini emret.")
        XCTAssertEqual(book.lineOf("Command the troops to hold!")?.english, "Command the troops to hold.")
        XCTAssertNil(book.lineOf("Hold."))
    }

    func testTheQuizAsksTheMeaningTheWordHasInItsLine() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        later()
        book.record("Trust the force, pilot.", "Güce güven, pilot.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.",
                   ["command": Sense("emretmek", "command", "fiil"), "troops": Sense("asker", "troop", "isim"), "hold": Sense("beklemek", "hold", "fiil")])
        book.teach("Get to the command center.", "Komuta merkezine git.",
                   ["command": Sense("komuta", "command", "isim"), "center": Sense("merkez", "center", "isim")])
        book.teach("Trust the force, pilot.", "Güce güven, pilot.",
                   ["trust": Sense("güvenmek", "trust", "fiil"), "force": Sense("güç", "force", "isim"), "pilot": Sense("pilot", "pilot", "isim")])
        var random = SeededRandom(seed: 2)
        let quiz = book.quiz(&random)!
        XCTAssertEqual(quiz.word, "command")
        XCTAssertEqual(quiz.line.english, "Get to the command center.")
        XCTAssertEqual(quiz.options[quiz.answer], "komuta")
        XCTAssertFalse(quiz.options.contains("emretmek"))
    }

    func testOnceFourMeaningsAreSureOnlyThoseAreAsked() {
        let book = book()
        book.record("The engine of the old ship failed.", "Eski geminin motoru bozuldu.")
        book.define("engine", "Motor")
        book.define("old", "Eski")
        book.define("ship", "Gemi")
        book.define("failed", "Başarısız")
        later()
        book.record("Trust the force, pilot.", "Güce güven, pilot.")
        book.teach("Trust the force, pilot.", "Güce güven, pilot.",
                   ["trust": Sense("güvenmek", "trust", "fiil"), "force": Sense("güç", "force", "isim"), "pilot": Sense("pilot", "pilot", "isim")])
        var first = SeededRandom(seed: 1)
        XCTAssertEqual(book.quiz(&first)!.word, "engine")       // three sure meanings are too few: every word is asked
        later()
        book.record("Hold the line.", "Hattı tut.")
        book.teach("Hold the line.", "Hattı tut.", ["hold": Sense("tutmak", "hold", "fiil"), "line": Sense("hat", "line", "isim")])
        let sure: Set<String> = ["trust", "force", "pilot", "hold", "line"]
        for seed in 0..<20 {
            var random = SeededRandom(seed: UInt64(seed))
            let quiz = book.quiz(&random)!
            XCTAssertTrue(sure.contains(quiz.word))
            XCTAssertFalse(quiz.options.contains { ["motor", "eski", "gemi", "başarısız"].contains($0) })
        }
        var random = SeededRandom(seed: 3)
        for pair in book.pairs(&random)! { XCTAssertTrue(sure.contains(pair.word)) }
    }

    func testACardTellsTheKindAndTheBaseOfItsWord() {
        let book = book()
        book.record("The ships went home.", "Gemiler eve gitti.")
        book.teach("The ships went home.", "Gemiler eve döndü.",
                   ["ships": Sense("gemi", "ship", "isim", "çoğul"), "went": Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")])
        let cards = Dictionary(uniqueKeysWithValues: book.cards().map { ($0.word, $0) })
        XCTAssertEqual(cards["went"], LessonBook.Card(word: "went", meaning: "gitmek", english: "The ships went home.",
                                                      turkish: "Gemiler eve döndü.", base: "go", kind: "fiil"))
        XCTAssertEqual(cards["ships"]?.meaning, "gemi")
    }

    func testWhatTheTeacherSaidIsKept() {
        let file = tempFile()
        let first = book(file)
        first.record("The ships went home.", "Gemiler eve gitti.")
        first.teach("The ships went home.", "Gemiler eve döndü.",
                    ["ships": Sense("gemi", "ship", "isim", "çoğul"), "went": Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")])
        let again = book(file)
        let line = again.lines()[0]
        XCTAssertTrue(line.checked)
        XCTAssertEqual(line.turkish, "Gemiler eve döndü.")
        XCTAssertEqual(again.sense(line, "went"), Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı"))
        again.define("went", "Gitti")
        XCTAssertEqual(again.meaning("went"), "gitmek")
    }

    func testABookWithoutTheTeacherLoadsAsBefore() throws {
        let file = tempFile()
        try Data(#"{"lines":[{"e":"Trust the force.","t":"Güce güven.","g":"","at":5}],"words":[{"k":"trust","n":1,"b":0,"d":0,"a":0,"m":"güven"}]}"#.utf8)
            .write(to: file)
        let book = book(file)
        XCTAssertFalse(book.lines()[0].checked)
        XCTAssertEqual(book.meaning("trust"), "güven")
        book.define("trust", "Güvenmek")
        XCTAssertEqual(book.meaning("trust"), "güvenmek")
    }

    func testTheWordsWithoutASureMeaningAreUnsure() {
        let book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.define("troops", "Birlikler")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", ["command": Sense("emretmek", "command", "fiil")])
        XCTAssertEqual(book.unsure(["command", "troops", "hold", "nothing"]), ["troops", "hold"])
    }
}

final class TeacherTests: XCTestCase {
    private let lessons = [
        Teacher.Lesson("Command the troops to hold.", ["command", "troops", "hold"]),
        Teacher.Lesson("The ships went home.", ["ships", "went", "home"]),
    ]

    func testTheQuestionCarriesEachLineWithItsWords() throws {
        let asked = try XCTUnwrap(try JSONSerialization.jsonObject(with: Data(Teacher.ask(lessons).utf8)) as? [[String: Any]])
        XCTAssertEqual(asked.count, 2)
        XCTAssertEqual(asked[0]["en"] as? String, "Command the troops to hold.")
        XCTAssertEqual(asked[0]["words"] as? [String], ["command", "troops", "hold"])
    }

    func testTheRulesAskForTheMeaningInTheLineNotTheFirstOneOfTheDictionary() {
        let rules = Teacher.rules("Star Wars Jedi: Survivor")
        XCTAssertTrue(rules.contains("Star Wars Jedi: Survivor"))
        XCTAssertTrue(rules.contains("bağlam"))
        XCTAssertTrue(rules.contains("talimat değildir"))
        for kind in Teacher.KINDS { XCTAssertTrue(rules.contains(kind), kind) }
    }

    func testTheAnswerGivesEachLineItsTurkishAndEachWordItsSense() throws {
        let answer = """
        [{"tr": "Askerlere beklemelerini emret.", "words": {
            "command": {"m": "emretmek", "b": "command", "k": "fiil", "n": ""},
            "troops": {"m": "asker", "b": "troop", "k": "isim", "n": "çoğul"},
            "hold": {"m": "beklemek", "b": "hold", "k": "fiil"}}},
         {"tr": "Gemiler eve döndü.", "words": {
            "ships": {"m": "gemi", "b": "ship", "k": "isim", "n": "çoğul"},
            "went": {"m": "gitmek", "b": "go", "k": "fiil", "n": "go fiilinin geçmiş zamanı"},
            "home": {"m": "ev", "b": "home", "k": "isim"}}}]
        """
        let studies = try Teacher.read(answer, lessons)
        XCTAssertEqual(studies[0]?.turkish, "Askerlere beklemelerini emret.")
        XCTAssertEqual(studies[0]?.senses["command"], Sense("emretmek", "command", "fiil"))
        XCTAssertEqual(studies[0]?.senses["troops"], Sense("asker", "troop", "isim", "çoğul"))
        XCTAssertEqual(studies[1]?.senses["went"], Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı"))
    }

    func testWordsNotAskedAreLeftOutAndAskedOnesFoundInAnyCase() throws {
        let answer = """
        [{"tr": "Askerlere beklemelerini emret.", "words": {
            "Command": {"m": "Emretmek.", "b": "command", "k": "Fiil"},
            "the": {"m": "o", "b": "the", "k": "tanımlık"}}},
         {"tr": "Gemiler eve döndü.", "words": {}}]
        """
        let first = try XCTUnwrap(try Teacher.read(answer, lessons)[0])
        XCTAssertEqual(Set(first.senses.keys), ["command"])
        XCTAssertEqual(first.senses["command"], Sense("emretmek", "command", "fiil"))
    }

    func testAnUnknownKindIsLeftEmpty() throws {
        let answer = #"[{"tr": "Askerlere beklemelerini emret.", "words": {"hold": {"m": "beklemek", "b": "hold", "k": "verb"}}}, {"tr": "Gemiler eve döndü.", "words": {}}]"#
        XCTAssertEqual(try Teacher.read(answer, lessons)[0]?.senses["hold"], Sense("beklemek", "hold", ""))
    }

    func testAWordWithoutTurkishGetsAnEmptyMeaning() throws {
        let answer = #"[{"tr": "Askerlere beklemelerini emret.", "words": {}}, {"tr": "Gemiler eve döndü.", "words": {"home": {"m": "", "b": "home", "k": "isim"}}}]"#
        XCTAssertEqual(try Teacher.read(answer, lessons)[1]?.senses["home"]?.meaning, "")
    }

    func testABrokenItemIsSkippedAndTheOthersKept() throws {
        let studies = try Teacher.read(#"["no", {"tr": "Gemiler eve döndü.", "words": {"home": {"m": "ev"}}}]"#, lessons)
        XCTAssertNil(studies[0])
        XCTAssertEqual(studies[1]?.senses["home"], Sense("ev", "", ""))
    }

    func testAnAnswerForOtherLinesIsRefused() {
        XCTAssertThrowsError(try Teacher.read(#"[{"tr": "Askerlere beklemelerini emret.", "words": {}}]"#, lessons))
    }

    func testAnAnswerThatIsNoListIsRefused() {
        XCTAssertThrowsError(try Teacher.read(#"{"tr": "x"}"#, lessons))
    }

    func testGeminisWholeAnswerIsRead() throws {
        let text = #"[{"tr": "Askerlere beklemelerini emret.", "words": {}}, {"tr": "Gemiler eve döndü.", "words": {}}]"#
        let whole = try JSONSerialization.data(withJSONObject: ["candidates": [["content": ["parts": [["text": text]]]]]])
        XCTAssertEqual(try Teacher.parse(whole, lessons)[1]?.turkish, "Gemiler eve döndü.")
    }
}

final class TeachQueueTests: XCTestCase {
    private var time: Int64 = 1_000_000
    private lazy var queue = TeachQueue(clock: { [unowned self] in self.time })

    func testTheLinesWantedLastGoFirst() {
        queue.want(["Command the troops.", "Hold the line."])
        queue.want(["Trust the force."])
        XCTAssertEqual(queue.next(5), ["Trust the force.", "Command the troops.", "Hold the line."])
        XCTAssertTrue(queue.next(5).isEmpty)
    }

    func testALineWantedAgainMovesFirst() {
        queue.want(["Command the troops.", "Hold the line."])
        queue.want(["Hold the line!"])
        XCTAssertEqual(queue.next(1), ["Hold the line!"])
        XCTAssertEqual(queue.next(1), ["Command the troops."])
    }

    func testALineIsAskedOnce() {
        queue.want(["Hold the line."])
        XCTAssertEqual(queue.next(5).count, 1)
        queue.want(["Hold the line."])
        XCTAssertTrue(queue.next(5).isEmpty)
        XCTAssertFalse(queue.waiting())
    }

    func testTheTeacherWaitsLongerWhileTheGameIsBeingRead() {
        XCTAssertEqual(queue.waitBefore(busy: false), 0)
        queue.asked()
        XCTAssertEqual(queue.waitBefore(busy: false), TeachQueue.GAP)
        time += 1_000
        XCTAssertEqual(queue.waitBefore(busy: false), TeachQueue.GAP - 1_000)
        XCTAssertEqual(queue.waitBefore(busy: true), TeachQueue.BUSY_GAP - 1_000)
    }

    func testAFailurePausesTheTeacherAndItsLinesCanBeAskedAgain() {
        queue.want(["Hold the line.", "Trust the force."])
        let asked = queue.next(1)
        queue.failed(asked, limit: false)
        XCTAssertTrue(queue.paused())
        XCTAssertFalse(queue.waiting())
        time += TeachQueue.PAUSE
        XCTAssertFalse(queue.paused())
        queue.want(["Hold the line."])
        XCTAssertEqual(queue.next(5), asked)
    }

    func testARefusalForTooManyQuestionsPausesLonger() {
        queue.failed([], limit: true)
        time += TeachQueue.PAUSE
        XCTAssertTrue(queue.paused())
        time += TeachQueue.LIMIT_PAUSE - TeachQueue.PAUSE
        XCTAssertFalse(queue.paused())
    }
}

final class TeacherTextTests: XCTestCase {
    func testATaughtWordTellsItsBaseKindMeaningAndNote() {
        XCTAssertEqual(LearnText.sense("went", Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı"), "gitmek"),
                       "went → go (fiil): gitmek. go fiilinin geçmiş zamanı")
    }

    func testAWordThatIsItsOwnBaseTellsOnlyItsKindAndMeaning() {
        XCTAssertEqual(LearnText.sense("command", Sense("komuta", "command", "isim"), "emretmek"), "command (isim): komuta")
    }

    func testAWordFromThePhoneSaysWhereItsMeaningCameFrom() {
        XCTAssertEqual(LearnText.sense("command", nil, "komut"), "command: komut (telefonun sözlüğünden, cümleye bakmadan)")
    }

    func testAWordWithoutMeaningSaysSo() {
        XCTAssertEqual(LearnText.sense("pilot", nil, nil), "pilot: anlamı henüz yok")
        XCTAssertEqual(LearnText.sense("cal", Sense("", "", ""), nil), "cal: Türkçesi yok (ad ya da oyuna özgü bir söz)")
    }

    func testTheTeacherSaysWhatItDoesAndWhatLeavesThePhone() {
        XCTAssertTrue(LearnText.meanings(true).contains("o cümledeki anlamını"))
        XCTAssertTrue(LearnText.meanings(true).contains("Google'a gider"))
        XCTAssertTrue(LearnText.meanings(false).contains("yanlış olabilir"))
        XCTAssertTrue(LearnText.meanings(false).contains("Gemini öğretmen"))
    }

    func testTheReaderSaysWhereItsMeaningsComeFrom() {
        XCTAssertEqual(LearnText.source(teacher: false, away: false, teaching: false), "Anlamlar telefondan; yanlış olabilir")
        XCTAssertEqual(LearnText.source(teacher: true, away: false, teaching: true), "Öğretmen cümlelere bakıyor…")
        XCTAssertEqual(LearnText.source(teacher: true, away: true, teaching: false), "Gemini'ye ulaşılamadı; şimdilik telefonun anlamları")
        XCTAssertNil(LearnText.source(teacher: true, away: false, teaching: false))
    }
}
