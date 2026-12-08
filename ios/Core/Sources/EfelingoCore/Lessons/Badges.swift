// SPDX-License-Identifier: AGPL-3.0-only
// The badges of the Öğren page and the home screen box of the streak, as Badges.kt and StreakWidget.kt on the Android
// phone. Badges come from a streak of days, learned words and words met in the games; once earned they stay.
import Foundation

public enum Badges {
    public enum Kind: CaseIterable, Equatable { case streak, learned, met }

    /// `name` is the aim, `done` what is said once it is earned; `mark` is drawn inside the badge.
    public struct Badge: Equatable {
        public let id: String
        public let kind: Kind
        public let need: Int
        public let name: String
        public let mark: String

        public var done: String {
            switch kind {
            case .streak: return name
            case .learned: return "\(need) kelime öğrendin"
            case .met: return "oyunda \(need) kelime gördün"
            }
        }
    }

    /// `best` is the longest streak, `learned` the words learned now, `met` the words met in the games.
    public struct Stats: Equatable {
        public let best: Int
        public let learned: Int
        public let met: Int

        public init(best: Int, learned: Int, met: Int) {
            self.best = best
            self.learned = learned
            self.met = met
        }
    }

    public static let ALL: [Badge] = [
        Badge(id: "streak-3", kind: .streak, need: 3, name: "3 günlük seri", mark: "3"),
        Badge(id: "streak-7", kind: .streak, need: 7, name: "1 haftalık seri", mark: "7"),
        Badge(id: "streak-14", kind: .streak, need: 14, name: "2 haftalık seri", mark: "14"),
        Badge(id: "streak-30", kind: .streak, need: 30, name: "1 aylık seri", mark: "30"),
        Badge(id: "streak-100", kind: .streak, need: 100, name: "100 günlük seri", mark: "100"),
        Badge(id: "learned-10", kind: .learned, need: 10, name: "10 kelime öğren", mark: "10"),
        Badge(id: "learned-50", kind: .learned, need: 50, name: "50 kelime öğren", mark: "50"),
        Badge(id: "learned-100", kind: .learned, need: 100, name: "100 kelime öğren", mark: "100"),
        Badge(id: "learned-250", kind: .learned, need: 250, name: "250 kelime öğren", mark: "250"),
        Badge(id: "learned-500", kind: .learned, need: 500, name: "500 kelime öğren", mark: "500"),
        Badge(id: "met-100", kind: .met, need: 100, name: "oyunda 100 kelime gör", mark: "100"),
        Badge(id: "met-500", kind: .met, need: 500, name: "oyunda 500 kelime gör", mark: "500"),
        Badge(id: "met-1000", kind: .met, need: 1000, name: "oyunda 1000 kelime gör", mark: "1000"),
    ]

    public static func count(_ s: Stats, _ kind: Kind) -> Int {
        switch kind {
        case .streak: return s.best
        case .learned: return s.learned
        case .met: return s.met
        }
    }

    public static func earned(_ s: Stats) -> [Badge] { ALL.filter { count(s, $0.kind) >= $0.need } }

    /// Earned now but not kept yet: these are cheered once.
    public static func fresh(_ s: Stats, kept: Set<String>) -> [Badge] { earned(s).filter { !kept.contains($0.id) } }

    /// A kept badge stays, even when its count falls back (a word answered wrong again).
    public static func shown(_ s: Stats, kept: Set<String>) -> [Badge] {
        ALL.filter { kept.contains($0.id) || count(s, $0.kind) >= $0.need }
    }

    /// The nearest badge of each kind not earned yet, with the count of now.
    public static func next(_ s: Stats) -> [(badge: Badge, now: Int)] {
        Kind.allCases.compactMap { kind in
            ALL.first { $0.kind == kind && count(s, kind) < $0.need }.map { (badge: $0, now: count(s, kind)) }
        }
    }
}

/// What the home screen box needs to tell the streak on any later day, written by the app for the widget.
public struct StreakBox: Codable, Equatable {
    /// The app group the app and its widget share, and the key of the box in the group's defaults.
    public static let GROUP = "group.com.efe.efelingo"
    public static let KEY = "streak-box"

    /// The day it was written, counted from 1 January 1970 where the phone is.
    public let day: Int64
    public let right: Int
    public let goal: Int
    /// The streak as of `lastMet`, before any missed day.
    public let streak: Int
    public let best: Int
    public let freezes: Int
    public let lastMet: Int64?

    public init(day: Int64, right: Int, goal: Int, streak: Int, best: Int, freezes: Int, lastMet: Int64?) {
        self.day = day
        self.right = right
        self.goal = goal
        self.streak = streak
        self.best = best
        self.freezes = freezes
        self.lastMet = lastMet
    }

    /// Today as the box sees it at `now`: a new day starts at zero, and the streak stands while freezes cover the gap.
    public func today(now: Int64, zone: TimeZone) -> LearnProgress.Today {
        let nowDay = LearnProgress.day(of: now, zone: zone)
        let shown: Int
        if let last = lastMet, nowDay - last - 1 <= Int64(freezes) { shown = streak } else { shown = 0 }
        let sameDay = nowDay == day
        return LearnProgress.Today(right: sameDay ? right : 0, goal: goal, streak: shown, best: best, freezes: freezes,
                                   xp: sameDay ? right * LearnProgress.XP : 0)
    }
}
