// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// The cases of FreeTextTest.kt, GlossaryTest.kt, PhoneEngineTest.kt, SentencesTest.kt, SpeakerNameGuardTest.kt,
// TermProtectorTest.kt and TurkishSuffixTest.kt of the Android app: the phone's own translation keeps names and terms.
import XCTest
@testable import EfelingoCore

/// Gives back what it was given with "[tr] " in front (or what `answer` makes of it), and keeps every input.
private final class Machine {
    private(set) var inputs: [String] = []
    private let answer: (String) throws -> String

    init(_ answer: @escaping (String) throws -> String = { "[tr] \($0)" }) {
        self.answer = answer
    }

    func callAsFunction(_ input: String) throws -> String {
        inputs.append(input)
        return try answer(input)
    }
}

private func phone(_ machine: Machine, _ glossary: Glossary = .Empty) -> PhoneEngine {
    PhoneEngine(machine: { try machine($0) }, glossary: { glossary })
}

final class FreeTextTests: XCTestCase {
    private func engine(_ answers: [String: String]) -> (PhoneEngine, Machine) {
        let machine = Machine { answers[$0] ?? "?" }
        return (phone(machine), machine)
    }

    func testTheExclamationOfTheSourceIsKept() throws {
        let (engine, _) = engine(["Run!": "Koş."])
        XCTAssertEqual(try engine.translate(["Run!"]), ["Koş!"])
    }

    func testGameSlangIsMadePlainFirst() throws {
        let (engine, machine) = engine(["I've got your back.": "Arkanı kolluyorum."])
        XCTAssertEqual(try engine.translate(["I've got your six."]), ["Arkanı kolluyorum."])
        XCTAssertEqual(machine.inputs, ["I've got your back."])
    }

    func testAPoliteOrderBecomesInformalWhenTheLineSaysSen() throws {
        let (engine, _) = engine(["I told you.": "Sana söyledim.", "Wait!": "Bekleyin!"])
        XCTAssertEqual(try engine.translate(["I told you. Wait!"]), ["Sana söyledim. Bekle!"])
    }

    private func said(_ english: String, _ machine: String) throws -> String? {
        try engine([english: machine]).0.translate([english])[0]
    }

    func testAnOrderTheMachineGaveAsAnInfinitiveBecomesAnOrder() throws {
        XCTAssertEqual(try said("Do it now!", "Şimdi yapmak!"), "Şimdi yap!")
        XCTAssertEqual(try said("Help me!", "Bana yardım etmek!"), "Bana yardım et!")
        XCTAssertEqual(try said("Be careful.", "Dikkatli olmak."), "Dikkatli ol.")
        XCTAssertEqual(try said("Cal, wait.", "Cal, beklemek."), "Cal, bekle.")
        XCTAssertEqual(try said("Wait, what?", "Beklemek, ne?"), "Bekle, ne?")
        XCTAssertEqual(try said("Please wait.", "Lütfen beklemek."), "Lütfen bekle.")
        XCTAssertEqual(TurkishPostEdit.orders("WAIT!", "Beklemek!"), "Bekle!")
    }

    func testAForbiddingOrderBecomesAnOrderToo() throws {
        XCTAssertEqual(try said("Don't go!", "Gitmemek!"), "Gitme!")
        XCTAssertEqual(try said("Never give up.", "Asla pes etmemek."), "Asla pes etme.")
    }

    func testLetsBecomesLetUs() throws {
        XCTAssertEqual(try said("Let's go!", "Gitmek!"), "Gidelim!")
        XCTAssertEqual(try said("Let's do it.", "Hadi yapmak."), "Hadi yapalım.")
        XCTAssertEqual(try said("Let's wait here.", "Burada beklemek."), "Burada bekleyelim.")
        XCTAssertEqual(try said("Let's help them.", "Onlara yardım etmek."), "Onlara yardım edelim.")
        XCTAssertEqual(try said("Come on, let's go!", "Hadi, gitmek!"), "Hadi, gidelim!")
    }

    func testAShortPromptBecomesAnOrder() throws {
        XCTAssertEqual(try said("Meditate", "Meditasyon yapmak"), "Meditasyon yap")
        XCTAssertEqual(try said("Continue", "Devam etmek"), "Devam et")
        XCTAssertEqual(try said("Hold to skip", "Atlamak için basılı tutmak"), "Atlamak için basılı tut")
    }

