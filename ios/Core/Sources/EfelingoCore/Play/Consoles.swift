// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of the pure parts of tv/app/src/main/kotlin/com/efe/altyazitr/play/Consoles.kt; the calls into libchiaki
// live in the app (Play/Chiaki.swift).
import Foundation

/// A PS5 (or PS4) that answered the search. hostId: the console's lasting identity (12 hex digits, upper case) or "".
public struct ConsoleInfo: Equatable {
    public let host: String
    public let name: String
    public let hostId: String
    public let awake: Bool
    public let ps5: Bool

    public init(host: String, name: String, hostId: String, awake: Bool, ps5: Bool) {
        self.host = host
        self.name = name
        self.hostId = hostId
        self.awake = awake
        self.ps5 = ps5
    }
}

/// This phone's pairing with a console. The keys never go to the log or the screen; description is name and address only.
public struct RegisteredConsole: Equatable, CustomStringConvertible {
    public let host: String
    public let name: String
    public let hostId: String
    public let registKey: [UInt8]
    public let morning: [UInt8]
    public let ps5: Bool

    public init(host: String, name: String, hostId: String, registKey: [UInt8], morning: [UInt8], ps5: Bool) {
        self.host = host
        self.name = name
        self.hostId = hostId
        self.registKey = registKey
        self.morning = morning
        self.ps5 = ps5
    }

    /// The same pairing at a new address.
    public func at(_ host: String) -> RegisteredConsole {
        RegisteredConsole(host: host, name: name, hostId: hostId, registKey: registKey, morning: morning, ps5: ps5)
    }

    /// The wake credential: the regist key's hex text up to its first zero byte.
    public var wakeCredential: UInt64? {
        let end = registKey.firstIndex(of: 0) ?? registKey.count
        guard end > 0, let text = String(bytes: registKey[..<end], encoding: .ascii) else { return nil }
        return UInt64(text, radix: 16)
    }

    public var json: [String: Any] {
        ["host": host, "name": name, "hostId": hostId, "registKey": Data(registKey).base64EncodedString(),
         "morning": Data(morning).base64EncodedString(), "ps5": ps5]
    }

    /// A stored pairing; nil when it cannot be read.
    public static func from(json o: [String: Any]) -> RegisteredConsole? {
        guard let host = o["host"] as? String, let name = o["name"] as? String,
              let key = (o["registKey"] as? String).flatMap({ Data(base64Encoded: $0) }),
              let morning = (o["morning"] as? String).flatMap({ Data(base64Encoded: $0) }) else { return nil }
        return RegisteredConsole(host: host, name: name, hostId: o["hostId"] as? String ?? "", registKey: [UInt8](key),
                                 morning: [UInt8](morning), ps5: o["ps5"] as? Bool ?? true)
    }

    public var description: String { "\(name) (\(host))" }
}

/// Why pairing failed, as the person reads it.
public enum RegistrationFailure: String {
    case wrongPin = "Kod kabul edilmedi. PS5'te yeni kod al ve tekrar yaz."
    case notFound = "PS5 bulunamadı. PS5 açık mı, telefon aynı Wi-Fi'da mı?"
    case other = "PS5 ile eşleşilemedi. PS5'i yeniden başlatıp tekrar dene."

    public var turkish: String { rawValue }
}

public struct RegistrationError: Error {
    public let failure: RegistrationFailure
    public let detail: String?

    public init(failure: RegistrationFailure, detail: String?) {
        self.failure = failure
        self.detail = detail
    }
}

/// What libchiaki said about one pairing try (efl_register in efelingo_play.c).
public struct NativeOutcome {
    /// 0 success, 1 the PS5 refused or failed, 2 no answer, -1 could not start.
    public var code: Int32 = -1
    /// The reason the PS5 gave (such as 0x80108b02), else 0.
    public var reason: UInt32 = 0
    public var nickname: String?
    public var registKey: [UInt8]?
    public var morning: [UInt8]?
    /// The PS5's MAC address (6 bytes).
    public var serverMac: [UInt8]?
    /// libchiaki's error lines, one per line.
    public var errors: String?

    public init() {}

    public var errorLines: [String] {
        (errors ?? "").split(separator: "\n").map(String.init).filter { !$0.trimmed.isEmpty }
    }
}

public enum Consoles {
    static let REGIST_FAILED: UInt32 = 0x80108b09
    static let SEARCH_ATTEMPTS = 3
    /// libchiaki's targets (common.h): the PS5, and the PS4 from system 8.0 on.
    public static let TARGET_PS5: Int32 = 1_000_100
    public static let TARGET_PS4: Int32 = 1000
    /// Search kinds for efelingo_play.c: 1 PS5, 2 PS4.
    public static let KINDS: Int32 = 1 | 2

