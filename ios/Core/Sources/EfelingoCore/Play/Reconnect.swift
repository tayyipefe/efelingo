// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/play/Reconnect.kt and PlayStatus.kt.
import Foundation

/// libchiaki's session events and quit codes as efelingo_play.c hands them on.
public enum Native {
    public static let EVENT_CONNECTED: Int32 = 1
    public static let EVENT_LOGIN_PIN: Int32 = 2
    public static let EVENT_QUIT: Int32 = 3

    public static let QUIT_STOPPED: Int32 = 1
    public static let QUIT_IN_USE: Int32 = 2
    public static let QUIT_REFUSED: Int32 = 3
    public static let QUIT_NETWORK: Int32 = 4
    public static let QUIT_OTHER: Int32 = 5
    public static let QUIT_RP_CRASHED: Int32 = 6
    public static let QUIT_PSN_REGIST_FAILED: Int32 = 7
    public static let QUIT_CONSOLE_CLOSED: Int32 = 8
}

/// Why the PS5 link ended, as the person reads it.
public enum DisconnectKind: String {
    case stopped = ""
    case inUse = "PS5'e başka bir cihaz bağlı. Bilgisayardaki ya da telefondaki Remote Play'i kapat."
    case refused = "PS5 bağlantıyı reddetti. PS5'i yeniden eşle."
    case network = "Bağlantı koptu, yeniden bağlanıyor."
    case consoleClosed = "PS5 kapandı ya da uykuya geçti."
    case notWoken = "PS5 uyanmadı. PS5'te \"Ağdan açmayı etkinleştir\" ve \"İnternete bağlı kal\" açık olmalı."
    case rpCrashed = "PS5'te Remote Play durdu, yeniden deneniyor."
    case noPicture = "PS5'ten görüntü gelmiyor. Bağlantı yeniden kuruluyor."
    case other = "PS5 bağlantısı kesildi."

    public var turkish: String { rawValue }

    /// The PS5's reasons that mean it no longer knows this phone's pairing.
    private static let PAIRING_GONE: Set<UInt64> = [0x80108b09, 0x80108b02, 0x80108b26]
    private static let MARKER = "Reported Application Reason:"
    /// The session request did not reach the PS5 or got no answer: usual right after it woke.
    private static let UNREACHABLE = [
        "Session request connect failed eventually",
        "Failed to send session request",
        "Failed to receive session request response",
    ]

    /// The kind for libchiaki's quit code; a general quit is told apart by the newest line that says why.
    public static func of(_ quitCode: Int32, _ reason: String?) -> DisconnectKind {
        switch quitCode {
        case Native.QUIT_STOPPED: return .stopped
        case Native.QUIT_IN_USE: return .inUse
        case Native.QUIT_REFUSED, Native.QUIT_NETWORK: return .network
        case Native.QUIT_RP_CRASHED: return .rpCrashed
        case Native.QUIT_CONSOLE_CLOSED: return .consoleClosed
        case Native.QUIT_PSN_REGIST_FAILED: return .refused
        default:
            let lines = (reason ?? "").components(separatedBy: .newlines)
            return lines.compactMap(fromLine).last ?? .other
        }
    }

    private static func fromLine(_ line: String) -> DisconnectKind? {
        if let at = line.range(of: MARKER) {
            let rest = line[at.upperBound...].drop(while: \.isWhitespace)
            var token = String(rest.prefix { !$0.isWhitespace }).lowercased()
            if token.hasPrefix("0x") { token.removeFirst(2) }
            guard let code = UInt64(token, radix: 16) else { return nil }
            return PAIRING_GONE.contains(code) ? .refused : .other
        }
        return UNREACHABLE.contains { line.contains($0) } ? .network : nil
    }
}

/// How long to wait before the PS5 link is tried again, or nil to stop (see Reconnect.kt).
public final class ReconnectPolicy {
    public static let STABLE_AFTER_MS: Int64 = 2 * 60_000
    public static let NETWORK_GIVE_UP_AFTER_MS: Int64 = 15 * 60_000
    private static let MAX_DELAY_MS: Int64 = 60_000
    private static let MAX_NETWORK_DELAY_MS: Int64 = 30_000
    private static let AFTER_DROP_ATTEMPT = 2
    private static let MAX_CRASH_RETRIES = 2
    private static let MAX_CONSOLE_CLOSED_RETRIES = 1
    private static let QUICK_NETWORK_RETRIES = 5
    private static let MAX_UNSTABLE_SESSIONS = 5

    private let lock = NSLock()
    private var attempt = 0
    private var crashes = 0
    private var consoleClosed = 0
    private var networkFailures = 0
    private var networkSince: Int64?
    private var unstableSessions = 0

    public init() {}

    public func reset() {
        lock.lock(); defer { lock.unlock() }
        attempt = 0
        crashes = 0
        consoleClosed = 0
        networkFailures = 0
        networkSince = nil
        unstableSessions = 0
    }

