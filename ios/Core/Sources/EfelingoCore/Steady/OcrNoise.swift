// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/steady/OcrNoise.kt.
import Foundation

/// Whether a line ends with a full stop, "!", "?" or "…" (closing quotes and brackets do not count).
func endsSentence(_ raw: String) -> Bool {
    var chars = Array(raw.trimmed)
    while let last = chars.last, "\"'”’»)]".contains(last) { chars.removeLast() }
    guard let last = chars.last else { return false }
    return ".!?…".contains(last)
}

/// Pieces of reading that are junk: symbols inside words, letters and digits woven together, marks of a speaker.
public enum OcrNoise {
    private static let SYMBOLS = Set("$@#%^*_=|\\~<>{}¢£¥§©®°±µ¶¤")
    private static let leadingNumber = Pattern(#"^[0-9]+(?:m|km|ft|yd)?[.?!:;]?$"#)
    private static let usual = Pattern(
        #"^(?:[A-Za-z]{1,4}[0-9]{1,4}|[0-9]+(?:st|nd|rd|th|s|k|K|m|km|kg|cm|mm|p|x|fps|hp|HP|XP|xp|v|V|D|d)|[xX][0-9]{1,3}|[0-9]+[.,][0-9]+[A-Za-z]{0,3}|[0-9]{1,2}[:.][0-9]{2}(?:am|pm|AM|PM)?)$"#)

    public static func clean(_ line: String) -> String {
        var kept: [String] = []
        let tokens = line.words
        for (index, token) in tokens.enumerated() {
            let (lead, core, trail) = parts(token)
            // "'II" at the start of speech is "I'll"
            if trail.isEmpty && isMisreadIll(lead, core) && index + 1 < tokens.count &&
                tokens[index + 1].first(where: \.isLetter)?.isLowercase == true &&
                (kept.isEmpty || ":.?!…".contains(kept[kept.count - 1].last!)) {
                kept.append(String(lead.dropLast()) + "I'll")
                continue
            }
            // a lone "l" or "|" is mostly a misread "I"; without a small word after it and without ?/! it may be the
            // subtitle box's edge
            if let pronoun = misreadI(core) {
                let next: Character = index + 1 < tokens.count ? (tokens[index + 1].first(where: \.isLetter) ?? "\u{0}") : "\u{0}"
                let endsQuestionOrExclamation = trail.contains { $0 == "?" || $0 == "!" }
                if pronoun != "I" || next.isLowercase || endsQuestionOrExclamation { kept.append(lead + pronoun + trail) }
                continue
            }
            // only marks like "?!", ".", ",": invented at the line's start or after a finished sentence; one that fell
            // off a word is stuck back to it ("going ?!")
            if core.isEmpty && isStrayPunctuation(token) {
                if let last = kept.last, !".?!…,;:".contains(last.last!) { kept[kept.count - 1] = last + token }
                continue
            }
            // only symbols ("_", "~", "="): the lost letters of a coloured word on a light ground
            if isSymbolOnly(core) {
                if !trail.isEmpty && !kept.isEmpty { kept[kept.count - 1] += trail }
                continue
            }
            if let fixed = cleanCore(core) {
                kept.append(lead + fixed + trail)
            } else if !trail.isEmpty && !kept.isEmpty {
                // the marks after thrown-away junk belong to the sentence ("ou$3e," keeps the comma)
                kept[kept.count - 1] += trail
            }
        }
        // the number of a gauge next to the subtitle sticks to the line's start ("9? We'll lose", "23m CESARE: Here!")
        if kept.count >= 3 && leadingNumber.matchesWhole(kept[0]) && kept[1].first!.isUppercase { kept.removeFirst() }
        return withoutLeadingMark(kept.joined(separator: " "))
    }

    /// Upright strokes that a speaker's mark is read as ("II", "ll", "|", "1", "!").
    private static let STROKES = Set("Il|1i!¦")
    /// Marks stuck to the reading of a speaker's mark (";I..", ".1", "I'll").
    private static let MARK_PUNCTUATION = Set(".,;:'’`")
    private static let BULLETS = Set("•·●○◦▪■□►▶◆◇")
    /// Dash, underscore and double quote stuck to the mark (".1-", "1_•", "lil.--", "Ill..\"").
    private static let MARK_JUNK = Set("-_\"“”–—")
    /// A single small letter that is the reading of an icon; letters that are words ("a", "o", "y", "u", "i", "l") are not.
    private static let GLYPH_LETTERS = Set("bcdefghjkmnpqrstvwxz")

    /// A speaker's mark at the line's start, read as text, goes ("II Let's go." → "Let's go."); see OcrNoise.kt.
    public static func withoutLeadingMark(_ line: String) -> String {
        let tokens = line.words
        // an opening bracket stuck to the speaker's name ("[Billy: Holy shit.")
        if tokens.count > 1 && isBracketedLabel(tokens[0]) {
            return ([String(tokens[0].dropFirst())] + tokens.dropFirst()).joined(separator: " ")
        }
        var marks = tokens.count >= 3 && tokens[0] == "I" && tokens[1] == "I" ? 2 : 0
        var digit = false
        while marks < 4 && marks < tokens.count - 1 {
            guard let kind = leadingMark(tokens[marks]) ?? nameMark(tokens, marks) else { break }
            digit = digit || kind
            marks += 1
        }
        if marks == 0 { return line }
        // "Yr. Y o, what's up": the "Y" after a name's crumb starts a word that goes on in small letters ("Yo")
        if marks > 1 && tokens[marks - 1] == "Y" && tokens[marks].first(where: \.isLetter)?.isLowercase == true { marks -= 1 }
        let rest = Array(tokens[marks...])
        let first = rest[0]
        guard let letter = first.first(where: \.isLetter) else { return line }
        if !letter.isUppercase || first.drop(while: { "\"'“‘([¿¡".contains($0) }).first != letter { return line }
        let speaker = first.hasSuffix(":")
        if !speaker && !first.contains(where: \.isLowercase) && first.filter(\.isLetter).count > 1 { return line }
        if rest.count > 1 && !speaker && !rest.dropFirst().contains(where: { $0.first(where: \.isLetter)?.isLowercase == true }) {
            return line
        }
        if digit && !endsSentence(line) { return line }
        return rest.joined(separator: " ")
    }

    /// Whether the piece is the reading of a speaker's mark: not nil; true for a digit or a circle ("0", "O", "1").
    private static func leadingMark(_ token: String) -> Bool? {
        if token.allSatisfy({ BULLETS.contains($0) }) { return false }
        if token == "0" || token == "O" { return true }
        if token.count == 1 && GLYPH_LETTERS.contains(token.first!) { return false }
        let strokes = token.filter { !MARK_PUNCTUATION.contains($0) && !BULLETS.contains($0) && !MARK_JUNK.contains($0) }
        if strokes.isEmpty || strokes.count > 3 || !strokes.allSatisfy({ STROKES.contains($0) }) { return nil }
        // a lone "I" is the pronoun; with a mark before it (";I..") it is a mark. A quoted "I" and a stuttered "I-I" stay.
        if strokes == "I" && (token.first == "I" || token.first == "\"" || token.first == "“") { return nil }
        if isStutter(token) { return nil }
        // a "1" with a dash, underscore, quote or bullet stuck to it is a mark, not a number: no sentence end is needed
        let junk = token.contains { BULLETS.contains($0) || MARK_JUNK.contains($0) }
        return !junk && strokes.allSatisfy { $0 == "1" }
    }

    /// A pronoun stuttered with dashes ("I-I", "I-I-I,"); "II-I" is a mark.
    private static func isStutter(_ token: String) -> Bool {
        var core = Array(token)
        while let last = core.last, ".,;:!?".contains(last) { core.removeLast() }
        if core.count < 3 || core.count % 2 == 0 { return false }
        return core.enumerated().allSatisfy { i, c in i % 2 == 0 ? c == "I" : (c == "-" || c == "–" || c == "—") }
    }

    /// A crumb at the line's start that is a mark by itself (a lone bracket, "h:", "N'", "(III", "Y", a dash after a mark).
    private static func isLooseMark(_ token: String, _ afterMark: Bool) -> Bool {
        if ["(", "[", ")", "]", "'", "’"].contains(token) { return true }
        if afterMark && !token.isEmpty && token.allSatisfy({ $0 == "-" || $0 == "–" || $0 == "—" }) { return true }
        if isNameRemnant(token, afterMark) { return true }
        let chars = Array(token)
        if (3...4).contains(chars.count) && chars[0] == "(" && chars.dropFirst().allSatisfy({ STROKES.contains($0) }) { return true }
        if chars.count == 2 && GLYPH_LETTERS.contains(chars[0].lower) && (chars[1] == "'" || chars[1] == "’") { return true }
        if chars.count < 2 || !GLYPH_LETTERS.contains(chars[0]) { return false }
        return chars.dropFirst().allSatisfy { ".,;:'’".contains($0) }
    }

    /// A one-word name that starts with a capital and ends with a colon ("Lucia:", "Bae-Luxe:").
    private static func isBareLabel(_ token: String) -> Bool {
        let chars = Array(token)
        if chars.count < 3 || chars.last != ":" || !chars[0].isUppercase { return false }
        let body = chars[1..<(chars.count - 1)]
        return body.allSatisfy { $0.isLetter || "'’.-".contains($0) } && body.contains { $0.isLowercase }
    }

    /// A speaker's name with an opening bracket stuck to it ("[Billy:", "(Lucia:").
    private static func isBracketedLabel(_ token: String) -> Bool {
        token.count >= 4 && (token.first == "[" || token.first == "(") && isBareLabel(String(token.dropFirst()))
    }

    /// A coloured speaker's name read as "Y", "Y.", "(Y.", "yr", "Yr."; a small "y" only after another mark.
    private static func isNameRemnant(_ token: String, _ afterMark: Bool) -> Bool {
        var core = Substring(token)
        while core.first == "(" { core = core.dropFirst() }
        while let last = core.last, ".,;:'’".contains(last) { core = core.dropLast() }
        return core == "Y" || core == "Yr" || core == "yr" || (afterMark && token == "y")
    }

    /// A coloured speaker's name read as "I", "I.", "I:", "I.-", "I,": a mark before a capital that is not the pronoun "I".
    private static func nameMark(_ tokens: [String], _ index: Int) -> Bool? {
        let token = tokens[index]
        if isLooseMark(token, index > 0) { return false }
        let chars = Array(token)
        // a single capital icon letter before the speaker's name ("J Lucia: All that,")
        if chars.count == 1 && chars[0].isUppercase && GLYPH_LETTERS.contains(chars[0].lower) &&
            index + 1 < tokens.count && isBareLabel(tokens[index + 1]) { return false }
        // a coloured name read as "It:" before a capital ("It: Oh, fuck.")
        if token == "It:" || token == "lt:" {
            guard index + 1 < tokens.count, let first = tokens[index + 1].drop(while: { "\"'“‘".contains($0) }).first else {
                return nil
            }
            return first.isLetter && first.isUppercase ? false : nil
        }
        if chars.first != "I" || !chars.dropFirst().allSatisfy({ ".,;:-–—".contains($0) }) { return nil }
        var next = index + 1
        while next < tokens.count && (leadingMark(tokens[next]) != nil || isLooseMark(tokens[next], true)) { next += 1 }
        if next >= tokens.count { return nil }
        if token == "I," && next == index + 1 { return nil }
        let word = tokens[next]
        if word == "I" || ["I'", "I’", "I-", "I–", "I—"].contains(where: { word.hasPrefix($0) }) { return nil }
        guard let letter = word.drop(while: { "\"'“‘".contains($0) }).first else { return nil }
        return letter.isLetter && letter.isUppercase ? false : nil
    }

    private static func isCleanWord(_ core: String, _ letters: String) -> Bool {
        cleanCore(core) == core && normalCase(core) && !core.contains(where: { "[]()".contains($0) }) && !vowelless(letters)
    }

    /// How much a reading looks like words; picks the better of two readings of one picture.
    public static func score(_ text: String) -> Int {
        var score = 0
        for token in text.words {
            let core = parts(token).core
            let letters = core.filter(\.isLetter)
            if letters.isEmpty { continue }
            score += isCleanWord(core, letters) ? letters.count : -2 * letters.count
        }
        return score
    }

    /// Whether the reading looks like junk: more than a sixth of its letters are in broken words.
    public static func looksGarbled(_ text: String) -> Bool {
        var good = 0
        var bad = 0
        for token in text.words {
            let core = parts(token).core
            let letters = core.filter(\.isLetter)
            if letters.isEmpty { continue }
            if isCleanWord(core, letters) { good += letters.count } else { bad += letters.count }
        }
        return bad * 6 > good + bad
    }

    /// A reading broken by an unclosed bracket ("One [Ikan Ipufl"): reading turns the Turkish "Ç" into "[" or "(".
    public static func looksBracketGarbled(_ text: String) -> Bool {
        let trimmed = text.trimmed
        var good = 0
        var bad = 0
        var bracketed = false
        for token in trimmed.words {
            let core = parts(token).core
            let letters = core.filter(\.isLetter)
            if letters.isEmpty { continue }
            let chars = Array(token)
            var open = false
            if chars.count > 1 && (chars[0] == "[" || chars[0] == "(") && chars[1].isLetter && chars[1].isUppercase {
                let closing: Character = chars[0] == "[" ? "]" : ")"
                open = !trimmed.contains(closing)
            }
            if open { bracketed = true }
            if !open && isCleanWord(core, letters) { good += letters.count } else { bad += letters.count }
        }
        return bracketed && bad * 6 > good + bad
    }

    /// Only symbols: no letter and no digit, at least one of SYMBOLS.
    private static func isSymbolOnly(_ core: String) -> Bool {
        !core.isEmpty && !core.contains(where: \.isLetterOrDigit) && core.contains(where: { SYMBOLS.contains($0) })
    }

    /// Whether the line is a crumb of reading, not speech ("one ready.", "ar."); short speech with a capital is none.
    public static func isCrumb(_ text: String) -> Bool {
        let trimmed = text.trimmed
        if trimmed.isEmpty { return true }
        if looksGarbled(trimmed) { return true }
        let words = trimmed.words.filter { $0.contains(where: \.isLetter) }
        if words.count > 3 { return false }
        if let first = trimmed.first(where: \.isLetterOrDigit), !(first.isLetter && first.isUppercase) { return true }
        return !words.contains { word in
            let letters = word.filter(\.isLetter).lowercased()
            return letters.count >= 2 && letters.contains { VOWELS.contains($0) }
        }
    }

    /// The word cannot be English: no vowels, two letters that never stand together, or letters mixed with junk.
    public static func isNonWord(_ word: String) -> Bool {
        let core = parts(word).core
        let letters = core.filter(\.isLetter)
        if letters.count < 2 { return false }
        if cleanCore(core) != core || vowelless(letters) { return true }
        let lower = Array(letters.lowercased())
        return zip(lower, lower.dropFirst()).contains { impossiblePairs.contains("\($0)\($1)") }
    }

    /// Letter pairs that do not stand together in English words.
    private static let impossiblePairs: Set<String> = [
        "bx", "cj", "cv", "cx", "dx", "fq", "fx", "gq", "gx", "hx", "jc", "jf", "jg", "jq", "js", "jv", "jw", "jx", "jz",
        "kq", "kx", "mx", "px", "pz", "qb", "qc", "qd", "qf", "qg", "qh", "qj", "qk", "ql", "qm", "qn", "qp", "qr", "qs",
        "qt", "qv", "qw", "qx", "qy", "qz", "sx", "vb", "vf", "vh", "vj", "vm", "vp", "vq", "vw", "vx", "wx", "xj", "xx",
        "zj", "zq", "zx",
    ]

    private static let VOWELS = Set("aeiouyäöüıàáâèéêìíîòóôùúû")

    /// Three letters or more without a vowel that are not an abbreviation in capitals ("Gtt", "rnnk").
    private static func vowelless(_ letters: String) -> Bool {
        let lower = letters.lowercased()
        return letters.count >= 3 && !letters.allSatisfy(\.isUppercase) && !lower.contains(where: { VOWELS.contains($0) }) &&
            !interjections.contains(collapsed(lower))
    }

    /// Real interjections without vowels ("Hmm", "Shh", "Brr", "Grr", "Psst", "Pfft", "Mmm", "Zzz", "Tsk").
    private static let interjections: Set<String> = ["hm", "m", "sh", "br", "gr", "pst", "pft", "tsk", "hrm", "z", "pht"]

    static func collapsed(_ text: String) -> String {
        var result = ""
        for character in text where result.last != character { result.append(character) }
        return result
    }

    private static func normalCase(_ core: String) -> Bool {
        let letters = Array(core.filter(\.isLetter))
        if letters.allSatisfy(\.isUppercase) || letters.dropFirst().allSatisfy(\.isLowercase) { return true }
        return letters.dropFirst().filter(\.isUppercase).count == 1 && letters.filter(\.isLowercase).count >= 2
    }

    /// "'II", "'ll", "'Il": reading lost the "I" of "I'll" and made "II" of the rest.
    private static func isMisreadIll(_ lead: String, _ core: String) -> Bool {
        guard let last = lead.last, last == "'" || last == "’" else { return false }
        return (2...3).contains(core.count) && core.allSatisfy { $0 == "I" || $0 == "l" || $0 == "|" }
    }

    /// "l", "|", "l'm", "|'ll" → "I", "I'm", "I'll" (nil: no such reading).
    private static func misreadI(_ core: String) -> String? {
        let chars = Array(core)
        guard let first = chars.first, first == "l" || first == "|" else { return nil }
        if chars.count == 1 { return "I" }
        if (chars[1] != "'" && chars[1] != "’") || !["m", "ll", "ve", "d"].contains(String(chars[2...])) { return nil }
        return "I" + String(chars[1...])
    }

    /// Only "? ! . , ; :"; three dots ("...") are real punctuation.
    private static func isStrayPunctuation(_ token: String) -> Bool {
        !token.isEmpty && token.allSatisfy({ "?!.,;:".contains($0) }) && !(token.count >= 2 && token.allSatisfy { $0 == "." })
    }

    /// The word itself; nil when it is junk entirely.
    private static func cleanCore(_ core: String) -> String? {
        let letters = core.filter(\.isLetter).count
        let digits = core.filter(\.isDecimalDigit).count
        let hasSymbol = core.contains { SYMBOLS.contains($0) }
        if letters == 0 { return core }
        if !hasSymbol && digits == 0 { return core }
        if !hasSymbol && isUsualMix(core) { return core }
        // junk stuck to a real word: at least three letters at the front stay ("waters2aljd" → "waters")
        let prefix = core.prefix { $0.isLetter || $0 == "'" || $0 == "’" || $0 == "-" }
        return prefix.filter(\.isLetter).count >= 3 ? String(prefix) : nil
    }

    private static func isUsualMix(_ core: String) -> Bool {
        core.split(separator: "-", omittingEmptySubsequences: false).allSatisfy { part in
            !part.contains(where: \.isDecimalDigit) || usual.matchesWhole(String(part))
        }
    }

    /// Punctuation or a symbol as .NET's char.IsPunctuation / char.IsSymbol see it.
    private static func isEdge(_ c: Character) -> Bool {
        if SYMBOLS.contains(c) { return false }
        if "\"'“”‘’«»()[]".contains(c) { return true }
        guard let scalar = c.unicodeScalars.first else { return false }
        switch scalar.properties.generalCategory {
        case .connectorPunctuation, .dashPunctuation, .openPunctuation, .closePunctuation, .initialPunctuation,
             .finalPunctuation, .otherPunctuation, .mathSymbol, .currencySymbol, .modifierSymbol, .otherSymbol:
            return true
        default:
            return false
        }
    }

    /// The marks before the word, the word, the marks after it.
    private static func parts(_ token: String) -> (lead: String, core: String, trail: String) {
        let chars = Array(token)
        var start = 0
        var end = chars.count
        while start < end && isEdge(chars[start]) { start += 1 }
        while end > start && isEdge(chars[end - 1]) { end -= 1 }
        return (String(chars[..<start]), String(chars[start..<end]), String(chars[end...]))
    }
}