    func testAnInfinitiveThatIsNoOrderStays() throws {
        XCTAssertEqual(try said("My goal is to win.", "Amacım kazanmak."), "Amacım kazanmak.")
        XCTAssertEqual(try said("I want to go.", "Gitmek istiyorum."), "Gitmek istiyorum.")
        XCTAssertEqual(try said("To win", "Kazanmak"), "Kazanmak")
        XCTAssertEqual(try said("Swimming", "Yüzmek"), "Yüzmek")
        XCTAssertEqual(try said("Look, a river.", "Bak, bir ırmak."), "Bak, bir ırmak.")
    }

    func testOnlyTheInfinitiveEndingAPartOfTheOrderChanges() throws {
        XCTAssertEqual(try said("Keep moving, we have to leave.", "Hareket etmeye devam etmek, ayrılmak zorundayız."),
                       "Hareket etmeye devam et, ayrılmak zorundayız.")
    }
}

final class GlossaryTests: XCTestCase {
    func testPackNamesAreKept() {
        let found = Glossary.of(GamePack(names: ["Aiden Pearce", "Marcus"])).find("Marcus met Aiden Pearce")
        XCTAssertEqual(found.map(\.english), ["Marcus", "Aiden Pearce"])
        XCTAssertTrue(found.allSatisfy { $0.turkish == $0.english })
    }

    func testPackTermIsUsed() {
        let glossary = Glossary.of(GamePack(terms: ["fixer": "tetikçi"]))
        XCTAssertEqual(glossary.turkish("fixer"), "tetikçi")
        XCTAssertEqual(glossary.turkish("Fixer"), "tetikçi")
    }

    func testATermIsFoundOnlyAsAWholeWord() {
        let glossary = Glossary.of(GamePack(terms: ["fixer": "tetikçi"]))
        XCTAssertEqual(glossary.find("The prefixers are here").map(\.english), [])
    }
}

final class PhoneEngineTests: XCTestCase {
    func testTheNameIsTelefonSoItsAnswersAreKept() {
        XCTAssertEqual(phone(Machine()).name, "Telefon")
        XCTAssertNotEqual(phone(Machine()).name, ROUGH)
    }

    func testSpeakerNameIsNotTranslated() throws {
        let machine = Machine()
        let answer = try XCTUnwrap(try phone(machine).translate(["MARCUS: We go now."])[0])
        XCTAssertTrue(answer.hasPrefix("MARCUS: "), answer)
        XCTAssertFalse(machine.inputs.contains { $0.contains("MARCUS") }, "\(machine.inputs)")
    }

    func testShortSentenceGetsContext() throws {
        let machine = Machine()
        _ = try phone(machine).translate(["We go now. Okay."])
        XCTAssertTrue(machine.inputs.contains { $0.contains("We go now.") && $0.contains("Okay.") }, "\(machine.inputs)")
    }

    func testKeptNameIsNotGivenToTheMachine() throws {
        let machine = Machine()
        let glossary = Glossary.of(GamePack(names: ["Marcus"]))
        let answer = try XCTUnwrap(try phone(machine, glossary).translate(["Marcus, we have to leave the city now."])[0])
        XCTAssertFalse(machine.inputs.contains { $0.contains("Marcus") }, "\(machine.inputs)")
        XCTAssertTrue(answer.contains("Marcus"), answer)
    }

    func testAllCapsLineGoesInSentenceCase() throws {
        let machine = Machine()
        _ = try phone(machine).translate(["WE GO NOW."])
        XCTAssertEqual(machine.inputs, ["We go now."])
    }

    func testMachineFailureGivesNull() throws {
        struct Timeout: Error {}
        let engine = phone(Machine { _ in throw Timeout() })
        XCTAssertEqual(try engine.translate(["We go now.", "Run!"]), [nil, nil])
    }

    func testALostTermIsTranslatedAgainWithoutProtection() throws {
        let glossary = Glossary.of(GamePack(names: ["Marcus"]))
        let machine = Machine { $0.contains("Zarmon") ? "Onu bul." : "Marcus'u bul." }
        XCTAssertEqual(try phone(machine, glossary).translate(["Find Marcus before the police do."]), ["Marcus'u bul."])
    }

    func testTextsOfOneCallAreNotEachOthersContext() throws {
        let machine = Machine()
        _ = try phone(machine).translate(["Options", "Map"])
        XCTAssertEqual(machine.inputs, ["Options", "Map"])
    }

