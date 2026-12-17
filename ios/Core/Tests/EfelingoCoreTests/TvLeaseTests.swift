// SPDX-License-Identifier: AGPL-3.0-only
import XCTest
@testable import EfelingoCore

/// The sender's side of TvLeaseTest.kt: every line for the television carries its sender, order and lease.
final class TvLeaseTests: XCTestCase {
    func testAStampCarriesTheSenderTheOrderAndTheLease() {
        let stamp = LeaseStamp(sid: "a")
        let first = stamp.stamp(["turkish": "Bir"])
        let second = stamp.stamp(["turkish": "İki"])
        XCTAssertEqual(first["sid"] as? String, "a")
        XCTAssertEqual(first["seq"] as? Int, 1)
        XCTAssertEqual(second["seq"] as? Int, 2)
        XCTAssertEqual(first["lease"] as? Double, LeaseStamp.lease)
        XCTAssertEqual(second["turkish"] as? String, "İki")
    }

    func testTwoStampsAreTwoSenders() {
        XCTAssertNotEqual(LeaseStamp().stamp([:])["sid"] as? String, LeaseStamp().stamp([:])["sid"] as? String)
    }

    func testTheRunsSenderGoesOnWithOneOrder() {
        let first = LeaseStamp.shared.stamp([:])
        let second = LeaseStamp.shared.stamp([:])
        XCTAssertEqual(first["sid"] as? String, second["sid"] as? String)
        XCTAssertGreaterThan(second["seq"] as? Int ?? 0, first["seq"] as? Int ?? 0)
    }

    func testALostLineStaysAtMostASecondAndBearsTwoLostRenewals() {
        XCTAssertLessThanOrEqual(LeaseStamp.lease, 1.0)
        XCTAssertGreaterThan(LeaseStamp.lease, 3 * LeaseStamp.renew)
    }
}
