// SPDX-License-Identifier: AGPL-3.0-only
// The cases of PatchesTest.kt, BlocksTest.kt, BackdropTest.kt, BlurTest.kt, LiveScreenTest.kt, ScreenMemoryTest.kt and
// MemoryFilesTest.kt of the Android app: Ekranı çevir and Her zaman, the whole PS5 screen in Turkish, and its memory.
import XCTest
@testable import EfelingoCore

/// The patches as they reach the television: written as JSON and read back.
private func travel(_ patches: [Patch]) throws -> [Patch] {
    let data = try JSONSerialization.data(withJSONObject: Patches.toJson(patches))
    return Patches.from(try JSONSerialization.jsonObject(with: data))
}

private func read(_ json: [Any]) throws -> [Patch] {
    let data = try JSONSerialization.data(withJSONObject: json)
    return Patches.from(try JSONSerialization.jsonObject(with: data))
}

/// A picture given as its ARGB pixels, row by row.
private func blurOf(_ pixels: [UInt32], _ width: Int, _ height: Int, _ region: Box, _ cols: Int, _ rows: Int) -> Blur {
    Blur.of({ x, y in pixels[y * width + x] }, width: width, height: height, region: region, cols: cols, rows: rows)
}

private func part(_ color: UInt32, _ shift: UInt32) -> Int { Int((color >> shift) & 0xFF) }

final class PatchesTests: XCTestCase {
    func testTheTranslatedTextsReachTheTelevisionAsTheyWere() throws {
        let patches = [Patch("Devam et", Box(0.1, 0.2, 0.3, 0.05), 0xFF00_0000), Patch("Ayarlar", Box(0.1, 0.3, 0.2, 0.05), 0xFFFF_FFFF)]
        XCTAssertEqual(patches, try travel(patches))
    }

    func testTheBlurOfTheEnglishTravelsToo() throws {
        let blur = Blur(3, 2, (0..<18).map { UInt8(truncatingIfNeeded: $0 * 13) })
        let patch = Patch("Devam et", Box(0.1, 0.2, 0.3, 0.05), 0xFFFF_FFFF, lineHeight: 0.05, blur: blur)
        XCTAssertEqual([patch], try travel([patch]))
    }

    func testAStrangeBlurIsLeftOutButTheTextStays() throws {
        let patches = try read([["turkish": "Devam et", "box": [0.1, 0.2, 0.3, 0.05], "bg": 0, "bw": 5, "blur": "AAAA"]])
        XCTAssertEqual(1, patches.count)
        XCTAssertEqual("Devam et", patches[0].turkish)
        XCTAssertNil(patches[0].blur)
    }

    func testTheEnglishStaysOnThePhone() throws {
        let json = Patches.toJson([Patch("Devam et", Box(0.1, 0.2, 0.3, 0.05), 0, english: "Continue")])
        let text = String(decoding: try JSONSerialization.data(withJSONObject: json), as: UTF8.self)
        XCTAssertFalse(text.contains("Continue"))
    }

    func testABrokenPieceIsLeftOut() throws {
        let json: [Any] = [
            ["turkish": "Devam et", "box": [0.1, 0.2, 0.3, 0.05], "bg": 0],
            ["turkish": "Kutusuz"],
            ["turkish": "", "box": [0.1, 0.2, 0.3, 0.05]],
            "çöp",
        ]
        XCTAssertEqual(["Devam et"], try read(json).map(\.turkish))
    }

    func testAScreenCarriesAtMostSixtyShortTexts() throws {
        let many = (0..<80).map { _ in Patch(String(repeating: "x", count: 500), Box(0, 0, 0.1, 0.1), 0) }
        let came = try travel(many)
        XCTAssertEqual(Patches.MOST, came.count)
        XCTAssertEqual(Patches.LONGEST, came[0].turkish.count)
    }

    func testTheBackgroundAndTheLetterColourTravelToo() throws {
        let patch = Patch("Devam et", Box(0.1, 0.2, 0.3, 0.05), 0xFFFF_FFFF, top: [1, 2, 3], bottom: [4, 5, 6], ink: 0xFF00_0000,
                          lineHeight: 0.04)
        XCTAssertEqual([patch], try travel([patch]))
    }

