// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// Swift port of local/PhoneEngine.kt of the Android app; on the iPhone the machine is Apple's translation.
import Foundation

/// The device's own machine used the way CouchSubs uses it: sentence by sentence, a short sentence with the one before
/// as context, game phrases made plain, terms and names kept, safe Turkish fixes after. Its answers are kept.
public final class PhoneEngine: Engine {
    public let name = "Telefon"
    private let machine: (String) throws -> String
    private let glossary: () -> Glossary
    private let speakers: SpeakerNameGuard
    private let recent: RecentLines
    private let lock = NSLock()
    /// Every word of every speaker (lower case); an all-capitals sentence keeps their capital.
    private var names = Set<String>()

    /// A sentence with fewer words than this is translated together with the sentence before.
    public static let SHORT_LINE_WORDS = 4
    /// Between the context and the short sentence.
    public static let SEPARATOR = " *** "
    private static let SEPARATOR_CORE = "***"

    public init(machine: @escaping (String) throws -> String, glossary: @escaping () -> Glossary = { Glossary.Empty },
                speakers: SpeakerNameGuard = SpeakerNameGuard(),
                clock: @escaping () -> Double = { ProcessInfo.processInfo.systemUptime }) {
        self.machine = machine
        self.glossary = glossary
        self.speakers = speakers
        recent = RecentLines(clock: clock)
    }

    /// A text is nil when the machine failed on it. A single text gets the line shown before as its context.
    public func translate(_ texts: [String]) throws -> [String?] {
        texts.map { text in try? line(text, alone: texts.count == 1) }
    }

    /// Learns a speaker's name ("OLD MAN" → "old", "man"); its names are kept inside sentences too.
    public func noteSpeaker(_ name: String) {
        let words = name.components(separatedBy: " ").filter { $0.count >= 2 }.map { $0.lowercased() }
        lock.lock()
        names.formUnion(words)
        lock.unlock()
        speakers.learn(name)
    }

    private func line(_ text: String, alone: Bool) throws -> String {
        let (speaker, body) = splitSpeaker(text)
        if let speaker { noteSpeaker(speaker) }
        // the context of a short sentence: the sentence before it, or the last one of the line shown before
        let previousLine = alone ? recent.shown(body) : nil
        let pieces = Sentences.pieces(body)
        for label in pieces.compactMap(Sentences.labelName) { noteSpeaker(label) }
        var previous = previousLine.flatMap { Sentences.split($0).last }
        var translations: [String?] = []
        for piece in pieces {
            guard piece.translate else {
                translations.append(nil)
                continue
            }
            let context = Self.isShort(piece.text) ? previous : nil
            translations.append(try sentence(piece.text, context))
            previous = piece.text
        }
        // the way of address looks at the whole line ("Sana söyledim. Bekle!")
        let final = TurkishPostEdit.register(translations)
        let joined = pieces.indices.map { final[$0] ?? pieces[$0].text }.joined()
        return speaker.map { "\($0): \(joined)" } ?? joined
    }

    /// One sentence: first with its context (when given), then alone, and without kept terms when a term got lost.
    private func sentence(_ sentence: String, _ context: String?) throws -> String {
        // names learned from speaker labels are kept inside sentences too ("Price, get down!")
        let terms = glossary().keepingNames(speakers.protected, context.map { $0 + "\n" + sentence } ?? sentence)
        lock.lock()
        let known = names.union(terms.capitalWords)
        lock.unlock()
        func prepare(_ text: String) -> String { GameEnglish.plain(Sentences.normalizeCase(text, known)) }
        let apostrophe: Character = sentence.contains("’") ? "’" : "'"
        if let context {
            let hidden = TermProtector.protect(prepare(context) + Self.SEPARATOR + prepare(sentence), terms)
            let tail = hidden.text.components(separatedBy: Self.SEPARATOR).last ?? hidden.text
            let expected = hidden.slots.filter { tail.contains($0.placeholder) }
            if let after = Self.afterSeparator(try machine(hidden.text), sentence),
               let restored = TermProtector.restore(after, expected, all: hidden.slots, apostrophe: apostrophe) {
                return TurkishPostEdit.apply(sentence, restored)
            }
        }
        let single = TermProtector.protect(prepare(sentence), terms)
        let translated = try machine(single.text)
        if single.slots.isEmpty { return TurkishPostEdit.apply(sentence, translated) }
        if let restored = TermProtector.restore(translated, single.slots, all: single.slots, apostrophe: apostrophe) {
            return TurkishPostEdit.apply(sentence, restored)
        }
        // the machine dropped a placeholder: a whole translation without the term is better than one missing a part
        return TurkishPostEdit.apply(sentence, try machine(prepare(sentence)))
    }

    public static func isShort(_ sentence: String) -> Bool {
        let words = SPACES.split(sentence).filter { $0.contains(where: \.isLetter) }.count
        return (1..<SHORT_LINE_WORDS).contains(words)
    }

    /// The part after the separator; nil when it is not there exactly once, a side has no letter, or it is too long.
    public static func afterSeparator(_ output: String, _ source: String) -> String? {
        guard let first = output.range(of: SEPARATOR_CORE) else { return nil }
        if output.range(of: SEPARATOR_CORE, range: first.upperBound..<output.endIndex) != nil { return nil }
        let before = String(output[..<first.lowerBound])
        let after = String(output[first.upperBound...]).trimmed
        // stars stuck together ("****") are unclear too
        if after.hasPrefix("*") || before.hasSuffix("*") { return nil }
        if !before.contains(where: \.isLetter) || !after.contains(where: \.isLetter) { return nil }
        if after.utf16.count > 3 * source.utf16.count + 20 { return nil }
        return after
    }
}

/// The line shown last: the context of a short line. The same line read again gets the same context (its Turkish does
/// not change on the screen); a context line shown long ago is no context.
public final class RecentLines {
    private struct Last {
        let text: String
        let context: String?
        var seen: Double
    }

    /// Seconds.
    public static let MAX_AGE = 20.0
    private let clock: () -> Double
    private let lock = NSLock()
    private var last: Last?

    public init(clock: @escaping () -> Double = { ProcessInfo.processInfo.systemUptime }) {
        self.clock = clock
    }

    /// Notes that the line is shown; gives the line shown before it (or nil).
    public func shown(_ text: String) -> String? {
        lock.lock()
        defer { lock.unlock() }
        let now = clock()
        if let previous = last, previous.text == text {
            last?.seen = now
            return previous.context
        }
        let context = last.flatMap { now - $0.seen <= Self.MAX_AGE ? $0.text : nil }
        last = Last(text: text, context: context, seen: now)
        return context
    }
}
