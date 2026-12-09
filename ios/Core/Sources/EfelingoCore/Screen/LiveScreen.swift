// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of LiveScreen.kt of the Android app.
import Foundation

/// Her zaman: the whole PS5 picture is read again when it changed and `every` seconds passed, and its texts go over
/// the game without a press. Texts that stay are sent again every `keep` seconds, so the television keeps them; texts
/// that went away are taken away once. Only the reading loop's thread uses it.
public final class LiveScreen {
    public static let EVERY = 2.0
    public static let KEEP = 4.0
    /// How long the television keeps live texts that are not sent again.
    public static let HOLD = 9.0
    public static let SLOW_MS = 1500.0

    private let every: Double
    private let keep: Double
    private var readAt = -Double.infinity
    private var sentAt = -Double.infinity
    private var sent: [Patch] = []
    private var took: [Double] = []

    public init(every: Double = EVERY, keep: Double = KEEP) {
        self.every = every
        self.keep = keep
    }

    public func ready(_ now: Double) -> Bool { now - readAt >= every }

    public func read(_ now: Double, ms: Double) {
        readAt = now
        took.append(ms)
        if took.count > 3 { took.removeFirst(took.count - 3) }
    }

    /// The phone cannot keep up: its last three whole readings took more than SLOW_MS on average.
    public var slow: Bool { took.count >= 3 && took.reduce(0, +) / Double(took.count) > Self.SLOW_MS }

    /// The texts worth a patch: words, not Turkish, and not the subtitles, which get their own Turkish below. The
    /// wrapped lines of one text come as one, so it is translated whole and its Turkish fills the same place.
    public func texts(_ found: [Line], talks: [Line]) -> [Block] {
        // `talks` are all the lines read where the subtitles stand; a menu or a hint there is no talk and stays here
        let said = joinTalks(talks)
        return Array(blocks(found.filter { line in
            line.text.filter(\.isLetter).count >= 3 && !looksTurkish(line.text) && !said.contains { $0.box.overlap(line.box) > 0.3 }
        }).prefix(Patches.MOST))
    }

    /// Whether `patches` go out now.
    public func send(_ now: Double, _ patches: [Patch]) -> Bool {
        let due = patches != sent || (!patches.isEmpty && now - sentAt >= keep)
        if due {
            sent = patches
            sentAt = now
        }
        return due
    }
}