    /// "address\tname\tawake(0/1)[\ttitle id\ttitle name[\thost-id[\tkind(4/5)\tsystem version]]]".
    public static func parse(_ line: String) -> ConsoleInfo? {
        let parts = line.split(separator: "\t", omittingEmptySubsequences: false).map(String.init)
        if parts.count < 3 { return nil }
        return ConsoleInfo(host: parts[0], name: parts[1], hostId: hostId(parts.count > 5 ? parts[5] : nil),
                           awake: parts[2] == "1", ps5: (parts.count > 6 ? parts[6] : nil) != "4")
    }

    /// Hex digits only, upper case; empty or all zeros is "".
    public static func hostId(_ raw: String?) -> String {
        guard let raw else { return "" }
        let hex = raw.uppercased().filter { ("0"..."9").contains($0) || ("A"..."F").contains($0) }
        return hex.allSatisfy { $0 == "0" } ? "" : hex
    }

    /// The host ID from the MAC address the console gives at pairing.
    public static func hostIdFromMac(_ mac: [UInt8]?) -> String {
        guard let mac else { return "" }
        return hostId(mac.prefix(6).map { String(format: "%02X", $0) }.joined())
    }

    /// Our console among the answers: by host ID when the pairing has one, else only at the saved address. A name is
    /// never enough to follow a moved console: any device in the home network could answer with the same name and would
    /// then get the wake packet and the session request.
    public static func find(_ saved: RegisteredConsole, _ seen: [ConsoleInfo]) -> ConsoleInfo? {
        let sameKind = seen.filter { $0.ps5 == saved.ps5 }
        if !saved.hostId.isEmpty { return sameKind.first { $0.hostId == saved.hostId } }
        return sameKind.first { $0.host == saved.host }
    }

    /// The 8-digit code the PS5 shows; spaces, dashes and dots are skipped. Anything else, or not 8 digits: nil.
    public static func pin(_ text: String) -> Int32? {
        var digits = ""
        for c in text {
            if c.isWhitespace || "-._".contains(c) { continue }
            guard c.isASCII, c.isNumber else { return nil }
            digits.append(c)
        }
        return digits.count == 8 ? Int32(digits) : nil
    }

    /// The pairing tries: an unanswered search is tried again (at most three times); any other end is final.
    public static func registerWith(host: String, ps5: Bool, pause: () -> Void,
                                    attempt: () -> NativeOutcome) -> Result<RegisteredConsole, RegistrationError> {
        var last: RegistrationError?
        for round in 1...SEARCH_ATTEMPTS {
            let outcome = attempt()
            if outcome.code == 0 {
                if let key = outcome.registKey, let morning = outcome.morning {
                    return .success(RegisteredConsole(host: host, name: outcome.nickname ?? (ps5 ? "PS5" : "PS4"),
                                                      hostId: hostIdFromMac(outcome.serverMac), registKey: key,
                                                      morning: morning, ps5: ps5))
                }
                return .failure(RegistrationError(failure: .other, detail: "no keys in the answer"))
            }
            last = RegistrationError(failure: failure(outcome), detail: outcome.errorLines.first)
            if !searchUnanswered(outcome) || round == SEARCH_ATTEMPTS { break }
            pause()
        }
        return .failure(last ?? RegistrationError(failure: .other, detail: nil))
    }

    /// What a failed pairing means for the person (rules from CouchSubs' Registration.failureFrom).
    public static func failure(_ outcome: NativeOutcome) -> RegistrationFailure {
        let lines = outcome.errorLines
        func any(_ needles: String...) -> Bool { lines.contains { line in needles.contains { line.contains($0) } } }
        if outcome.code == 1 && outcome.reason == REGIST_FAILED { return .wrongPin }
        if outcome.code == 1 && outcome.reason != 0 { return .other }
        if outcome.code == 2 { return .notFound }
        // the console answered the search but turned the pairing away: its "Cihaz Bağla" screen is closed
        if any("search response") && any("Connection refused") { return .wrongPin }
        if any("connect for request") { return .other }
        if searchUnanswered(outcome) { return .notFound }
        return .other
    }

    private static func searchUnanswered(_ outcome: NativeOutcome) -> Bool {
        if outcome.code != 1 || outcome.reason != 0 { return false }
        let lines = outcome.errorLines
        func any(_ needles: [String]) -> Bool { lines.contains { line in needles.contains { line.contains($0) } } }
        return any(["search response", "connect for search", "send search", "Regist search failed", "Regist connect failed"]) &&
            !any(["Connection refused", "connect for request"])
    }

    /// The other addresses of a /24 home network around `local`.
    public static func subnetAddresses(around local: String) -> [String] {
        guard isPrivate(local), let dot = local.lastIndex(of: ".") else { return [] }
        let prefix = local[..<dot]
        return (1...254).map { "\(prefix).\($0)" }.filter { $0 != local }
    }

    /// 192.168/16, 10/8, 172.16-31.
    public static func isPrivate(_ address: String) -> Bool {
        let parts = address.split(separator: ".").compactMap { Int($0) }
        if parts.count != 4 { return false }
        return parts[0] == 10 || (parts[0] == 192 && parts[1] == 168) || (parts[0] == 172 && (16...31).contains(parts[1]))
    }
}
