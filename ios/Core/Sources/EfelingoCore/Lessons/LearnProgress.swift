// SPDX-License-Identifier: AGPL-3.0-only
// How the learning goes day by day, kept only on this phone like the lesson book: points for right answers, a daily
// goal of right answers, the streak of days the goal was met, and freezes that save a missed day. See Progress.kt on
// Android (named LearnProgress here, as Foundation has a Progress of its own).
import Foundation

public final class LearnProgress {
    public struct Today: Equatable {
        public let right: Int
        public let goal: Int
        public let streak: Int
        public let best: Int
        public let freezes: Int
        public let xp: Int

        public init(right: Int, goal: Int, streak: Int, best: Int, freezes: Int, xp: Int) {
            self.right = right
            self.goal = goal
            self.streak = streak
            self.best = best
            self.freezes = freezes
            self.xp = xp
        }
    }

    public struct Week: Equatable {
        public let right: Int
        public let xp: Int
        public let learned: Int
        public let days: Int

        public init(right: Int, xp: Int, learned: Int, days: Int) {
            self.right = right
            self.xp = xp
            self.learned = learned
            self.days = days
        }
    }

    private struct Day {
        var answered = 0
        var right = 0
        var xp = 0
        var learned = 0
        var met = false
    }

    public static let GOALS = [5, 10, 20]
    public static let XP = 10
    public static let FREEZE_EVERY = 7
    public static let MOST_FREEZES = 2
    private static let KEPT_DAYS = 60
    private static let DAY: Int64 = 86_400_000

    private let file: URL?
    private let clock: () -> Int64
    private let zone: TimeZone
    private let lock = NSLock()
    private var days: [Int64: Day] = [:]
    private var streak = 0
    private var best = 0
    private var freezes = 0
    private var lastMet: Int64?
    private var goalNow = LearnProgress.GOALS[1]
    private var kept: [String] = []

    public init(file: URL?, clock: @escaping () -> Int64 = { Int64(Date().timeIntervalSince1970 * 1000) },
                zone: TimeZone = .current) {
        self.file = file
        self.clock = clock
        self.zone = zone
        load()
    }

    private func locked<T>(_ work: () -> T) -> T {
        lock.lock()
        defer { lock.unlock() }
        return work()
    }

    /// Right answers a day asks for: 5, 10 or 20; any other number is not taken.
    public var goal: Int {
        get { locked { goalNow } }
        set {
            locked {
                guard Self.GOALS.contains(newValue) else { return }
                goalNow = newValue
                save()
            }
        }
    }

    /// One exercise answered; `learned` when the answer put the word among the learned ones.
    public func answered(right: Bool, learned: Bool = false) {
        locked {
            let today = dayOf(clock())
            var day = days[today] ?? Day()
            day.answered += 1
            if right { day.right += 1; day.xp += Self.XP }
            if learned { day.learned += 1 }
            if !day.met && day.right >= goalNow { day.met = true; reach(today) }
            days[today] = day
            for old in days.keys.sorted().prefix(max(0, days.count - Self.KEPT_DAYS)) { days.removeValue(forKey: old) }
            save()
        }
    }

    public func today() -> Today {
        locked {
            let today = dayOf(clock())
            let day = days[today]
            return Today(right: day?.right ?? 0, goal: goalNow, streak: shownStreak(today), best: best, freezes: freezes,
                         xp: day?.xp ?? 0)
        }
    }

    public func goalMetToday() -> Bool { locked { days[dayOf(clock())]?.met == true } }

    /// The badges earned so far; once earned, a badge is not taken back.
    public func badges() -> Set<String> { locked { Set(kept) } }

    public func keep(_ ids: [String]) {
        locked {
            let new = ids.filter { !kept.contains($0) }
            guard !new.isEmpty else { return }
            kept += new
            save()
        }
    }

    /// What the home screen box needs, written by the app for the widget.
    public func box() -> StreakBox {
        locked {
            let today = dayOf(clock())
            return StreakBox(day: today, right: days[today]?.right ?? 0, goal: goalNow, streak: streak, best: best,
                             freezes: freezes, lastMet: lastMet)
        }
    }

    /// The last seven days, today among them.
    public func week() -> Week {
        locked {
            let today = dayOf(clock())
            let seven = days.filter { $0.key >= today - 6 && $0.key <= today }.values
            return Week(right: seven.reduce(0) { $0 + $1.right }, xp: seven.reduce(0) { $0 + $1.xp },
                        learned: seven.reduce(0) { $0 + $1.learned }, days: seven.filter(\.met).count)
        }
    }

