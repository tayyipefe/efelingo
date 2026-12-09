// SPDX-License-Identifier: AGPL-3.0-only
import Foundation

/// A regular expression used the way the Android app uses Kotlin's Regex (NSRegularExpression works on UTF-16).
public struct Pattern {
    let regex: NSRegularExpression

    public init(_ pattern: String, dotAll: Bool = false, ignoreCase: Bool = false, multiline: Bool = false) {
        var options: NSRegularExpression.Options = []
        if dotAll { options.insert(.dotMatchesLineSeparators) }
        if ignoreCase { options.insert(.caseInsensitive) }
        if multiline { options.insert(.anchorsMatchLines) }
        // the patterns are fixed in the code: a wrong one is a programming error
        regex = try! NSRegularExpression(pattern: pattern, options: options)
    }

    private func whole(_ text: String) -> NSRange { NSRange(location: 0, length: (text as NSString).length) }

    /// Kotlin containsMatchIn.
    public func containsMatch(in text: String) -> Bool {
        regex.firstMatch(in: text, range: whole(text)) != nil
    }

    /// The groups of the first match (0 is the whole match); a group that took no part is "". nil without a match.
    public func find(_ text: String) -> [String]? {
        guard let match = regex.firstMatch(in: text, range: whole(text)) else { return nil }
        return Self.groups(match, text)
    }

    /// Every match with its groups.
    public func findAll(_ text: String) -> [[String]] {
        regex.matches(in: text, range: whole(text)).map { Self.groups($0, text) }
    }

    /// Kotlin matches(): the whole text.
    public func matchesWhole(_ text: String) -> Bool {
        guard let match = regex.firstMatch(in: text, options: [.anchored], range: whole(text)) else { return false }
        return match.range.length == (text as NSString).length
    }

    /// Kotlin replace with a template ($1 is a group).
    public func replace(_ text: String, with template: String) -> String {
        regex.stringByReplacingMatches(in: text, range: whole(text), withTemplate: template)
    }

    /// Replaces every match with what [transform] makes of its groups.
    public func replace(_ text: String, transform: ([String]) -> String) -> String {
        let ns = text as NSString
        var out = ""
        var at = 0
        for match in regex.matches(in: text, range: whole(text)) {
            out += ns.substring(with: NSRange(location: at, length: match.range.location - at))
            out += transform(Self.groups(match, text))
            at = match.range.location + match.range.length
        }
        out += ns.substring(from: at)
        return out
    }

    /// Replaces every match with what [transform] makes of its place (UTF-16) and its groups.
    public func replace(_ text: String, ranged transform: (NSRange, [String]) -> String) -> String {
        let ns = text as NSString
        var out = ""
        var at = 0
        for match in regex.matches(in: text, range: whole(text)) {
            out += ns.substring(with: NSRange(location: at, length: match.range.location - at))
            out += transform(match.range, Self.groups(match, text))
            at = match.range.location + match.range.length
        }
        out += ns.substring(from: at)
        return out
    }

    /// Kotlin split(regex): every piece, empty ones too.
    public func split(_ text: String) -> [String] {
        let ns = text as NSString
        var pieces: [String] = []
        var at = 0
        for match in regex.matches(in: text, range: whole(text)) where match.range.length > 0 {
            pieces.append(ns.substring(with: NSRange(location: at, length: match.range.location - at)))
            at = match.range.location + match.range.length
        }
        pieces.append(ns.substring(from: at))
        return pieces
    }

    public func count(in text: String) -> Int {
        regex.numberOfMatches(in: text, range: whole(text))
    }

    /// Where every match lies (UTF-16, like Kotlin's ranges).
    public func ranges(in text: String) -> [NSRange] {
        regex.matches(in: text, range: whole(text)).map(\.range)
    }

    private static func groups(_ match: NSTextCheckingResult, _ text: String) -> [String] {
        let ns = text as NSString
        return (0..<match.numberOfRanges).map { index in
            let range = match.range(at: index)
            return range.location == NSNotFound ? "" : ns.substring(with: range)
        }
    }
}

extension Character {
    var isAsciiLower: Bool { asciiValue.map { $0 >= 97 && $0 <= 122 } ?? false }
    var isAsciiUpper: Bool { asciiValue.map { $0 >= 65 && $0 <= 90 } ?? false }
    var isAsciiDigit: Bool { asciiValue.map { $0 >= 48 && $0 <= 57 } ?? false }
    var isAsciiLetter: Bool { isAsciiLower || isAsciiUpper }
    /// Kotlin isDigit: a Unicode decimal digit.
    var isDecimalDigit: Bool { unicodeScalars.count == 1 && unicodeScalars.first!.properties.numericType == .decimal }
    var isLetterOrDigit: Bool { isLetter || isDecimalDigit }
    /// Kotlin lowercaseChar().
    var lower: Character { lowercased().first ?? self }
}

extension String {
    /// Kotlin trim(): whitespace at both ends.
    var trimmed: String { trimmingCharacters(in: .whitespacesAndNewlines) }
}

extension StringProtocol {
    /// Kotlin trim { predicate }: drops the matching characters at both ends.
    func trimming(where drop: (Character) -> Bool) -> String {
        guard let start = firstIndex(where: { !drop($0) }), let end = lastIndex(where: { !drop($0) }) else { return "" }
        return String(self[start...end])
    }

    /// Kotlin split(Regex("\\s+")).filter { it.isNotEmpty() }.
    var words: [String] {
        // The type annotation picks Collection.split; Sequence.split would also match and the call is ambiguous.
        let parts: [SubSequence] = split(whereSeparator: { $0.isWhitespace })
        return parts.map { String($0) }
    }
}
