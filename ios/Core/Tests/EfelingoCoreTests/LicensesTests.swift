// SPDX-License-Identifier: AGPL-3.0-only
// The cases of LicensesTest.kt of the Android app, and the made-up scene of "Deneme sahnesi".
import Foundation
import XCTest
@testable import EfelingoCore

final class LicensesTests: XCTestCase {
    /// ios/, where LICENSE and NOTICE lie.
    private let folder = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()

    func testTheSummaryNamesTheLicenceTheSourceAndWhoseWorkIsCarried() {
        let summary = Licenses.summary()
        XCTAssertTrue(summary.contains("GNU AGPL-3.0"))
        XCTAssertTrue(summary.contains("https://github.com/tayyipefe/efelingo"))
        XCTAssertTrue(summary.contains("CouchSubs"))
        XCTAssertTrue(summary.contains("chiaki-ng"))
        XCTAssertTrue(summary.hasSuffix(Licenses.SONY))
    }

    func testThePageHasTheSummaryTheNoticesAndTheWholeLicence() throws {
        let notice = try String(contentsOf: folder.appendingPathComponent("NOTICE"), encoding: .utf8)
        let license = try String(contentsOf: folder.appendingPathComponent("LICENSE"), encoding: .utf8)
        let page = Licenses.page(notice: notice, license: license)
        XCTAssertTrue(page.hasPrefix(Licenses.summary()))
        XCTAssertTrue(page.contains("chiaki-ng"))
        XCTAssertTrue(page.contains("GNU AFFERO GENERAL PUBLIC LICENSE"))
    }

    func testAMissingTextIsLeftOut() {
        XCTAssertEqual(Licenses.page(notice: nil, license: "  "), Licenses.summary())
    }

    func testTheSceneSaysItsTalksInTurnAndOverAgain() {
        XCTAssertEqual(DemoScript.text(at: 0), "CAL - I have a bad feeling about this.\nStay close to me.")
        XCTAssertEqual(DemoScript.text(at: 4.1), "BODE - They are right behind us. We need to move!")
        XCTAssertEqual(DemoScript.text(at: 7.5), "")
        XCTAssertEqual(DemoScript.text(at: 13.0), "Nice try.")
        XCTAssertEqual(DemoScript.round, 19.4, accuracy: 0.001)
        XCTAssertEqual(DemoScript.text(at: DemoScript.round + 0.5), DemoScript.text(at: 0.5))
        XCTAssertEqual(DemoScript.text(at: -3), DemoScript.text(at: 0))
    }
}
