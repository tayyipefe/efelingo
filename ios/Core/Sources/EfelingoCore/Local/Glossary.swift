// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// Swift port of local/Glossary.kt and local/SpeakerNameGuard.kt of the Android app. Places in a text are UTF-16 offsets,
// as in Kotlin.
import Foundation

/// No letter or digit at `index` of `text` (or outside it): a whole word may start or end there.
func isWordEdge(_ text: NSString, _ index: Int) -> Bool {
    if index < 0 || index >= text.length { return true }
    guard let scalar = Unicode.Scalar(text.character(at: index)) else { return true }
    switch scalar.properties.generalCategory {
    case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter, .decimalNumber: return false
    default: return true
    }
}

/// Where `word` stands in `text` from `start` on; nil when it does not.
private func place(of word: String, in text: NSString, from start: Int, ignoreCase: Bool) -> NSRange? {
    guard start < text.length else { return nil }
    let options: NSString.CompareOptions = ignoreCase ? [.literal, .caseInsensitive] : [.literal]
    let found = text.range(of: word, options: options, range: NSRange(location: start, length: text.length - start))
    return found.location == NSNotFound ? nil : found
}

/// The terms the phone keeps while it translates: a game's terms become the given Turkish, its names stay as written.
/// A match ignores case, takes whole words only, and the longer term comes first.
public final class Glossary {
    /// A term found in a text: where it is (UTF-16), its English and its Turkish.
    public struct TermMatch: Equatable {
        public let start: Int
        public let length: Int
        public let english: String
        public let turkish: String
    }

    struct Term: Equatable {
        let english: String
        let turkish: String
        let exact: Bool
    }

    private let terms: [String: Term]
    /// Longest first; the search goes in this order.
    private let ordered: [Term]
    /// Words that keep their capital (lower case); given to `Sentences.normalizeCase` as names.
    public let capitalWords: Set<String>

    private init(_ terms: [String: Term]) {
        self.terms = terms
        ordered = terms.values.sorted { a, b in
            let one = a.english.utf16.count
            let two = b.english.utf16.count
            return one != two ? one > two : a.english < b.english
        }
        var words = Set<String>()
        // names kept only as written are common words too, so they do not get a capital
        for term in ordered where !term.exact && term.english.contains(where: \.isUppercase) {
            for word in term.english.components(separatedBy: " ") where word.utf16.count >= 2 { words.insert(word.lowercased()) }
        }
        capitalWords = words
    }

    public static let Empty = Glossary([:])

    /// A game pack's terms (English → Turkish) and its names, which stay as they are written.
    public static func of(_ pack: GamePack) -> Glossary {
        var terms: [String: Term] = [:]
        for key in pack.terms.keys.sorted() { add(&terms, key, pack.terms[key]!) }
        for name in pack.names { add(&terms, name, name) }
        return terms.isEmpty ? Empty : Glossary(terms)
    }

    /// The glossary with the names learned from speaker labels, kept only as written. Only names that occur in `text`
    /// are added; a term the glossary has stays as it is. Without a name to add the glossary itself comes back.
    public func keepingNames<Names: Collection>(_ names: Names, _ text: String) -> Glossary where Names.Element == String {
        let present = SpeakerNameGuard.occurring(names, text, exact: false).filter { terms[$0.lowercased()] == nil }
        if present.isEmpty { return self }
        var merged = terms
        for name in present { Self.add(&merged, name, name, exact: true) }
        return Glossary(merged)
    }

    /// The Turkish of a term; nil when it is none.
    public func turkish(_ english: String) -> String? { terms[Self.collapse(english).lowercased()]?.turkish }

    /// The terms in a text: whole words, longer terms first, no overlapping shorter one; in the order of the text.
    public func find(_ text: String) -> [TermMatch] {
        if ordered.isEmpty || text.isEmpty { return [] }
        let ns = text as NSString
        var found: [TermMatch] = []
        for term in ordered {
            var start = 0
            while let range = place(of: term.english, in: ns, from: start, ignoreCase: !term.exact) {
                let end = range.location + range.length
                if isWordEdge(ns, range.location - 1) && isWordEdge(ns, end) &&
                    !found.contains(where: { range.location < $0.start + $0.length && $0.start < end }) {
                    found.append(TermMatch(start: range.location, length: range.length, english: term.english, turkish: term.turkish))
                }
                start = range.location + 1
            }
        }
        return found.sorted { $0.start < $1.start }
    }