    public func clear() {
        locked {
            days.removeAll()
            streak = 0
            best = 0
            freezes = 0
            lastMet = nil
            kept = []
            if let file { try? FileManager.default.removeItem(at: file) }
        }
    }

    /// The goal was met on `day`: the streak grows, over missed days only when freezes cover them all.
    private func reach(_ day: Int64) {
        if let last = lastMet {
            let missed = day - last - 1
            if missed == 0 {
                streak += 1
            } else if missed >= 1 && missed <= Int64(freezes) {
                freezes -= Int(missed)
                streak += 1
            } else {
                streak = 1
            }
        } else {
            streak = 1
        }
        lastMet = day
        best = max(best, streak)
        if streak % Self.FREEZE_EVERY == 0 { freezes = min(Self.MOST_FREEZES, freezes + 1) }
    }

    /// Yesterday's streak still stands today, and so does one whose missed days the freezes can cover.
    private func shownStreak(_ today: Int64) -> Int {
        guard let last = lastMet else { return 0 }
        return today - last - 1 <= Int64(freezes) ? streak : 0
    }

    private func dayOf(_ millis: Int64) -> Int64 { Self.day(of: millis, zone: zone) }

    /// The day of the calendar where the phone is, counted from 1 January 1970.
    public static func day(of millis: Int64, zone: TimeZone) -> Int64 {
        let offset = Int64(zone.secondsFromGMT(for: Date(timeIntervalSince1970: Double(millis) / 1000))) * 1000
        let local = millis + offset
        return local >= 0 ? local / DAY : (local - DAY + 1) / DAY
    }

    // MARK: the file (kept only on the phone)

    private struct Saved: Codable {
        let goal: Int
        let streak: Int
        let best: Int
        let freezes: Int
        let last: Int64?
        let days: [String: [Int]]
        /// Missing in the files of 0.14 and before.
        let badges: [String]?
    }

    private func load() {
        guard let file, let data = try? Data(contentsOf: file) else { return }
        // a broken file is started again rather than stopping the app
        guard let saved = try? JSONDecoder().decode(Saved.self, from: data) else { return }
        var loaded: [Int64: Day] = [:]
        for (key, a) in saved.days {
            guard let day = Int64(key), a.count == 5 else { return }
            loaded[day] = Day(answered: a[0], right: a[1], xp: a[2], learned: a[3], met: a[4] == 1)
        }
        if Self.GOALS.contains(saved.goal) { goalNow = saved.goal }
        streak = saved.streak
        best = saved.best
        freezes = saved.freezes
        lastMet = saved.last
        days = loaded
        kept = saved.badges ?? []
    }

    private func save() {
        guard let file else { return }
        var saved: [String: [Int]] = [:]
        for (day, d) in days { saved[String(day)] = [d.answered, d.right, d.xp, d.learned, d.met ? 1 : 0] }
        let all = Saved(goal: goalNow, streak: streak, best: best, freezes: freezes, last: lastMet, days: saved,
                        badges: kept.isEmpty ? nil : kept)
        guard let data = try? JSONEncoder().encode(all) else { return }
        try? data.write(to: file, options: .atomic)
    }
}

/// Which exercise comes next in "Sına": two cards, then listening, then matching, over and over. See Drill.kt.
public enum Drill {
    public enum Kind: Equatable { case card, listen, match }

    /// `n` counts the exercises of this sitting; a kind the phone cannot do now becomes a card.
    public static func kind(_ n: Int, canSpeak: Bool, canMatch: Bool) -> Kind {
        switch n % 4 {
        case 2: return canSpeak ? .listen : .card
        case 3: return canMatch ? .match : .card
        default: return .card
        }
    }
}

/// The evening reminder to keep the streak; it says nothing on a day the goal is already met. See Reminder.kt.
public enum Reminder {
    public static let HOUR = 20

    /// Eight this evening, or tomorrow evening when that has passed.
    public static func nextAt(now: Int64, zone: TimeZone, hour: Int = HOUR) -> Int64 {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let time = Date(timeIntervalSince1970: Double(now) / 1000)
        var parts = calendar.dateComponents([.year, .month, .day], from: time)
        parts.hour = hour
        guard var at = calendar.date(from: parts) else { return now + 86_400_000 }
        if at <= time { at = calendar.date(byAdding: .day, value: 1, to: at) ?? at.addingTimeInterval(86_400) }
        return Int64((at.timeIntervalSince1970 * 1000).rounded())
    }

