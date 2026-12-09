// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// Swift port of local/TermProtector.kt of the Android app.
import Foundation

/// A kept term: its placeholder, its English and the Turkish put in its place.
public struct Slot: Equatable {
    public let placeholder: String
    public let english: String
    public let turkish: String
}

/// A text whose terms stand behind placeholders.
public struct Protected: Equatable {
    public let text: String
    public let slots: [Slot]
}

/// Keeps glossary terms away from the machine. A term becomes a made-up proper name ("Zarmon") before translation; the
/// machine leaves a proper name alone and puts its suffix after an apostrophe. After translation the name is found, the
/// Turkish term goes in its place and the suffix is made again for the term. A name missing from the translation makes
/// the result untrustworthy (nil).
public enum TermProtector {
    /// No word in Turkish or English, no i/I, ending in a consonant, with back vowels.
    public static let placeholders = ["Zarmon", "Velkor", "Dorvan", "Kelmar", "Tolvar", "Brandur", "Halvor", "Feldor"]

    /// Puts placeholders for the terms; a placeholder that already occurs in `text` is not used.
    public static func protect(_ text: String, _ glossary: Glossary) -> Protected {
        let matches = glossary.find(text)
        if matches.isEmpty { return Protected(text: text, slots: []) }
        var free = placeholders.filter { text.range(of: $0, options: .caseInsensitive) == nil }
        var byTerm: [String: Slot] = [:]
        let ns = text as NSString
        var output = ""
        var used: [Slot] = []
        var position = 0
        for match in matches {
            let key = match.english.lowercased()
            let slot: Slot
            if let known = byTerm[key] {
                slot = known
            } else {
                // with no name left the other terms are not kept; the machine translates them itself
                if free.isEmpty { continue }
                slot = Slot(placeholder: free.removeFirst(), english: match.english, turkish: match.turkish)
                byTerm[key] = slot
            }
            output += ns.substring(with: NSRange(location: position, length: match.start - position)) + slot.placeholder
            position = match.start + match.length
            if !used.contains(slot) { used.append(slot) }
        }
        output += ns.substring(from: position)
        return Protected(text: output, slots: used)
    }

    /// Puts the Turkish terms back; every one of `slots` must be in `output`, none of the others in `all`.
    public static func restore(_ output: String, _ slots: [Slot], all: [Slot] = [], apostrophe: Character = "'") -> String? {
        if slots.isEmpty && all.isEmpty { return output }
        for slot in all where !slots.contains(slot) && pattern(slot.placeholder).containsMatch(in: output) { return nil }
        var text = output
        for slot in slots {
            let found = pattern(slot.placeholder)
            if !found.containsMatch(in: text) { return nil }
            let before = text
            text = found.replace(before, ranged: { range, groups in
                let suffix = groups[1].isEmpty ? groups[2] : groups[1]
                let term = TurkishSuffix.attach(slot.turkish, suffix, apostrophe: apostrophe)
                return startsSentence(before, range.location) ? capitalize(term) : term
            })
        }
        return text
    }

    /// The placeholder and the suffix after it: with an apostrophe ("Zarmon'a", "Zarmon 'a") or joined ("Zarmona").
    private static func pattern(_ placeholder: String) -> Pattern {
        Pattern(#"(?<![\p{L}\p{N}])"# + placeholder + #"(?:\s?['’`´](\p{L}+)|(\p{L}+))?(?![\p{L}\p{N}])"#, ignoreCase: true)
    }

    /// The start of the text or of a sentence (only spaces, quotes, dashes or a sentence end before it).
    private static func startsSentence(_ text: String, _ index: Int) -> Bool {
        let ns = text as NSString
        var i = index - 1
        while i >= 0 {
            guard let scalar = Unicode.Scalar(ns.character(at: i)) else { return false }
            let c = Character(scalar)
            if c.isWhitespace || "\"“'‘(-–—¡¿".contains(c) {
                i -= 1
                continue
            }
            return ".!?…".contains(c)
        }
        return true
    }

    private static func capitalize(_ term: String) -> String {
        guard let first = term.first, first.isLowercase else { return term }
        return String(first).uppercased(with: TurkishSuffix.turkish) + term.dropFirst()
    }
}