    func testColoursTravelAsTheAndroidNumbers() throws {
        // Android reads colours as signed numbers: opaque white is -1 there
        let json = Patches.toJson([Patch("Devam et", Box(0.1, 0.2, 0.3, 0.05), 0xFFFF_FFFF, ink: 0xFF00_0000)])
        XCTAssertEqual(-1, json[0]["bg"] as? Int)
        XCTAssertEqual(-16_777_216, json[0]["ink"] as? Int)
    }

    func testStrangeBackgroundsAreLeftOut() throws {
        let json: [Any] = [
            ["turkish": "Devam et", "box": [0.1, 0.2, 0.3, 0.05], "bg": 0, "top": Array(repeating: 1, count: 100),
             "bot": Array(repeating: 1, count: 100)],
            ["turkish": "Ayarlar", "box": [0.1, 0.3, 0.3, 0.05], "bg": 0, "top": [1, 2], "bot": [1]],
        ]
        let patches = try read(json)
        XCTAssertEqual(2, patches.count)
        for patch in patches { XCTAssertTrue(patch.top.isEmpty && patch.bottom.isEmpty) }
    }

    func testNothingComesFromNothing() {
        XCTAssertEqual([], Patches.from(nil))
    }

    func testTheScreenGoesToTheTelevisionForAWhile() throws {
        let body = TvLink.patches([Patch("Devam et", Box(0.1, 0.2, 0.3, 0.05), 0)], seconds: Patches.WHOLE_SECONDS, live: false,
                                  code: "1234")
        XCTAssertEqual(20, body["seconds"] as? Double)
        XCTAssertEqual("1234", body["code"] as? String)
        XCTAssertNil(body["live"])
        XCTAssertEqual(1, (body["patches"] as? [[String: Any]])?.count)
        let live = TvLink.patches([], seconds: LiveScreen.HOLD, live: true, code: "1234")
        XCTAssertEqual(true, live["live"] as? Bool)
        XCTAssertTrue(JSONSerialization.isValidJSONObject(body))
    }

    func testTheBlurredFrameGoesWithTheSubtitle() throws {
        let sheet = Blur(2, 1, [10, 20, 30, 40, 50, 60])
        let body = TvLink.subtitle(english: "Run!", turkish: "Koş!", box: nil, code: "1234", sheet: sheet)
        XCTAssertEqual(2, body["sw"] as? Int)
        XCTAssertEqual(sheet, Blur.decode(2, body["sheet"] as? String, widest: Blur.SHEET_WIDE, tallest: Blur.SHEET_TALL))
        XCTAssertNil(TvLink.subtitle(english: "Run!", turkish: "Koş!", box: nil, code: "1234")["sheet"])
    }
}

final class BlocksTests: XCTestCase {
    private func line(_ text: String, _ x: Float, _ y: Float, _ w: Float, _ h: Float = 0.04) -> Line { Line(text, Box(x, y, w, h)) }

    func testTheWrappedLinesOfOneTextBecomeOneBlock() {
        let found = [line("Kratos must find a way across the frozen", 0.1, 0.50, 0.50), line("lake before the storm.", 0.1, 0.545, 0.28)]
        let all = blocks(found)
        XCTAssertEqual(1, all.count)
        XCTAssertEqual("Kratos must find a way across the frozen lake before the storm.", all[0].text)
        XCTAssertEqual(0.04, all[0].lineHeight, accuracy: 1e-4)
        XCTAssertEqual(0.585, all[0].box.bottom, accuracy: 1e-4)
        XCTAssertEqual(0.6, all[0].box.right, accuracy: 1e-4)
    }

    func testAWordCutInTwoIsJoinedWhole() {
        let found = [line("Kratos must find a way across the fro-", 0.1, 0.50, 0.50), line("zen lake before the storm.", 0.1, 0.545, 0.3)]
        XCTAssertEqual(["Kratos must find a way across the frozen lake before the storm."], blocks(found).map(\.text))
    }

    func testTheItemsOfAMenuStayApart() {
        let found = [line("Continue", 0.1, 0.40, 0.12), line("New Game", 0.1, 0.445, 0.13), line("Load a saved game", 0.1, 0.49, 0.2)]
        XCTAssertEqual(["Continue", "New Game", "Load a saved game"], blocks(found).map(\.text))
    }

