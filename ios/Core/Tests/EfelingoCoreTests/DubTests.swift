// SPDX-License-Identifier: AGPL-3.0-only
// The same cases as DubTest.kt on the Android phone.
import Foundation
import XCTest
@testable import EfelingoCore

final class DubTests: XCTestCase {
    private let a = DubLine(who: "CAL", words: "Bir.")
    private let b = DubLine(who: "CAL", words: "İki.")
    private let c = DubLine(who: nil, words: "Üç.")
    private let d = DubLine(who: nil, words: "Dört.")

    func testTheSpeedsOfTheDublajPage() {
        XCTAssertEqual(DubText.speed("normal"), 1)
        XCTAssertEqual(DubText.speed("fast"), 1.25)
        XCTAssertEqual(DubText.speed("faster"), 1.5)
        XCTAssertEqual(DubText.speed("?"), 1)
    }

    func testALineBeingSaidIsNeverCut() throws {
        let queue = DubQueue(speed: 1, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a))
        XCTAssertEqual(first.line, a)
        XCTAssertEqual(first.speed, 1)
        XCTAssertNil(queue.add(b))
        let second = try XCTUnwrap(queue.done(first.id))
        XCTAssertEqual(second.line, b)
        XCTAssertEqual(second.speed, 1.15, accuracy: 0.001)
        XCTAssertNil(queue.done(second.id))
    }

    func testOnlyTheNewestTwoLinesWait() throws {
        let queue = DubQueue(speed: 1, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a))
        XCTAssertNil(queue.add(b))
        XCTAssertNil(queue.add(c))
        XCTAssertNil(queue.add(d))
        let second = try XCTUnwrap(queue.done(first.id))
        XCTAssertEqual(second.line, c)
        XCTAssertEqual(second.speed, 1.3, accuracy: 0.001)
        let third = try XCTUnwrap(queue.done(second.id))
        XCTAssertEqual(third.line, d)
        XCTAssertEqual(third.speed, 1.15, accuracy: 0.001)
        XCTAssertNil(queue.done(third.id))
    }

    func testCatchingUpIsNeverFasterThanTwice() throws {
        let queue = DubQueue(speed: 1.5, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a))
        _ = queue.add(b); _ = queue.add(c)
        XCTAssertEqual(try XCTUnwrap(queue.done(first.id)).speed, 1.95, accuracy: 0.001)
        let fast = DubQueue(speed: 1.8, clock: { 0 })
        let one = try XCTUnwrap(fast.add(a))
        _ = fast.add(b); _ = fast.add(c)
        XCTAssertEqual(try XCTUnwrap(fast.done(one.id)).speed, 2, accuracy: 0.001)
    }

    func testALateEndOfAnOldLineChangesNothing() throws {
        let queue = DubQueue(speed: 1, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a))
        XCTAssertNil(queue.done(first.id))
        let second = try XCTUnwrap(queue.add(b))
        XCTAssertNil(queue.done(first.id))
        XCTAssertNil(queue.add(c))
        XCTAssertEqual(queue.done(second.id)?.line, c)
    }

    func testALineWhoseEndNeverCameIsTakenAsEnded() {
        var now = 0.0
        let queue = DubQueue(speed: 1, clock: { now })
        _ = queue.add(a)
        now = 60
        XCTAssertEqual(queue.add(b)?.line, b)
    }

    func testANewerTextOfAWaitingLineTakesItsPlace() throws {
        let queue = DubQueue(speed: 1, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a, key: "talk 1"))
        XCTAssertNil(queue.add(b, key: "talk 2"))
        XCTAssertNil(queue.add(c, key: "talk 3"))
        XCTAssertNil(queue.add(d, key: "talk 2"))
        let second = try XCTUnwrap(queue.done(first.id))
        XCTAssertEqual(second.line, d)
        XCTAssertEqual(queue.done(second.id)?.line, c)
    }

    func testTheSameLineIsNotSaidTwice() throws {
        let queue = DubQueue(speed: 1, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a))
        XCTAssertNil(queue.add(a))
        XCTAssertNil(queue.done(first.id))
    }

    func testStoppingForgetsWhatWaits() throws {
        let queue = DubQueue(speed: 1, clock: { 0 })
        let first = try XCTUnwrap(queue.add(a))
        _ = queue.add(b)
        queue.clear()
        XCTAssertNil(queue.done(first.id))
        XCTAssertEqual(queue.add(c)?.line, c)
    }

    func testTheSpeakersNameIsNotSaid() {
        XCTAssertEqual(DubText.words("KRATOS: Oğlum, dikkatli ol.", speaker: "KRATOS"), "Oğlum, dikkatli ol.")
        XCTAssertEqual(DubText.words("Kratos - Oğlum, dikkatli ol.", speaker: "KRATOS"), "Oğlum, dikkatli ol.")
    }

    func testANameIsNotSaidEvenWhenTheEnglishHadNone() {
        XCTAssertEqual(DubText.words("CAL: İyi denemeydi.", speaker: nil), "İyi denemeydi.")
        XCTAssertEqual(DubText.words("Cal: İyi denemeydi.", speaker: nil), "İyi denemeydi.")
        XCTAssertEqual(DubText.words("CAL - İyi denemeydi.", speaker: nil), "İyi denemeydi.")
        XCTAssertEqual(DubText.words("BD-1: Bip bip, hadi.", speaker: nil), "Bip bip, hadi.")
        XCTAssertEqual(DubText.words("Dikkat: köprü yıkılıyor!", speaker: nil), "köprü yıkılıyor!")
    }

    func testANameOnItsOwnLineOrBeforeTheSentenceIsNotSaid() {
        XCTAssertEqual(DubText.words("CAL\nİyi denemeydi.", speaker: nil), "İyi denemeydi.")
        XCTAssertEqual(DubText.words("CAL İyi denemeydi.", speaker: nil), "İyi denemeydi.")
        XCTAssertEqual(DubText.words("İyi denemeydi.\nCAL", speaker: nil), "İyi denemeydi.")
    }

    func testTheNameFoundInTheTurkishChoosesTheVoice() {
        XCTAssertEqual(DubText.line("CAL: İyi denemeydi.", speaker: nil), DubLine(who: "CAL", words: "İyi denemeydi."))
        XCTAssertEqual(DubText.line("KRATOS: Git.", speaker: "Kratos"), DubLine(who: "Kratos", words: "Git."))
        XCTAssertEqual(DubText.line("Haydi gidelim!", speaker: nil), DubLine(who: nil, words: "Haydi gidelim!"))
    }

    func testTwoNamedTalkersAreReadWithoutTheirNames() {
        XCTAssertEqual(DubText.words("CAL: Hadi.\nMERRIN: Geliyorum.", speaker: nil), "Hadi. Geliyorum.")
    }

    func testASentenceCutOverTwoLinesIsReadWhole() {
        XCTAssertEqual(DubText.words("Oğlum, bu yolculuk\nçok uzun olacak.", speaker: nil), "Oğlum, bu yolculuk çok uzun olacak.")
    }

    func testWhatIsNotASentenceIsNotSaid() {
        XCTAssertNil(DubText.words("Atla", speaker: nil))
        XCTAssertNil(DubText.words("Devam et", speaker: nil))
        XCTAssertNil(DubText.words("KRATOS", speaker: nil))
        XCTAssertNil(DubText.words("3/10", speaker: nil))
        XCTAssertEqual(DubText.words("HAYIR!", speaker: nil), "HAYIR!")
        XCTAssertEqual(DubText.words("Evet.", speaker: nil), "Evet.")
        XCTAssertEqual(DubText.words("Saat 10:30 oldu, gidelim.", speaker: nil), "Saat 10:30 oldu, gidelim.")
    }

    func testSoundNotesAreDropped() {
        XCTAssertEqual(DubText.words("[güler] Haydi gidelim!", speaker: nil), "Haydi gidelim!")
        XCTAssertEqual(DubText.words("(fısıldayarak) Sessiz ol.", speaker: nil), "Sessiz ol.")
    }

    func testALineOfOnlySoundsSaysNothing() {
        XCTAssertNil(DubText.words("[Patlama]", speaker: nil))
        XCTAssertNil(DubText.words("♪ müzik ♪", speaker: nil))
        XCTAssertNil(DubText.words("...", speaker: nil))
        XCTAssertNil(DubText.words("", speaker: nil))
    }

    func testTwoTalkersOnOneLineAreReadOneAfterTheOther() {
        XCTAssertEqual(DubText.words("- Nereye?\n- Eve.", speaker: nil), "Nereye? Eve.")
    }

    func testALineWithButtonsIsNotSaid() {
        XCTAssertNil(DubText.words("Açmak için ✕ tuşuna bas, kaçmak için ○.", speaker: nil))
        XCTAssertNil(DubText.words("△ ve □", speaker: nil))
        XCTAssertNil(DubText.words("Nişan almak için L2'ye bas.", speaker: nil))
        XCTAssertEqual(DubText.words("İyi denemeydi.\n□ Atla", speaker: nil), "İyi denemeydi.")
        XCTAssertEqual(DubText.words("R2-D2 nerede?", speaker: nil), "R2-D2 nerede?")
    }

    func testALineWithoutANameHasTheFirstVoice() {
        XCTAssertEqual(DubText.voice(nil, count: 10, many: true), 0)
    }

    func testACharacterKeepsOneVoiceAndNeverTheNarrators() {
        let first = DubText.voice("KRATOS", count: 10, many: true)
        XCTAssertEqual(DubText.voice("Kratos", count: 10, many: true), first)
        for name in ["ATREUS", "MIMIR", "FREYA", "Brok", "Sindri", "Odin"] {
            XCTAssertTrue((1..<10).contains(DubText.voice(name, count: 10, many: true)))
        }
    }

    /// The same voice as on the Android phone (FNV-1a over the name's letters).
    func testTheVoicesAreTheAndroidOnes() {
        XCTAssertEqual(DubText.voice("ATREUS", count: 10, many: true), 5)
        XCTAssertEqual(DubText.voice("BROK", count: 10, many: true), 9)
        XCTAssertEqual(DubText.voice("ODIN", count: 10, many: true), 2)
    }

    func testCharactersGetDifferentVoices() {
        let voices = Set(["ATREUS", "MIMIR", "FREYA", "BROK", "SINDRI", "ODIN"].map { DubText.voice($0, count: 10, many: true) })
        XCTAssertGreaterThanOrEqual(voices.count, 4)
    }

    func testOneVoiceForAllWhenChosen() {
        XCTAssertEqual(DubText.voice("KRATOS", count: 10, many: false), 0)
        XCTAssertEqual(DubText.voice("KRATOS", count: 1, many: true), 0)
    }

    func testEachVoiceNumberHasItsPitch() {
        XCTAssertEqual(DubText.pitch(0), 1)
        XCTAssertNotEqual(DubText.pitch(1), DubText.pitch(2))
        XCTAssertTrue((0...20).allSatisfy { (0.7...1.3).contains(DubText.pitch($0)) })
    }

    func testTheRequestAsksForAudioWithTheVoice() throws {
        let body = try XCTUnwrap(JSONSerialization.jsonObject(with: GeminiSpeech.body("Merhaba.", voice: "Kore", model: "gemini-3.8-flash-lite-tts", keepOff: true)) as? [String: Any])
        XCTAssertEqual(body["model"] as? String, "gemini-3.8-flash-lite-tts")
        let part = try XCTUnwrap((body["input"] as? [[String: Any]])?.first)
        XCTAssertEqual(part["type"] as? String, "user_input")
        let text = try XCTUnwrap((part["content"] as? [[String: Any]])?.first)
        XCTAssertEqual(text["type"] as? String, "text")
        XCTAssertEqual(text["text"] as? String, "Merhaba.")
        XCTAssertEqual((body["response_format"] as? [String: Any])?["type"] as? String, "audio")
        let speech = (body["generation_config"] as? [String: Any])?["speech_config"] as? [[String: Any]]
        XCTAssertEqual(speech?.first?["voice"] as? String, "Kore")
        XCTAssertEqual(body["store"] as? Bool, false)
        let kept = try XCTUnwrap(JSONSerialization.jsonObject(with: GeminiSpeech.body("Merhaba.", voice: "Kore", model: "m", keepOff: false)) as? [String: Any])
        XCTAssertNil(kept["store"])
    }

    func testTheAudioIsFoundInTheLastModelOutput() {
        let sound = Data([1, 2, 3, 4])
        let answer: [String: Any] = ["steps": [
            ["type": "user_input", "content": [["type": "text", "text": "Merhaba."]]],
            ["type": "model_output", "content": [["type": "audio", "data": sound.base64EncodedString()]]],
        ]]
        XCTAssertEqual(GeminiSpeech.audio(try! JSONSerialization.data(withJSONObject: answer)), sound)
    }

    func testAnInlineAnswerIsReadToo() {
        let sound = Data([9, 8, 7])
        let answer: [String: Any] = ["candidates": [["content": ["parts": [
            ["inlineData": ["mimeType": "audio/L16;rate=24000", "data": sound.base64EncodedString()]],
        ]]]]]
        XCTAssertEqual(GeminiSpeech.audio(try! JSONSerialization.data(withJSONObject: answer)), sound)
    }

    func testAnAnswerWithoutAudioHasNone() {
        XCTAssertNil(GeminiSpeech.audio(try! JSONSerialization.data(withJSONObject: ["steps": [Any]()])))
        XCTAssertNil(GeminiSpeech.audio(Data("{}".utf8)))
        XCTAssertNil(GeminiSpeech.audio(Data("not json".utf8)))
    }

    func testAWaveGivesItsRateAndSamples() {
        let samples = Data([10, 0, 20, 0, 30, 0, 40, 0])
        let pcm = GeminiSpeech.pcm(wave(rate: 22050, channels: 1, samples: samples, extra: true))
        XCTAssertEqual(pcm.rate, 22050)
        XCTAssertEqual(pcm.channels, 1)
        XCTAssertEqual(pcm.bytes, samples)
    }

    func testSoundWithoutAHeaderIsGooglesUsual() {
        let pcm = GeminiSpeech.pcm(Data([1, 0, 2, 0]))
        XCTAssertEqual(pcm.rate, 24000)
        XCTAssertEqual(pcm.channels, 1)
        XCTAssertEqual(pcm.bytes, Data([1, 0, 2, 0]))
    }

    func testAStreamedWaveWithoutItsLengthIsReadToTheEnd() {
        let samples = Data([5, 0, 6, 0])
        var bytes = [UInt8](wave(rate: 24000, channels: 1, samples: samples, extra: false))
        bytes[40] = 0xff; bytes[41] = 0xff; bytes[42] = 0xff; bytes[43] = 0xff
        XCTAssertEqual(GeminiSpeech.pcm(Data(bytes)).bytes, samples)
    }

    /// The iPhone plays a WAV: a headerless answer gets one, and reads back the same.
    func testAWaveIsMadeForThePlayer() {
        let pcm = GeminiSpeech.Pcm(rate: 24000, channels: 1, bytes: Data([1, 0, 2, 0, 3, 0]))
        let made = GeminiSpeech.wave(pcm)
        XCTAssertEqual(made.count, 44 + 6)
        XCTAssertEqual(String(decoding: made.prefix(4), as: UTF8.self), "RIFF")
        XCTAssertEqual(GeminiSpeech.pcm(made), pcm)
    }

    func testGooglesAnswersAreToldInWords() {
        XCTAssertEqual(GeminiSpeech.verdict(status: 200, body: ""), "works")
        XCTAssertEqual(GeminiSpeech.verdict(status: 400, body: "API_KEY_INVALID"), "wrong")
        XCTAssertEqual(GeminiSpeech.verdict(status: 403, body: ""), "wrong")
        XCTAssertEqual(GeminiSpeech.verdict(status: 429, body: ""), "quota")
        XCTAssertEqual(GeminiSpeech.verdict(status: 402, body: ""), "credit")
        XCTAssertEqual(GeminiSpeech.verdict(status: nil, body: ""), "offline")
        XCTAssertEqual(GeminiSpeech.verdict(status: 500, body: ""), "other")
        XCTAssertEqual(GeminiSpeech.label("quota"), "kota doldu")
        XCTAssertEqual(GeminiSpeech.label("offline"), "internet yok")
    }

    private func wave(rate: Int, channels: Int, samples: Data, extra: Bool) -> Data {
        func le32(_ v: Int) -> [UInt8] { [UInt8(v & 0xff), UInt8((v >> 8) & 0xff), UInt8((v >> 16) & 0xff), UInt8((v >> 24) & 0xff)] }
        func le16(_ v: Int) -> [UInt8] { [UInt8(v & 0xff), UInt8((v >> 8) & 0xff)] }
        var out = [UInt8]("RIFF".utf8) + le32(0) + [UInt8]("WAVE".utf8)
        out += [UInt8]("fmt ".utf8) + le32(16) + le16(1) + le16(channels) + le32(rate) + le32(rate * channels * 2) + le16(channels * 2) + le16(16)
        if extra { out += [UInt8]("LIST".utf8) + le32(3) + [1, 2, 3, 0] }
        out += [UInt8]("data".utf8) + le32(samples.count) + [UInt8](samples)
        return Data(out)
    }
}