    func testTheSeparatorAnswerIsTakenOnlyWhenItIsClear() {
        XCTAssertEqual(PhoneEngine.afterSeparator("Gidiyoruz. *** Tamam.", "Okay."), "Tamam.")
        XCTAssertNil(PhoneEngine.afterSeparator("Gidiyoruz. Tamam.", "Okay."))
        XCTAssertNil(PhoneEngine.afterSeparator("Gidiyoruz. **** Tamam.", "Okay."))
        XCTAssertNil(PhoneEngine.afterSeparator("*** Tamam.", "Okay."))
        XCTAssertTrue(PhoneEngine.isShort("Okay."))
        XCTAssertFalse(PhoneEngine.isShort("We have to go now."))
    }
}

final class RecentLinesTests: XCTestCase {
    func testTheLineBeforeIsTheContextUntilItIsOld() {
        var now = 0.0
        let recent = RecentLines(clock: { now })
        XCTAssertNil(recent.shown("We go now."))
        now = 5
        XCTAssertEqual(recent.shown("Okay."), "We go now.")
        // the same line read again keeps its context
        now = 6
        XCTAssertEqual(recent.shown("Okay."), "We go now.")
        now = 6 + RecentLines.MAX_AGE + 1
        XCTAssertNil(recent.shown("Fine."))
    }
}

final class SentencesTests: XCTestCase {
    func testSentencesAreSplitAtTheirEnds() {
        XCTAssertEqual(Sentences.split("We go now. Okay?"), ["We go now.", "Okay?"])
    }

    func testAbbreviationsAndSmallLettersDoNotEndASentence() {
        XCTAssertEqual(Sentences.split("Mr. Smith is here."), ["Mr. Smith is here."])
        XCTAssertEqual(Sentences.split("Wait... what is that?"), ["Wait... what is that?"])
    }

    func testAllCapitalsBecomeSentenceCaseButNamesStayCapital() {
        XCTAssertEqual(Sentences.normalizeCase("WE GO NOW, MARCUS.", ["marcus"]), "We go now, Marcus.")
        XCTAssertEqual(Sentences.normalizeCase("We go now."), "We go now.")
    }

    func testALabelAndADashStayOutOfTheTranslation() {
        let pieces = Sentences.pieces("ATREUS: Father, look! - Run.")
        XCTAssertEqual(pieces.first, Sentences.Piece(text: "ATREUS: ", translate: false))
        XCTAssertEqual(pieces.compactMap(Sentences.labelName), ["ATREUS"])
        XCTAssertEqual(Sentences.split("- Run now. Go!"), ["Run now.", "Go!"])
        // a heading is no name: it is translated
        XCTAssertEqual(Sentences.split("Note: Save often."), ["Note: Save often."])
    }

    func testAReplyBelowIsItsOwnTalk() {
        XCTAssertEqual(Sentences.pieces("We go now.\nNo, we stay.").filter(\.translate).map(\.text), ["We go now.", "No, we stay."])
        XCTAssertEqual(Sentences.split("We have to\ngo now."), ["We have to go now."])
    }
}

/// Names learned from speaker labels are kept untranslated inside sentences.
final class SpeakerNameGuardTests: XCTestCase {
    func testSpeakerNamesAreKeptOnlyWhenWrittenAsNames() {
        let names = SpeakerNameGuard()
        names.learn("OLD MAN")
        names.learn("Freya")
        XCTAssertEqual(names.protected, ["Freya"])
        names.learn("CAPTAIN PRICE")
        names.learn("Ghost")
        names.learn("RADIO")
        XCTAssertEqual(names.protected, ["Freya", "Ghost", "Price"])
        XCTAssertEqual(SpeakerNameGuard.occurring(names.protected, "Ghost, ghostly ghost. Price!", exact: true), ["Ghost", "Price"])
        XCTAssertEqual(SpeakerNameGuard.occurring(["Ghost"], "a ghostly ghost", exact: true), [])
        let base = Glossary.of(GamePack(names: ["Kratos"]))
        let glossary = base.keepingNames(names.protected, "Price, get down! The price is high.")
        XCTAssertEqual(glossary.find("Price, get down! The price is high. Pricey.").map(\.english), ["Price"])
        // a name that is not in the line is not added; the glossary stays the same
        XCTAssertTrue(base === base.keepingNames(names.protected, "Nothing here."))
    }