    /// Asked once, when the day's goal is first met and the reminder is still off.
    public static func offer(on: Bool, asked: Bool) -> Bool { !on && !asked }

    public static func text(_ today: LearnProgress.Today) -> String? {
        if today.right >= today.goal { return nil }
        let left = today.goal - today.right
        return today.streak > 0 ? "\(today.streak) günlük serini koru: bugünkü hedefine \(left) kelime kaldı."
            : "Bugün \(left) kelime bil, serin başlasın."
    }

    public struct Ring: Equatable {
        public let at: Int64
        public let text: String
    }

    /// The evenings to set ahead on an iPhone, which runs nothing when the reminder rings: the next evening the goal is
    /// still open, with the streak to keep, then a plain one for each day after (set again whenever the app is used).
    public static func plan(now: Int64, zone: TimeZone, today: LearnProgress.Today, days: Int = 7, hour: Int = HOUR) -> [Ring] {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        func date(_ millis: Int64) -> Date { Date(timeIntervalSince1970: Double(millis) / 1000) }
        var first = nextAt(now: now, zone: zone, hour: hour)
        let tonight = calendar.isDate(date(first), inSameDayAs: date(now))
        let met = today.right >= today.goal
        if tonight && met { first = nextAt(now: first, zone: zone, hour: hour) }
        let text: String
        if tonight && !met {
            text = Self.text(today)!
        } else {
            // tomorrow the streak still stands when today's goal was met, or a freeze can cover today
            let kept = met || today.freezes > 0 ? today.streak : 0
            text = Self.text(LearnProgress.Today(right: 0, goal: today.goal, streak: kept, best: today.best,
                                                 freezes: today.freezes, xp: 0))!
        }
        var rings = [Ring(at: first, text: text)]
        let plain = "Bugün \(today.goal) kelime bil, serin başlasın."
        while rings.count < days { rings.append(Ring(at: nextAt(now: rings.last!.at, zone: zone, hour: hour), text: plain)) }
        return rings
    }
}

/// What the Öğren page says about today and the last seven days. See LearnText.kt.
public enum LearnText {
    public static func today(_ t: LearnProgress.Today) -> String {
        if t.streak == 0 && t.right == 0 { return "Seri yok. Kelime sına'da günde \(t.goal) doğru yap, seri başlasın." }
        let streak = t.streak == 0 ? "Seri yok." : "Seri: \(t.streak) gün" + (t.best > t.streak ? " (en iyisi \(t.best))." : ".")
        let day = t.right >= t.goal ? "Bugünkü hedef tamam: \(t.right) / \(t.goal) doğru, \(t.xp) puan."
            : "Bugün \(t.right) / \(t.goal) doğru, \(t.xp) puan."
        let freezes = t.freezes > 0 ? " Seri koruyucu: \(t.freezes)." : ""
        return "\(streak) \(day)\(freezes)"
    }

    public static func week(_ w: LearnProgress.Week, newWords: Int) -> String {
        "Bu hafta: oyunda \(newWords) yeni kelime gördün, \(w.learned) kelime öğrendin, \(w.xp) puan topladın."
    }

    /// How many badges there are and the nearest one of each kind.
    public static func badges(_ s: Badges.Stats, kept: Set<String>) -> String {
        let have = Badges.shown(s, kept: kept).count
        let head = have == 0 ? "Rozet yok." : "Rozet: \(have) / \(Badges.ALL.count)."
        let next = Badges.next(s).map { "\($0.badge.name) (\($0.now) / \($0.badge.need)" + ($0.badge.kind == .streak ? " gün)" : ")") }
        return next.isEmpty ? "\(head) Hepsi senin." : "\(head) Sıradaki: \(next.joined(separator: ", "))."
    }

    public static func cheer(_ fresh: [Badges.Badge]) -> String {
        "Yeni rozet: " + fresh.map(\.done).joined(separator: ", ") + "!"
    }

    /// The three lines of the home screen box: the streak, what it is, and today.
    public static func box(_ t: LearnProgress.Today) -> [String] {
        ["\(t.streak)", t.streak == 0 ? "seri yok" : "günlük seri", t.right >= t.goal ? "Bugün tamam" : "Bugün \(t.right) / \(t.goal)"]
    }
}