    func testTextsFarApartStayApart() {
        let found = [line("Kratos must find a way across the frozen", 0.1, 0.30, 0.50),
                     line("lake before the storm comes down.", 0.1, 0.60, 0.45)]
        XCTAssertEqual(2, blocks(found).count)
    }

    func testATitleOverItsTextStaysApart() {
        let found = [line("The Lake of Nine and its frozen shores", 0.1, 0.30, 0.6, 0.07),
                     line("Kratos must find a way across the frozen", 0.1, 0.375, 0.5, 0.035)]
        XCTAssertEqual(2, blocks(found).count)
    }

    func testTwoColumnsStayApart() {
        let found = [line("Kratos must find a way across the lake", 0.05, 0.30, 0.35),
                     line("Atreus waits for his father at the gate", 0.55, 0.345, 0.35)]
        XCTAssertEqual(2, blocks(found).count)
    }

    func testALineOnItsOwnKeepsItsHeight() {
        let all = blocks([line("Options", 0.1, 0.4, 0.1, 0.05)])
        XCTAssertEqual(1, all.count)
        XCTAssertEqual(0.05, all[0].lineHeight, accuracy: 1e-6)
    }
}

final class BackdropTests: XCTestCase {
    private let wide = 100
    private let tall = 50
    private let box = Box(0.2, 0.4, 0.6, 0.2)        // x 20..80, y 20..30
    private let white: UInt32 = 0xFFFF_FFFF

    /// Blue on the left to red on the right, white letters in the box.
    private func game(_ x: Int, _ y: Int) -> UInt32 {
        if (22...78).contains(x) && (21...29).contains(y) && (x + y) % 3 == 0 { return white }
        let r = UInt32(x * 255 / 99)
        return 0xFF00_0000 | (r << 16) | (255 - r)
    }

    func testTheEdgesFollowTheBackgroundFromLeftToRight() {
        let (top, bottom) = Backdrop.edges(game, width: wide, height: tall, box: box)
        XCTAssertEqual(Backdrop.STEPS, top.count)
        XCTAssertEqual(Backdrop.STEPS, bottom.count)
        XCTAssertTrue(part(top.first!, 16) < part(top.last!, 16))
        XCTAssertTrue(part(bottom.first!, 0) > part(bottom.last!, 0))
        for color in top + bottom { XCTAssertNotEqual(white, color) }
    }

    func testTheLettersKeepTheirColour() {
        let (top, bottom) = Backdrop.edges(game, width: wide, height: tall, box: box)
        XCTAssertEqual(white, Backdrop.ink(game, width: wide, height: tall, box: box, top: top, bottom: bottom))
    }

    func testABoxWithoutLettersHasNoInk() {
        let plain = { (_: Int, _: Int) -> UInt32 in 0xFF80_8080 }
        let (top, bottom) = Backdrop.edges(plain, width: wide, height: tall, box: box)
        XCTAssertNil(Backdrop.ink(plain, width: wide, height: tall, box: box, top: top, bottom: bottom))
    }

    func testABoxAtTheEdgeOfThePictureStaysInside() {
        let edge = Box(0, 0, 1, 0.1)
        let (top, bottom) = Backdrop.edges(game, width: wide, height: tall, box: edge)
        XCTAssertEqual(Backdrop.STEPS, top.count)
        _ = Backdrop.ink(game, width: wide, height: tall, box: edge, top: top, bottom: bottom)
        _ = Backdrop.edges(game, width: wide, height: tall, box: Box(0.9, 0.95, 0.2, 0.2))
        _ = Backdrop.around(game, width: wide, height: tall, box: Box(0.9, 0.95, 0.2, 0.2))
    }

    func testTheMiddleColourIsTheMedianOfEachPart() {
        XCTAssertEqual(0xFF00_0000 | (20 << 16) | (30 << 8) | 40,
                       Backdrop.middle([0xFF0A_1428, 0xFF14_1E28, 0xFFFF_FFFF, 0xFF1E_1E28, 0xFF14_281E]))
    }

