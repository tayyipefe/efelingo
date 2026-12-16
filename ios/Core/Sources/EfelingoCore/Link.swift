// SPDX-License-Identifier: AGPL-3.0-only
// The phone-to-television protocol of tv/app/src/main/kotlin/com/efe/altyazitr/Link.kt, seen from the iPhone: subtitles
// go as JSON to http://<tv>:8765/subtitle with the code on the TV's screen; "EFELINGO?" on UDP 8766 finds the TV.
import Foundation

public let LINK_PORT = 8765
public let FIND_PORT: UInt16 = 8766
public let FIND_WORD = "EFELINGO?"

/// Another Efelingo in the home network.
public struct Found: Equatable {
    public let address: String
    public let port: Int
    public let name: String
    public let kind: String
}

/// How a question to the television ended.
public enum TvAnswer {
    case answered([String: Any])
    case refused(Int)
    case unreachable
}

/// A line stands on the television only while its sender is there (TvLease.kt on the television, tv_link.py on the
/// laptop): every /subtitle carries "sid" (this run), "seq" (its order) and "lease" (seconds it may stand), and a shown
/// line is said again every `renew` seconds with "renew": true.
public final class LeaseStamp {
    /// A lost sender's line stands at most a second; two lost renewals in a row do not take it away (TvLease.kt).
    public static let lease = 1.0
    public static let renew = 0.25
    /// This iPhone as a sender: one for the whole run, so a new connection goes on with the same order.
    public static let shared = LeaseStamp()
    private let sid: String
    private var seq = 0
    private let lock = NSLock()

    public init(sid: String = String(UUID().uuidString.prefix(12))) { self.sid = sid }

    public func stamp(_ body: [String: Any]) -> [String: Any] {
        lock.lock()
        defer { lock.unlock() }
        seq += 1
        var out = body
        out["sid"] = sid
        out["seq"] = seq
        out["lease"] = LeaseStamp.lease
        return out
    }
}

public enum TvLink {
    /// What the player should know after something was sent to the television.
    public static func state(_ answer: TvAnswer) -> String {
        switch answer {
        case .refused(403): return "Televizyonun kodu yanlış. Bağlantı sayfasından düzelt."
        case .refused(429): return "Çok fazla yanlış kod yazıldı. Biraz sonra yeniden dene."
        case .refused, .unreachable: return "Televizyona ulaşılamadı. Televizyonda bir kez Efelingo'yu aç."
        case let .answered(body):
            if body["solo"] as? Bool == true { return "Televizyondaki Efelingo'da görevi \"Yalnız ekran\" yap." }
            if body["waiting"] as? Bool == true { return "Televizyon bağlı. Televizyonda BAŞLAT'a bas." }
            return "Çalışıyor, televizyona gönderiyor"
        }
    }

    /// A line for the television, with the place and look chosen on the Görünüm page (by default under the English, in
    /// the TV's own look).
    /// `sheet` is the whole frame blurred, for the Bulanık box.
    public static func subtitle(english: String, turkish: String, box: Box?, code: String, place: Place = Place("below"),
                                look: Look = Look(), sheet: Blur? = nil) -> [String: Any] {
        var body: [String: Any] = ["english": english, "turkish": turkish, "place": place.kind, "move": Double(place.move),
                                   "code": code]
        if let b = box { body["box"] = [Double(b.x), Double(b.y), Double(b.w), Double(b.h)] }
        if let sheet {
            body["sheet"] = sheet.encode()
            body["sw"] = sheet.width
        }
        return look.into(body)
    }

    /// The Turkish of the whole PS5 screen for the television, for `seconds`; `live` (Her zaman) keeps the subtitle
    /// under it. No patches take them away.
    public static func patches(_ patches: [Patch], seconds: Double, live: Bool, code: String) -> [String: Any] {
        var body: [String: Any] = ["patches": Patches.toJson(patches), "seconds": seconds, "code": code]
        if live { body["live"] = true }
        return body
    }

    /// Takes the Turkish off the television.
    public static func hide(code: String) -> [String: Any] { ["hide": true, "code": code] }

    /// An answer to "EFELINGO?"; nil when it is not Efelingo's.
    public static func found(_ data: Data, from address: String) -> Found? {
        guard let object = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any],
              object["app"] as? String == "Efelingo" else { return nil }
        return Found(address: address, port: object["port"] as? Int ?? LINK_PORT, name: object["name"] as? String ?? "",
                     kind: object["kind"] as? String ?? "")
    }

    /// "192.168.1.103" or "192.168.1.103:8765" typed by the person: address and port; nil when it is no IPv4 address.
    public static func address(_ typed: String) -> (host: String, port: Int)? {
        let text = typed.trimmed
        let parts = text.split(separator: ":", omittingEmptySubsequences: false)
        guard parts.count <= 2 else { return nil }
        let host = String(parts[0])
        let numbers = host.split(separator: ".", omittingEmptySubsequences: false).map { Int($0) }
        guard numbers.count == 4, numbers.allSatisfy({ $0 != nil && (0...255).contains($0!) }) else { return nil }
        if parts.count == 2 {
            guard let port = Int(parts[1]), (1...65535).contains(port) else { return nil }
            return (host, port)
        }
        return (host, LINK_PORT)
    }
}

/// Average brightness of the band [top, bottom) of a luma plane, as wide x tall cells (0..255).
public func cells(luma: UnsafePointer<UInt8>, width: Int, height: Int, rowStride: Int, top: Float, bottom: Float,
                  wide: Int = 64, tall: Int = 16) -> [Float] {
    let y0 = min(max(0, Int(top * Float(height))), height - 1)
    let high = min(max(1, Int((bottom - top) * Float(height))), height - y0)
    var sums = [Float](repeating: 0, count: wide * tall)
    var counts = [Float](repeating: 0, count: wide * tall)
    // every second pixel and row is enough for an average
    var y = 0
    while y < high {
        let row = luma + (y0 + y) * rowStride
        let cy = y * tall / high
        var x = 0
        while x < width {
            let cell = cy * wide + x * wide / width
            sums[cell] += Float(row[x])
            counts[cell] += 1
            x += 2
        }
        y += 2
    }
    return zip(sums, counts).map { $1 > 0 ? $0 / $1 : 0 }
}

private let BLACK: Float = 4
private let LIT_SHARE: Float = 0.02

/// A black picture: at most 2% of the cells are lit (a line and a clock may stay lit over a black game).
public func isBlack(_ cells: [Float]) -> Bool { Float(cells.filter { $0 >= BLACK }.count) <= Float(cells.count) * LIT_SHARE }
