// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// The cases of TranslatorTest.kt, play/PsnTest.kt and play/PlayStatusTest.kt of the Android app, for the Swift port
// (the game packs are not in the iPhone app), and the television address typed by the person.
import XCTest
@testable import EfelingoCore

private struct NoConnection: Error {}

private final class Fake: Engine {
    let name: String
    let answer: String?
    var asked = 0
    init(_ name: String, _ answer: String?) { self.name = name; self.answer = answer }
    func translate(_ texts: [String]) throws -> [String?] {
        asked += 1
        if answer == "!" { throw NoConnection() }
        return texts.map { _ in answer }
    }
}

private final class Listening: Engine {
    let name = "Cihaz"
    var seen: [String] = []
    func translate(_ texts: [String]) throws -> [String?] {
        seen += texts
        return texts.map { _ in "Yardım et!" }
    }
}

final class TranslatorTests: XCTestCase {
    func testTheBestEngineThatAnswersIsTaken() {
        let t = Translator(cache: TextCache(file: nil), engines: [Fake("Laptop", "!"), Fake("Cihaz", "Gitmeliyiz.")])
        XCTAssertEqual(t.translate("We have to go."), Answer(text: "Gitmeliyiz.", engine: "Cihaz"))
    }

    func testAnEngineThatFailedRestsForAWhile() {
        let laptop = Fake("Laptop", "!")
        var now = 0.0
        let t = Translator(cache: TextCache(file: nil), engines: [laptop, Fake("Cihaz", "Gitmeliyiz.")], clock: { now })
        _ = t.translate("We have to go.")
        _ = t.translate("We have to stay.")
        XCTAssertEqual(laptop.asked, 1)
        now = 60
        _ = t.translate("We have to run.")
        XCTAssertEqual(laptop.asked, 2)
    }

    func testTheCacheNeedsNoEngine() {
        let device = Fake("Gemini", "Gitmeliyiz.")
        let t = Translator(cache: TextCache(file: nil), engines: [device])
        _ = t.translate("We have to go.")
        _ = t.translate("We have to go!")
        XCTAssertEqual(device.asked, 1)
    }

    func testTheRoughDeviceAnswerIsNotKeptForever() {
        let device = Fake("Cihaz", "Gitmeliyiz.")
        let cache = TextCache(file: nil)
        _ = Translator(cache: cache, engines: [device]).translate("We have to go.")
        let laptop = Fake("Laptop", "Gitmemiz gerek.")
        XCTAssertEqual(Translator(cache: cache, engines: [laptop, device]).translate("We have to go.")?.text, "Gitmemiz gerek.")
    }

    func testTheSpeakerIsNotTranslated() {
        let engine = Listening()
        let t = Translator(cache: TextCache(file: nil), engines: [engine])
        XCTAssertEqual(t.translate("CAL - Help me!")?.text, "CAL: Yardım et!")
        XCTAssertEqual(engine.seen, ["Help me!"])
    }

    func testAnAnswerThatIsStillEnglishIsNone() {
        let t = Translator(cache: TextCache(file: nil), engines: [Fake("Cihaz", "We have to go.")])
        XCTAssertNil(t.translate("We have to go."))
    }

    func testTheEngineOrderFallsBackToThePhone() {
        XCTAssertEqual(engineOrder("gemini", laptopSet: false, geminiKeySet: true), ["gemini", "phone"])
        XCTAssertEqual(engineOrder("gemini", laptopSet: false, geminiKeySet: false), ["phone"])
        XCTAssertEqual(engineOrder("phone", laptopSet: false, geminiKeySet: true), ["phone"])
    }
}

final class PsnTests: XCTestCase {
    func testBase64AccountIdAcceptsEightBytesAndTrimsWhitespace() {
        let id: [UInt8] = [1, 2, 3, 4, 5, 6, 7, 8]
        let encoded = Psn.accountIdText(id)
        XCTAssertEqual(Psn.accountIdFromBase64(encoded), id)
        XCTAssertEqual(Psn.accountIdFromBase64("  \(encoded) \n"), id)
        XCTAssertEqual(Psn.accountIdFromBase64("AQID BAUG\tBwg="), id)
    }

    func testBase64AccountIdRoundTripsWithDecimalUserId() {
        let bytes = Psn.accountIdBytes("258")
        XCTAssertEqual(bytes, [2, 1, 0, 0, 0, 0, 0, 0])
        XCTAssertEqual(Psn.accountIdFromBase64(Psn.accountIdText(bytes ?? [])), bytes)
    }

    func testInvalidBase64AccountIdIsRejected() {
        for value in [nil, "", "   ", "AQIDBAUGBw==", "AQIDBAUGBwgJ", "AQIDBAUGBw!=", "1234567890", "AQIDBAUGBwg"] as [String?] {
            XCTAssertNil(Psn.accountIdFromBase64(value), "accepted: \(value ?? "nil")")
        }
    }

    func testRedirectCodeIsTaken() {
        XCTAssertEqual(Psn.codeFromRedirect("\(Psn.REDIRECT_PREFIX)?code=abc&cid=x"), "abc")
        XCTAssertNil(Psn.codeFromRedirect("https://example.com/?code=abc"))
    }