    func testLearnedSpeakerNameIsKeptInsideSentences() throws {
        let answers = [
            "Move.": "Hareket et.",
            "Zarmon, get down right now!": "Zarmon, hemen yere yat!",
            "The price is Pricey.": "Fiyat pahalı.",
            "Soldier, get down right now!": "Asker, hemen yere yat!",
        ]
        let machine = Machine { answers[$0] ?? "?" }
        let engine = phone(machine)
        _ = try engine.translate(["PRICE: Move."])
        XCTAssertEqual(try engine.translate(["Price, get down right now!"]), ["Price, hemen yere yat!"])
        XCTAssertEqual(try engine.translate(["The price is Pricey."]), ["Fiyat pahalı."])
        _ = try engine.translate(["SOLDIER: Move."])
        XCTAssertEqual(try engine.translate(["Soldier, get down right now!"]), ["Asker, hemen yere yat!"])
        XCTAssertEqual(machine.inputs, ["Move.", "Zarmon, get down right now!", "The price is Pricey.",
                                        "The price is Pricey. *** Move.", "Move.", "Soldier, get down right now!"])
        // the translator splits the name off the line and gives only the sentence; the name is told on its own
        let separated = phone(machine)
        separated.noteSpeaker("Price")
        XCTAssertEqual(try separated.translate(["Price, get down right now!"]), ["Price, hemen yere yat!"])
    }
}

final class TermProtectorTests: XCTestCase {
    private let glossary = Glossary.of(GamePack(names: ["Aiden Pearce", "Marcus"]))

    func testProtectedTermComesBack() throws {
        let hidden = TermProtector.protect("Aiden Pearce is here", glossary)
        XCTAssertFalse(hidden.text.contains("Aiden"))
        XCTAssertEqual(hidden.slots.count, 1)
        let placeholder = try XCTUnwrap(hidden.slots.first).placeholder
        XCTAssertEqual(TermProtector.restore("\(placeholder) burada", hidden.slots), "Aiden Pearce burada")
    }

    func testLostPlaceholderGivesNull() {
        let hidden = TermProtector.protect("Aiden Pearce is here", glossary)
        XCTAssertNil(TermProtector.restore("O burada", hidden.slots))
    }

    func testTheSuffixIsMadeAgainForTheRealName() throws {
        let hidden = TermProtector.protect("Talk to Aiden Pearce.", glossary)
        let placeholder = try XCTUnwrap(hidden.slots.first).placeholder
        XCTAssertEqual(TermProtector.restore("\(placeholder)'la konuş.", hidden.slots), "Aiden Pearce'yle konuş.")
    }

    func testAPlaceholderAlreadyInTheTextIsNotUsed() {
        let first = TermProtector.placeholders[0]
        let hidden = TermProtector.protect("\(first) met Marcus", glossary)
        XCTAssertEqual(hidden.slots.map(\.placeholder), [TermProtector.placeholders[1]])
    }

    func testAPackTermGoesInItsTurkish() {
        let terms = Glossary.of(GamePack(terms: ["fixer": "tetikçi"]))
        let hidden = TermProtector.protect("Call the fixer.", terms)
        let placeholder = hidden.slots[0].placeholder
        XCTAssertEqual(TermProtector.restore("\(placeholder)'yı ara.", hidden.slots), "Tetikçiyi ara.")
    }
}

final class TurkishSuffixTests: XCTestCase {
    func testSuffixFollowsTheName() {
        XCTAssertEqual(TurkishSuffix.attach("Aiden", "a"), "Aiden'e")
        XCTAssertEqual(TurkishSuffix.attach("Marcus", "ı"), "Marcus'u")
        XCTAssertEqual(TurkishSuffix.attach("Chicago", "da"), "Chicago'da")
    }

    func testAVowelEndGetsItsBufferLetter() {
        XCTAssertEqual(TurkishSuffix.attach("Freya", "ya"), "Freya'ya")
    }

    func testACommonNounIsJoinedAndSoftened() {
        XCTAssertEqual(TurkishSuffix.attach("kılıç", "ı"), "kılıcı")
    }

    func testAVoicelessEndHardensTheD() {
        XCTAssertEqual(TurkishSuffix.attach("Kratos", "da"), "Kratos'ta")
    }
}