    func testTheColourNextToATextIsTheGamesNotTheLetters() {
        let gray: UInt32 = 0xFF40_4040
        let picture = { (x: Int, y: Int) -> UInt32 in (20...80).contains(x) && (20...30).contains(y) ? 0xFFFF_FFFF : gray }
        XCTAssertEqual(gray, Backdrop.around(picture, width: wide, height: tall, box: box))
    }
}

final class BlurTests: XCTestCase {
    private let red: UInt32 = 0xFFFF_0000
    private let blue: UInt32 = 0xFF00_00FF
    private func redBlue(_ w: Int, _ h: Int) -> [UInt32] { (0..<(w * h)).map { $0 % w < w / 2 ? red : blue } }

    func testEachCellIsTheAverageOfItsPlace() {
        let blur = blurOf(redBlue(8, 4), 8, 4, Box(0, 0, 1, 1), 2, 1)
        XCTAssertEqual(red, blur.color(0, 0))
        XCTAssertEqual(blue, blur.color(1, 0))
        let gray = blurOf([0xFF00_0000, 0xFFFF_FFFF], 2, 1, Box(0, 0, 1, 1), 1, 1).color(0, 0)
        XCTAssertTrue((126...129).contains(part(gray, 16)))
    }

    func testOnlyThePlaceAskedIsTaken() {
        let blur = blurOf(redBlue(8, 4), 8, 4, Box(0.5, 0, 0.5, 1), 3, 2)
        for y in 0..<2 { for x in 0..<3 { XCTAssertEqual(blue, blur.color(x, y)) } }
    }

    func testAPlaceAtTheEdgeOfThePictureDoesNotBreak() {
        let blur = blurOf(redBlue(8, 4), 8, 4, Box(0.9, 0.9, 0.5, 0.5), 4, 4)
        XCTAssertEqual(4, blur.width)
        XCTAssertEqual(blue, blur.color(3, 3))
    }

    func testItTravelsAsTextAndComesBackTheSame() {
        let blur = blurOf(redBlue(8, 4), 8, 4, Box(0, 0, 1, 1), 4, 2)
        XCTAssertEqual(blur, Blur.decode(blur.width, blur.encode()))
        XCTAssertNotEqual(blur, blurOf(redBlue(8, 4), 8, 4, Box(0, 0, 1, 1), 2, 4))
    }

    func testStrangeTextGivesNoBlur() {
        let text = blurOf(redBlue(8, 4), 8, 4, Box(0, 0, 1, 1), 4, 2).encode()
        XCTAssertNil(Blur.decode(3, text))                 // 8 cells do not make rows of 3
        XCTAssertNil(Blur.decode(0, text))
        XCTAssertNil(Blur.decode(4, "not base64 at all!"))
        XCTAssertNil(Blur.decode(4, ""))
        XCTAssertNil(Blur.decode(4, nil))
        let wide = Blur(Blur.WIDEST + 1, 1, [UInt8](repeating: 0, count: 3 * (Blur.WIDEST + 1)))
        XCTAssertNil(Blur.decode(Blur.WIDEST + 1, wide.encode()))
    }

    func testTheBlurOfATextHasRoomForALongerTurkish() {
        let box = Box(0.3, 0.5, 0.2, 0.04)
        let around = Blur.around(box, lineHeight: 0.04)
        XCTAssertTrue(around.x < box.x && around.y < box.y && around.bottom > box.bottom)
        XCTAssertTrue(around.right - box.right > box.x - around.x)       // the Turkish is written from the left
        let edge = Blur.around(Box(0.9, 0.95, 0.1, 0.05), lineHeight: 0.05)
        XCTAssertTrue(edge.x >= 0 && edge.y >= 0 && edge.right <= 1.0001 && edge.bottom <= 1.0001)
    }

    func testATextGetsCellsAboutAThirdOfItsLineTall() {
        let (cols, rows) = Blur.cells(Box(0, 0, 0.25, 0.06), lineHeight: 0.03, width: 1280, height: 720)
        XCTAssertTrue((20...Blur.WIDEST).contains(cols))
        XCTAssertTrue((4...12).contains(rows))
        let (fewCols, fewRows) = Blur.cells(Box(0, 0, 0.001, 0.001), lineHeight: 0.001, width: 1280, height: 720)
        XCTAssertTrue(fewCols >= 2 && fewRows >= 2)
        let (manyCols, manyRows) = Blur.cells(Box(0, 0, 1, 1), lineHeight: 0.01, width: 1280, height: 720)
        XCTAssertTrue(manyCols <= Blur.WIDEST && manyRows <= Blur.TALLEST)
    }