    private static func add(_ terms: inout [String: Term], _ english: String, _ turkish: String, exact: Bool = false) {
        let en = collapse(english)
        let tr = collapse(turkish)
        // a term without letters would match everywhere; there are few placeholders, so very long terms are left out
        if !en.contains(where: \.isLetter) || tr.isEmpty || en.utf16.count > 80 { return }
        terms[en.lowercased()] = Term(english: en, turkish: tr, exact: exact)
    }

    static func collapse(_ text: String) -> String { text.words.joined(separator: " ") }
}

/// Names learned from speaker labels ("PRICE: …") and kept untranslated inside sentences, so that "Price, get down!"
/// does not become "Fiyat, yere yat!". A name is kept where it starts with a capital and stands as a whole word.
public final class SpeakerNameGuard {
    private let lock = NSLock()
    private var kept = Set<String>()

    public init() {}

    /// The names to keep, written as a sentence would write them (label "PRICE" → "Price").
    public var protected: Set<String> {
        lock.lock()
        defer { lock.unlock() }
        return kept
    }

    /// Learns the name of a label ("CAPTAIN PRICE" → "Price").
    public func learn(_ name: String) {
        let words = Self.protectable(name)
        lock.lock()
        kept.formUnion(words)
        lock.unlock()
    }

    /// Roles and kinds: no names even in a label, not kept inside sentences ("SOLDIER:", "OLD MAN:").
    public static let NOT_NAMES: Set<String> = [
        "soldier", "soldiers", "guard", "guards", "man", "men", "woman", "women", "boy", "girl", "kid", "child",
        "radio", "pilot", "copilot", "officer", "enemy", "enemies", "narrator", "voice", "announcer", "intercom",
        "speaker", "operator", "driver", "gunner", "sniper", "medic", "civilian", "hostage", "prisoner", "militia",
        "mercenary", "merc", "terrorist", "agent", "commander", "captain", "sergeant", "sgt", "lieutenant", "lt",
        "general", "colonel", "major", "corporal", "private", "admiral", "chief", "doctor", "dr", "mr", "mrs", "ms",
        "sir", "old", "young", "little", "big", "unknown", "stranger", "someone", "everyone", "all", "both", "team",
        "squad", "leader", "hq", "command", "control", "player", "you", "the", "a", "an", "of", "and", "friendly",
        "hostile", "female", "male", "tv", "news", "reporter", "crowd", "villager", "worker", "scientist", "nurse",
        "cop", "police",
        // a coloured name read wrongly ("It: Oh, fuck.") is a pronoun or a common word, not a name
        "it", "it's", "its", "he", "she", "we", "they", "him", "her", "his", "us", "them", "me", "my", "our", "your",
        "this", "that", "these", "those", "there", "here", "what", "who", "why", "how", "when", "where", "yes", "yeah",
        "no", "not", "oh", "hey", "ok", "okay", "so", "go", "do", "is", "are", "was", "be", "in", "on", "at", "to",
        "up", "or", "if", "but", "now", "then", "well", "just", "with", "for", "from", "get", "got", "let's",
    ]

    /// The words of a label to keep: two letters or more, only letters, apostrophes and dashes, no role. An all-capitals
    /// word is expected in sentence case ("PRICE" → "Price"); a word starting in small letters is not taken.
    public static func protectable(_ name: String) -> [String] {
        name.components(separatedBy: " ").filter { !$0.isEmpty }.compactMap { word in
            guard word.filter(\.isLetter).count >= 2,
                  word.allSatisfy({ $0.isLetter || $0 == "'" || $0 == "’" || $0 == "-" }),
                  word.first?.isUppercase == true, !NOT_NAMES.contains(word.lowercased()) else { return nil }
            if word.contains(where: \.isLowercase) { return word }
            return String(word.prefix(1)) + word.dropFirst().lowercased()
        }
    }

    /// Those of `names` that stand in `text` as whole words, sorted. `exact`: only with the same capitals.
    public static func occurring<Names: Collection>(_ names: Names, _ text: String, exact: Bool) -> [String]
        where Names.Element == String {
        let ns = text as NSString
        return names.filter { name in
            var start = 0
            while let range = place(of: name, in: ns, from: start, ignoreCase: !exact) {
                if isWordEdge(ns, range.location - 1) && isWordEdge(ns, range.location + range.length) { return true }
                start = range.location + 1
            }
            return false
        }.sorted()
    }
}