    func testAuthorizeUrlAsksSonyToComeBackToTheRedirect() {
        let url = Psn.authorizeUrl()
        XCTAssertTrue(url.hasPrefix("https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/authorize?"))
        XCTAssertTrue(url.contains("redirect_uri=\(Psn.REDIRECT_PREFIX)"))
        XCTAssertTrue(Psn.isRedirect("\(Psn.REDIRECT_PREFIX)?code=x"))
    }
}

final class PlayStatusTests: XCTestCase {
    func testStreamingLine() {
        XCTAssertEqual(PlayStatus.line(.streaming(width: 1920, height: 1080), fps: 29.6, tv: nil), "PS5'e bağlı · 30 kare/sn")
    }

    func testWaitingLineSaysWhyAndWhen() {
        XCTAssertEqual(PlayStatus.line(.waiting(kind: .network, retryInMs: 8_000), fps: 0, tv: nil),
                       "Bağlantı koptu, yeniden bağlanıyor. (8 sn)")
    }

    func testWaitingSecondsAreRoundedUp() {
        XCTAssertEqual(PlayStatus.line(.waiting(kind: .inUse, retryInMs: 1_200), fps: 0, tv: nil),
                       "PS5'e başka bir cihaz bağlı. Bilgisayardaki ya da telefondaki Remote Play'i kapat. (2 sn)")
    }

    func testConnectingLine() {
        XCTAssertEqual(PlayStatus.line(.connecting, fps: 0, tv: nil), "PS5'e bağlanılıyor...")
    }

    func testStoppedLineSaysWhatToDo() {
        XCTAssertEqual(PlayStatus.line(.stopped(kind: .consoleClosed), fps: 0, tv: nil), "PS5 kapandı ya da uykuya geçti.")
        XCTAssertEqual(PlayStatus.line(.stopped(kind: .refused), fps: 0, tv: nil), "PS5 bağlantıyı reddetti. PS5'i yeniden eşle.")
        XCTAssertEqual(PlayStatus.line(.stopped(kind: .network), fps: 0, tv: nil),
                       "PS5'e ulaşılamıyor. PS5 açık mı, telefon aynı Wi-Fi'da mı?")
        XCTAssertEqual(PlayStatus.line(.stopped(kind: .rpCrashed), fps: 0, tv: nil), "PS5'te Remote Play durdu. PS5'i tamamen kapatıp aç.")
        XCTAssertEqual(PlayStatus.line(.stopped(kind: .noPicture), fps: 0, tv: nil), "PS5'ten görüntü gelmiyor. Durdurup yeniden başlat.")
        XCTAssertEqual(PlayStatus.line(.stopped(kind: .stopped), fps: 0, tv: nil), "PS5 bağlantısı kapalı")
    }

    func testTelevisionPartFollows() {
        XCTAssertEqual(PlayStatus.line(.streaming(width: 1920, height: 1080), fps: 30, tv: "Çalışıyor, televizyona gönderiyor"),
                       "PS5'e bağlı · 30 kare/sn · Çalışıyor, televizyona gönderiyor")
    }
}

final class ConsolesTests: XCTestCase {
    private func saved(hostId: String) -> RegisteredConsole {
        RegisteredConsole(host: "192.168.1.20", name: "PS5-123", hostId: hostId, registKey: [1], morning: [2], ps5: true)
    }

    func testAMovedConsoleIsFollowedByItsHostId() {
        let moved = ConsoleInfo(host: "192.168.1.31", name: "PS5-123", hostId: "ABCDEF", awake: true, ps5: true)
        XCTAssertEqual(Consoles.find(saved(hostId: "ABCDEF"), [moved]), moved)
        XCTAssertNil(Consoles.find(saved(hostId: "ABCDEF"), [ConsoleInfo(host: "192.168.1.31", name: "PS5-123", hostId: "999999", awake: true, ps5: true)]))
    }

    func testANameIsNotEnoughToFollowAMove() {
        let sameName = ConsoleInfo(host: "192.168.1.66", name: "PS5-123", hostId: "", awake: true, ps5: true)
        XCTAssertNil(Consoles.find(saved(hostId: ""), [sameName]))
        let atHome = ConsoleInfo(host: "192.168.1.20", name: "PS5-123", hostId: "", awake: true, ps5: true)
        XCTAssertEqual(Consoles.find(saved(hostId: ""), [sameName, atHome]), atHome)
    }
}

final class TvAddressTests: XCTestCase {
    func testTheTypedAddressGetsTheUsualPort() {
        XCTAssertEqual(TvLink.address(" 192.168.1.103 ")?.host, "192.168.1.103")
        XCTAssertEqual(TvLink.address("192.168.1.103")?.port, LINK_PORT)
        XCTAssertEqual(TvLink.address("192.168.1.103:9000")?.port, 9000)
    }

    func testNonsenseIsNoAddress() {
        for typed in ["", "salon", "192.168.1", "192.168.1.300", "192.168.1.3:0", "192.168.1.3:x", "1.2.3.4:5:6"] {
            XCTAssertNil(TvLink.address(typed), typed)
        }
    }
}