    func testTheSoftPictureIsBiggerAndGoesSmoothlyFromColourToColour() {
        let blur = blurOf(redBlue(8, 4), 8, 4, Box(0, 0, 1, 1), 2, 1)
        let (width, pixels) = blur.soft(scale: 4, radius: 2)
        XCTAssertEqual(8, width)
        XCTAssertEqual(8 * 4, pixels.count)
        let row = (0..<width).map { part(pixels[width + $0], 16) }
        XCTAssertTrue(row.first! > 200 && row.last! < 55)
        XCTAssertTrue(zip(row, row.dropFirst()).allSatisfy { $1 <= $0 })            // red fades to blue, step by step
        XCTAssertTrue(row.contains { (60...195).contains($0) })
        for pixel in pixels { XCTAssertEqual(255, pixel >> 24) }
    }

    func testAPlainBlurStaysPlain() {
        let blur = blurOf([UInt32](repeating: 0xFF33_6699, count: 16), 4, 4, Box(0, 0, 1, 1), 3, 3)
        let (_, pixels) = blur.soft(scale: 4, radius: 3)
        for pixel in pixels { XCTAssertEqual(0xFF33_6699, pixel) }
        XCTAssertEqual(0xFF33_6699, blur.average())
    }

    func testTheSamplePictureIsSmallAndWhole() {
        let sample = Blur(2, 1, [10, 20, 30, 40, 50, 60])
        XCTAssertEqual(0xFF0A_141E, sample.color(0, 0))
        XCTAssertTrue(abs(part(sample.average(), 16) - 25) <= 1)
    }

    func testAPlainFrameGivesAPlainSheet() {
        let sheet = blurOf([UInt32](repeating: 0xFF20_4060, count: 160 * 90), 160, 90, Box(0, 0, 1, 1), Blur.SHEET_WIDE,
                           Blur.SHEET_TALL)
        XCTAssertEqual(Blur.SHEET_WIDE, sheet.width)
        XCTAssertEqual(Blur.SHEET_TALL, sheet.height)
        XCTAssertEqual(0xFF20_4060, sheet.color(79, 44))
    }
}

final class LiveScreenTests: XCTestCase {
    private let menu = Patch("Devam et", Box(0.1, 0.2, 0.2, 0.05), 0)
    private let other = Patch("Seçenekler", Box(0.1, 0.3, 0.2, 0.05), 0)

    func testANewReadingWaitsForItsTime() {
        let live = LiveScreen()
        XCTAssertTrue(live.ready(0))
        live.read(0, ms: 300)
        XCTAssertFalse(live.ready(1))
        XCTAssertTrue(live.ready(LiveScreen.EVERY))
    }

    func testNewTextsGoOutAtOnce() {
        let live = LiveScreen()
        XCTAssertTrue(live.send(0, [menu]))
        XCTAssertTrue(live.send(0.5, [menu, other]))
    }

    func testTheSameTextsGoOutAgainOnlyToStayOnTheTelevision() {
        let live = LiveScreen()
        _ = live.send(0, [menu])
        XCTAssertFalse(live.send(1, [menu]))
        XCTAssertTrue(live.send(LiveScreen.KEEP + 0.1, [menu]))
        XCTAssertTrue(LiveScreen.HOLD > LiveScreen.KEEP + LiveScreen.EVERY)
    }

    func testTextsThatWentAwayAreTakenAwayOnce() {
        let live = LiveScreen()
        XCTAssertFalse(live.send(0, []))
        _ = live.send(1, [menu])
        XCTAssertTrue(live.send(2, []))
        XCTAssertFalse(live.send(10, []))
    }