    /// sessionMs: how long the session that ended was connected, 0 when it did not connect.
    public func next(_ kind: DisconnectKind, _ sessionMs: Int64, _ nowMs: Int64) -> Int64? {
        lock.lock(); defer { lock.unlock() }
        if kind == .stopped || kind == .refused || kind == .notWoken { return nil }
        let streamed = sessionMs > 0
        if streamed {
            if sessionMs >= Self.STABLE_AFTER_MS {
                attempt = 0
                consoleClosed = 0
                networkFailures = 0
                unstableSessions = 0
            }
            attempt = max(attempt, Self.AFTER_DROP_ATTEMPT)
            crashes = 0
            networkSince = nil
        }
        let network = Self.isNetwork(kind)
        if kind == .rpCrashed {
            crashes += 1
            if crashes > Self.MAX_CRASH_RETRIES { return nil }
        } else if kind == .consoleClosed {
            consoleClosed += 1
            if consoleClosed > Self.MAX_CONSOLE_CLOSED_RETRIES { return nil }
        } else if network {
            networkFailures += 1
            let since = networkSince ?? nowMs
            networkSince = since
            if streamed && sessionMs < Self.STABLE_AFTER_MS {
                unstableSessions += 1
                if unstableSessions > Self.MAX_UNSTABLE_SESSIONS { return nil }
            }
            if networkFailures > Self.QUICK_NETWORK_RETRIES && nowMs - since >= Self.NETWORK_GIVE_UP_AFTER_MS { return nil }
        }
        if kind == .inUse { attempt = max(attempt, Self.AFTER_DROP_ATTEMPT) }
        let delay = min(Self.MAX_DELAY_MS, Int64(2_000) << attempt)
        attempt = min(attempt + 1, 5)
        return network ? min(delay, Self.MAX_NETWORK_DELAY_MS) : delay
    }

    private static func isNetwork(_ kind: DisconnectKind) -> Bool { kind == .network || kind == .noPicture || kind == .other }
}

/// After two network-like drops within windowMs, the PS5 is asked for 720p instead of 1080p.
public final class QualityFallback {
    private let windowMs: Int64
    private let dropsToLower: Int
    private let lock = NSLock()
    private var drops: [Int64] = []
    private var lowered = false

    public init(windowMs: Int64 = 600_000, dropsToLower: Int = 2) {
        self.windowMs = windowMs
        self.dropsToLower = dropsToLower
    }

    public var height: Int { lock.lock(); defer { lock.unlock() }; return lowered ? 720 : 1080 }

    public func dropped(_ kind: DisconnectKind, _ nowMs: Int64) {
        lock.lock(); defer { lock.unlock() }
        if lowered || (kind != .network && kind != .other && kind != .noPicture) { return }
        drops.append(nowMs)
        while let first = drops.first, nowMs - first > windowMs { drops.removeFirst() }
        if drops.count >= dropsToLower { lowered = true }
    }
}

/// Notices a connected session that gives no picture: none within firstMs of the start, or none for stallMs after the last.
public final class PictureWatchdog {
    private let stallMs: Int64
    private let firstMs: Int64
    private let lock = NSLock()
    private var since: Int64?
    private var hasPicture = false

    public init(stallMs: Int64 = 15_000, firstMs: Int64 = 5_000) {
        self.stallMs = stallMs
        self.firstMs = firstMs
    }

    public func started(_ nowMs: Int64) {
        lock.lock(); defer { lock.unlock() }
        since = nowMs
        hasPicture = false
    }

    public func frame(_ nowMs: Int64) {
        lock.lock(); defer { lock.unlock() }
        if since == nil { return }
        since = nowMs
        hasPicture = true
    }

    public func ended() {
        lock.lock(); defer { lock.unlock() }
        since = nil
    }

    public var hadPicture: Bool { lock.lock(); defer { lock.unlock() }; return hasPicture }

    public func stalled(_ nowMs: Int64) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard let last = since else { return false }
        return nowMs - last > (hasPicture ? stallMs : firstMs)
    }
}

/// Whether a resting PS5 is woken: only before the first connection of a start.
public final class WakePolicy {
    public enum Action { case connect, wake, waitUntilOn }

    private let lock = NSLock()
    private var hasStreamed = false

    public init() {}

    public func reset() { lock.lock(); hasStreamed = false; lock.unlock() }
    public func streamed() { lock.lock(); hasStreamed = true; lock.unlock() }

    /// awake: the search answer, nil when the PS5 did not answer.
    public func action(_ awake: Bool?) -> Action {
        lock.lock(); defer { lock.unlock() }
        if awake != false { return .connect }
        return hasStreamed ? .waitUntilOn : .wake
    }
}

/// Where the PS5 link stands.
public enum SessionState: Equatable {
    case connecting
    case streaming(width: Int, height: Int)
    case waiting(kind: DisconnectKind, retryInMs: Int64)
    case stopped(kind: DisconnectKind)
}

/// The status line while the phone reads from the PS5; the television's part, when there is one, follows it.
public enum PlayStatus {
    public static func line(_ state: SessionState, fps: Float, tv: String?) -> String {
        let ps5: String
        switch state {
        case .connecting: ps5 = "PS5'e bağlanılıyor..."
        case .streaming: ps5 = "PS5'e bağlı · \(Int(fps.rounded())) kare/sn"
        case let .waiting(kind, retryInMs): ps5 = "\(kind.turkish) (\(Int((Double(retryInMs) / 1000).rounded(.up))) sn)"
        case let .stopped(kind): ps5 = stopped(kind)
        }
        guard let tv, !tv.isEmpty else { return ps5 }
        return "\(ps5) · \(tv)"
    }

    /// No more tries: the line says what the person can do instead of promising another try.
    private static func stopped(_ kind: DisconnectKind) -> String {
        switch kind {
        case .stopped: return "PS5 bağlantısı kapalı"
        case .network: return "PS5'e ulaşılamıyor. PS5 açık mı, telefon aynı Wi-Fi'da mı?"
        case .rpCrashed: return "PS5'te Remote Play durdu. PS5'i tamamen kapatıp aç."
        case .noPicture: return "PS5'ten görüntü gelmiyor. Durdurup yeniden başlat."
        default: return kind.turkish
        }
    }
}
