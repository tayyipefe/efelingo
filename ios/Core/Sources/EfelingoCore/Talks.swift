// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/Talks.kt.
import Foundation

/// One thing that was said. Times are seconds.
public final class Talk {
    public var english: String
    public var box: Box
    public let bornAt: Double
    public var goneAt: Double?
    public var version = 1             // goes up when the sentence grows
    public var turkish: String?        // "" means that there is nothing to show
    var answered = 0
    public var shownAt: Double?
    var over = false

    /// Whether its Turkish answers the English as it stands now: a line that grew on the screen still shows the
    /// Turkish of its start for a moment, and that pair would teach a wrong meaning in the lesson book.
    public var answersItsEnglish: Bool { turkish != nil && answered == version }

    public init(_ english: String, _ box: Box, _ bornAt: Double) {
        self.english = english
        self.box = box
        self.bornAt = bornAt
    }
}

extension Talk: Equatable {
    public static func == (a: Talk, b: Talk) -> Bool { a === b }
}

private let SAME: Float = 0.75
private let SETTLED: Float = 0.9
private let OWN: Float = 0.7
private let OWNS = 3
private let GROWTH = 3
private let MIN_PART = 8
private let REVIVE = 5.0      // seconds an ended talk may come back when its words are read again
private let WHOLE = Pattern(#"[.!?…]['"”’)]*$"#)

/// Turns readings of the screen into talks: waits until a text stands still, forgives a miss.
public final class TalkTracker {
    private let lock = NSLock()
    private var ownText = ""
    private var owns: [String] = []

    /// The Turkish that stands on the screen is never read back; a picture may still show the one before.
    public var own: String {
        get { lock.lock(); defer { lock.unlock() }; return ownText }
        set {
            lock.lock()
            if !newValue.isEmpty && newValue != owns.first { owns = Array(([newValue] + owns).prefix(OWNS)) }
            ownText = newValue
            lock.unlock()
        }
    }

    private final class Seen {
        var line: Line
        let since: Double
        var talk: Talk?
        var missed = 0
        var missedSince = 0.0
        init(_ line: Line, _ since: Double) { self.line = line; self.since = since }
    }

    private var seen: [Seen] = []
    /// Talks that a reread with another meaning ended a moment ago; the reading may find their words again.
    private var ended: [Talk] = []

    public init() {}

    /// Returns talks that are new or have more words than before. A slow device does not wait for a second look.
    public func feed(_ lines: [Line], _ now: Double, slow: Bool = false) -> [Talk] {
        var out: [Talk] = []
        let parts = joinTalks(lines.filter { !isOwn($0.text) }).filter { !isOwn($0.text) }
        var matched: [Seen] = []
        var fresh: [Seen] = []
        while let first = ended.first, now - (first.goneAt ?? now) > REVIVE { ended.removeFirst() }
        for part in parts {
            let found = seen.first { s in !matched.contains { $0 === s } && same(s.line.text, part.text) }
            // "I can do it." read again as "I can't do it." is another sentence, not the same one grown
            let changed = found != nil && meaningChanged(found!.line.text, part.text)
            if changed, let found {
                seen.removeAll { $0 === found }
                if let talk = found.talk {
                    if talk.goneAt == nil { talk.goneAt = now }
                    ended.append(talk)
                }
            }
            let again = !changed ? nil
                : ended.last { similarity($0.english, part.text) >= SETTLED && !meaningChanged($0.english, part.text) }
            guard let old = changed ? nil : found else {
                let new = Seen(part, now)
                if let again {             // an end mark that flickers is not a new talk each time
                    again.goneAt = nil
                    ended.removeAll { $0 === again }
                    new.talk = again
                } else if slow && WHOLE.containsMatch(in: part.text) {
                    let talk = Talk(part.text, part.box, now)
                    new.talk = talk
                    out.append(talk)
                }
                fresh.append(new)
                continue
            }
            matched.append(old)
            old.missed = 0
            let still = similarity(old.line.text, part.text) >= SETTLED && part.text.count - old.line.text.count <= 1
            let talk = old.talk
            old.line = part
            if !still { continue }
            if talk == nil {
                let new = Talk(part.text, part.box, old.since)
                old.talk = new
                out.append(new)
            } else if let talk, part.text.count - talk.english.count >= GROWTH {
                talk.english = part.text
                talk.box = part.box
                talk.version += 1
                out.append(talk)
            } else if let talk, WHOLE.containsMatch(in: part.text) && similarity(talk.english, part.text) < SETTLED {
                // another finished sentence with some of the same words: a second speaker ("Where are you going?")
                if talk.goneAt == nil { talk.goneAt = now }
                let new = Talk(part.text, part.box, now)
                old.talk = new
                out.append(new)
            }
        }
        for old in seen where !matched.contains(where: { $0 === old }) {
            if old.missed == 0 { old.missedSince = now }
            old.missed += 1
            let replaced = fresh.contains { $0.line.box.overlap(old.line.box) > 0.2 }
            if old.missed < 2 && !replaced { continue }
            seen.removeAll { $0 === old }
            // a short sentence may be read only once on a slow device
            let talk: Talk
            if let had = old.talk {
                talk = had
            } else {
                talk = Talk(old.line.text, old.line.box, old.since)
                out.append(talk)
            }
            talk.goneAt = old.missedSince
        }
        seen += fresh
        return out
    }

    public func clear(_ now: Double) {
        for old in seen { if let talk = old.talk, talk.goneAt == nil { talk.goneAt = now } }
        seen.removeAll()
        ended.removeAll()
    }

    private func isOwn(_ text: String) -> Bool {
        if looksTurkish(text) { return true }
        lock.lock()
        let list = owns
        lock.unlock()
        let squeezed = squeeze(text)
        return list.contains { own in
            let mine = squeeze(own)
            return similarity(squeezed, mine) >= OWN || (squeezed.count >= MIN_PART && mine.contains(squeezed))
        }
    }

    private func same(_ a: String, _ b: String) -> Bool {
        if similarity(a, b) >= SAME { return true }
        let one = squeeze(a)
        let two = squeeze(b)
        return min(one.count, two.count) >= MIN_PART && (two.hasPrefix(one) || one.hasPrefix(two))
    }
}

private let MARGIN = 0.25       // between two looks at the screen
private let SHORTEST = 1.0      // every Turkish stays at least this long
private let PATIENCE = 6.0      // without an answer before the next talk may go first
private let CATCH_UP = 2.0      // when the next talk waits longer, reading time is enough
private let TOO_LATE = 8.0      // after its English is gone a Turkish is only in the way
private let FORGET = 40

public func readingTime(_ text: String) -> Double { 0.8 + 0.045 * Double(text.count) }

/// Decides whose Turkish stands on the screen: as long as the English did, one after the other.
public final class Conversation {
    private let lock = NSLock()
    private var talks: [Talk] = []
    private var current: Talk?

    public init() {}

    public func add(_ talk: Talk) {
        lock.lock(); defer { lock.unlock() }
        if talks.contains(where: { $0 === talk }) { return }
        talks.append(talk)
        if talks.count > FORGET { talks.removeAll { $0.over && $0 !== current } }
    }

    public func answer(_ talk: Talk, _ turkish: String, _ version: Int) {
        lock.lock(); defer { lock.unlock() }
        if version < talk.answered { return }
        if turkish.isEmpty && talk.turkish != nil { return }
        talk.answered = version
        talk.turkish = turkish
    }

    public func clear() {
        lock.lock(); defer { lock.unlock() }
        talks.removeAll()
        current = nil
    }

    public func show(_ now: Double) -> Talk? {
        lock.lock(); defer { lock.unlock() }
        if let shown = current, isOver(shown, now) {
            shown.over = true
            current = nil
        }
        if current == nil {
            current = next(now)
            current?.shownAt = now
        }
        return current
    }

    private func following(_ talk: Talk) -> Talk? {
        talks.first { $0.bornAt > talk.bornAt && $0.turkish?.isEmpty != true }
    }

    private func next(_ now: Double) -> Talk? {
        for talk in talks {
            if talk.over || talk.shownAt != nil { continue }
            if now - (talk.goneAt ?? now) > TOO_LATE {
                talk.over = true
            } else if let turkish = talk.turkish {
                if turkish.isEmpty { talk.over = true } else { return talk }
            } else if now - talk.bornAt < PATIENCE {
                return nil   // its turn comes first
            }
        }
        return nil
    }

    private func isOver(_ talk: Talk, _ now: Double) -> Bool {
        let following = following(talk)
        let gone = talk.goneAt
        if gone == nil && following == nil { return false }
        let shown = now - (talk.shownAt ?? now)
        var end = gone ?? now
        if let following { end = min(end, max(following.bornAt, talk.bornAt)) }
        var need = max(SHORTEST, end - talk.bornAt + MARGIN)
        let reading = readingTime(talk.turkish ?? "")
        guard let waiting = next(now) else { return gone != nil && shown >= max(need, reading) }
        if now - waiting.bornAt > CATCH_UP { need = max(SHORTEST, min(need, reading)) }
        return shown >= need
    }
}