    func testTheSubtitlesAreLeftToTheirOwnTurkish() {
        let talk = Line("CAL - Stay close to me.", Box(0.2, 0.8, 0.6, 0.05))
        let found = [Line("Continue", Box(0.1, 0.2, 0.2, 0.05)), Line("CAL - Stay close to me.", Box(0.21, 0.8, 0.58, 0.05))]
        XCTAssertEqual(["Continue"], LiveScreen().texts(found, talks: [talk]).map(\.text))
    }

    func testShortAndTurkishTextsAreLeftOut() {
        let found = [
            Line("OK", Box(0.1, 0.1, 0.05, 0.04)),
            Line("Yanımdan ayrılma şimdi", Box(0.1, 0.3, 0.3, 0.04)),
            Line("Load game", Box(0.1, 0.5, 0.2, 0.04)),
        ]
        XCTAssertEqual(["Load game"], LiveScreen().texts(found, talks: []).map(\.text))
    }

    func testAScreenFullOfTextsIsCut() {
        let found = (0..<100).map { Line("Item number \($0)", Box(0.05 + Float($0 % 2) * 0.5, Float($0) / 100, 0.3, 0.008)) }
        XCTAssertTrue(LiveScreen().texts(found, talks: []).count <= Patches.MOST)
    }

    func testAPhoneThatCannotKeepUpIsNoticed() {
        let quick = LiveScreen()
        for n in 0..<3 { quick.read(Double(n) * 2, ms: 400) }
        XCTAssertFalse(quick.slow)
        let slow = LiveScreen()
        slow.read(0, ms: 400)
        slow.read(2, ms: 2600)
        slow.read(4, ms: 2800)
        slow.read(6, ms: 2700)
        XCTAssertTrue(slow.slow)
        let once = LiveScreen()
        once.read(0, ms: 5000)
        XCTAssertFalse(once.slow)
    }
}

final class ScreenMemoryTests: XCTestCase {
    private let menu = [Patch("Devam et", Box(0.1, 0.2, 0.2, 0.05), 0, top: [1, 2], bottom: [3, 4], ink: 0xFFFF_FFFF, lineHeight: 0.05)]
    private let other = [Patch("Seçenekler", Box(0.1, 0.3, 0.2, 0.05), 0)]
    private var time: Int64 = 0

    private func picture(_ seed: Int) -> [Float] { (0..<1024).map { Float(($0 * 37 + seed * 101) % 255) } }

    private func memory(_ file: URL? = nil, most: Int = 150) -> ScreenMemory {
        ScreenMemory(file: file, most: most) { [unowned self] in
            self.time += 1
            return self.time
        }
    }

    private func newFile() -> URL {
        FileManager.default.temporaryDirectory.appendingPathComponent("screens-\(UUID().uuidString).jsonl")
    }

    func testAKnownScreenComesBackAtOnce() {
        let memory = memory()
        memory.keep(picture(1), menu)
        XCTAssertEqual(menu, memory.find(picture(1)))
    }

    func testALittleNoiseIsStillTheSameScreen() {
        let memory = memory()
        memory.keep(picture(1), menu)
        var noisy = picture(1)
        for i in stride(from: 0, to: noisy.count, by: 7) { noisy[i] = min(noisy[i] + 3, 255) }
        XCTAssertEqual(menu, memory.find(noisy))
    }

    func testAnotherScreenIsNotMistaken() {
        let memory = memory()
        memory.keep(picture(1), menu)
        XCTAssertNil(memory.find(picture(2)))
    }

    func testAFewChangedPlacesMakeAnotherScreen() {
        let memory = memory()
        memory.keep(picture(1), menu)
        var changed = picture(1)
        for i in 0..<60 { changed[i * 17] = (changed[i * 17] + 80).truncatingRemainder(dividingBy: 255) }
        XCTAssertNil(memory.find(changed))
    }

    func testTheMemoryStaysBetweenTwoStarts() {
        let file = newFile()
        defer { try? FileManager.default.removeItem(at: file) }
        memory(file).keep(picture(1), menu)
        XCTAssertEqual(menu, memory(file).find(picture(1)))
    }

    func testTheSameScreenAgainIsReplaced() {
        let memory = memory()
        memory.keep(picture(1), menu)
        memory.keep(picture(1), other)
        XCTAssertEqual(1, memory.size)
        XCTAssertEqual(other, memory.find(picture(1)))
    }

    func testTheLongestUnusedScreenGoesFirst() {
        let memory = memory(most: 2)
        memory.keep(picture(1), menu)
        memory.keep(picture(2), other)
        _ = memory.find(picture(1))
        memory.keep(picture(3), other)
        XCTAssertNotNil(memory.find(picture(1)))
        XCTAssertNil(memory.find(picture(2)))
    }

    func testAScreenWithoutTextsIsNotKept() {
        let memory = memory()
        memory.keep(picture(1), [])
        XCTAssertEqual(0, memory.size)
    }

    func testClearingForgetsEverything() {
        let file = newFile()
        defer { try? FileManager.default.removeItem(at: file) }
        memory(file).keep(picture(1), menu)
        memory(file).clear()
        XCTAssertNil(memory(file).find(picture(1)))
    }

    func testEachGameHasItsOwnPlainFileName() {
        XCTAssertEqual(ScreenMemory.fileName("God of War Ragnarök"), ScreenMemory.fileName("God of War Ragnarök"))
        XCTAssertNotNil(ScreenMemory.fileName("A/B:C").range(of: "^screens-[0-9a-f]+\\.jsonl$", options: .regularExpression))
        XCTAssertNotEqual(ScreenMemory.fileName(""), ScreenMemory.fileName("Alan Wake 2"))
        // the same names as on the Android phone (Java's String.hashCode)
        XCTAssertEqual("screens-2d.jsonl", ScreenMemory.fileName(""))
        XCTAssertEqual("screens-41.jsonl", ScreenMemory.fileName("A"))
        XCTAssertEqual("screens-e1d9798c.jsonl", ScreenMemory.fileName("Hello, World"))
    }
}

final class MemoryFilesTests: XCTestCase {
    private func folder() throws -> URL {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("memory-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }

    private func write(_ text: String, _ url: URL) throws { try Data(text.utf8).write(to: url) }

    func testTheMemoryIsCountedAndClearedWithoutTouchingTheRest() throws {
        let dir = try folder()
        defer { try? FileManager.default.removeItem(at: dir) }
        try write("a\nb\n", dir.appendingPathComponent("cache.jsonl"))
        try write("c\n", dir.appendingPathComponent("cache-phone.jsonl"))
        try FileManager.default.createDirectory(at: dir.appendingPathComponent("screens"), withIntermediateDirectories: true)
        try write("x\ny\nz\n", dir.appendingPathComponent("screens/screens-1.jsonl"))
        try write("{}", dir.appendingPathComponent("lessons.json"))
        XCTAssertEqual(MemoryFiles.Tally(translations: 3, screens: 3), MemoryFiles.tally(dir))
        MemoryFiles.clear(dir)
        XCTAssertEqual(MemoryFiles.Tally(translations: 0, screens: 0), MemoryFiles.tally(dir))
        XCTAssertTrue(FileManager.default.fileExists(atPath: dir.appendingPathComponent("lessons.json").path))
    }

    func testAnEmptyPhoneHasNoMemory() throws {
        let dir = try folder()
        defer { try? FileManager.default.removeItem(at: dir) }
        XCTAssertEqual(MemoryFiles.Tally(translations: 0, screens: 0), MemoryFiles.tally(dir))
    }
}

/// The PS5 picture comes from the decoder as brightness and colour planes (full range, BT.709).
final class FrameColourTests: XCTestCase {
    private func near(_ want: Int, _ got: Int, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertTrue(abs(want - got) <= 4, "\(want) ~ \(got)", file: file, line: line)
    }

    func testGraysStayGray() {
        XCTAssertEqual(0xFF00_0000, FrameColour.argb(0, 128, 128))
        XCTAssertEqual(0xFFFF_FFFF, FrameColour.argb(255, 128, 128))
        XCTAssertEqual(0xFF80_8080, FrameColour.argb(128, 128, 128))
    }

    func testRedAndBlueComeBack() {
        let red = FrameColour.argb(54, 99, 255)
        near(255, part(red, 16))
        near(0, part(red, 8))
        near(0, part(red, 0))
        let blue = FrameColour.argb(18, 255, 116)
        near(0, part(blue, 16))
        near(0, part(blue, 8))
        near(255, part(blue, 0))
    }
}
