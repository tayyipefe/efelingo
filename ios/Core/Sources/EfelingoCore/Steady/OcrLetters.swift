// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-05
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/steady/LatinLookalikes.kt and OcrLetters.kt.
import Foundation

/// Cyrillic and Greek letters that look like Latin ones and that reading puts in a Latin letter's place.
public enum LatinLookalikes {
    private static let map: [Character: Character] = [
        "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C",
        "Т": "T", "Х": "X", "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y",
        "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N",
        "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X", "ο": "o",
    ]

    static func latin(_ text: String) -> String { String(text.map { map[$0] ?? $0 }) }

    /// A line whose letters are mostly Latin (at least four for each other one) gets the look-alikes as Latin letters.
    public static func fold(_ text: String) -> String {
        var latinLetters = 0
        var otherLetters = 0
        for c in text where c.isLetter {
            if let scalar = c.unicodeScalars.first, scalar.value < 0x250 { latinLetters += 1 } else { otherLetters += 1 }
        }
        return otherLetters > 0 && latinLetters >= 4 * otherLetters ? latin(text) : text
    }
}

/// Letter-level misreads that a translator would carry over as meaningless characters (see OcrLetters.kt).
public enum OcrLetters {
    private static let doubleV = Pattern(#"(?<![\p{L}'’])([Vv])[Vv](?=\p{L})"#)
    private static let dashedT = Pattern(#"(?<![\p{L}\p{N}])[-–]r (?=\p{Lu}{2,}(?!\p{Ll}))"#)
    private static let dashedIt = Pattern(#"(?<![\p{L}'’])I-r(?=['’][sS](?!\p{L}))"#)
    private static let nfwNew = Pattern(#"(?<![\p{L}'’])NFW(?= \p{Lu}{2,})"#)
    private static let otOf = Pattern(#"(?<=\p{Ll} )ot(?= \p{Ll})"#)
    private static let spacedContraction = Pattern(#"(?<![\p{L}'’])(?:(YOU|WE|THEY|WHO) (RE|VE|LL)|(DON|CAN|WON|ISN|AREN|DIDN|DOESN|WASN|WEREN|HAVEN|HASN|HADN|SHOULDN|WOULDN|COULDN|AIN) (T)|(IT|THAT|THERE|WHAT|LET|HE|SHE|WHO) (S)|(I) (M|LL|VE))(?![\p{L}'’])"#)
    private static let splitYo = Pattern(#"^Y (?=(?:o|up|ep|eah|['’]know|['’]all)(?!\p{L}))"#)
    /// An apostrophe that ends a word, then the line's end or a word in capitals ("hands'", "honking' You").
    private static let closingMark = Pattern(#"(?<=[\p{L}.!?])['’](?=$|\s+["“]?\p{Lu})"#)
    /// A quotation opened with an apostrophe ("'Real good."); spoken shortenings ("'em", "'cause") are none.
    private static let openingQuote = Pattern(#"(?:^|\s)['‘’](\p{L}+)"#)
    private static let droppedEndings: Set<String> = ["gon", "ol", "wit", "an", "o", "n", "fo", "lil", "tha", "th", "ya", "y", "mo"]
    private static let elisions: Set<String> = [
        "em", "cause", "cuz", "bout", "til", "till", "sup", "round", "kay", "n", "nother", "tis", "twas", "fore", "ere", "ey", "ay",
    ]

    /// The line with its letter misreads repaired.
    public static func repair(_ line: String) -> String {
        var text = repairCaps(line)
        if text.hasPrefix("Y ") { text = splitYo.replace(text, with: "Y") }
        if text.contains("'") || text.contains("’") { text = exclamations(text) }
        return text
    }

    /// Only the mixed-up letters ("VV", "-r HE", "I-r's", "NFW", "YOU RE", "site ot grace"): safe for any text.
    public static func repairCaps(_ line: String) -> String {
        var text = line
        if text.contains("V") || text.contains("v") { text = doubleV.replace(text) { $0[1] == "V" ? "W" : "w" } }
        if text.contains("-r ") || text.contains("–r ") { text = dashedT.replace(text, with: "T") }
        if text.contains("I-r") { text = dashedIt.replace(text, with: "IT") }
        if text.contains("NFW") { text = nfwNew.replace(text, with: "NEW") }
        if text.contains(" ot ") { text = otOf.replace(text, with: "of") }
        if text.contains(" ") {
            text = spacedContraction.replace(text) { groups in
                guard let g = stride(from: 1, to: groups.count, by: 2).first(where: { !groups[$0].isEmpty }) else { return groups[0] }
                return "\(groups[g])'\(groups[g + 1])"
            }
        }
        return text
    }

    private static func isLetter(_ unit: unichar) -> Bool {
        guard let scalar = Unicode.Scalar(unit) else { return false }
        return CharacterSet.letters.contains(scalar)
    }

    private static func isUpper(_ unit: unichar) -> Bool {
        guard let scalar = Unicode.Scalar(unit) else { return false }
        return CharacterSet.uppercaseLetters.contains(scalar)
    }

    private static func exclamations(_ line: String) -> String {
        // an opened quotation may be what the last apostrophe closes
        if openingQuote.findAll(line).contains(where: { !elisions.contains($0[1].lowercased()) }) { return line }
        let units = Array(line.utf16)
        let apostrophe = unichar(39), curly = unichar(0x2019)
        return closingMark.replace(line) { range, groups in
            let index = range.location
            let last = units[index - 1]
            if last == 46 || last == 33 || last == 63 { return "" }      // . ! ?
            var start = index
            while start > 0 && isLetter(units[start - 1]) { start -= 1 }
            let word = String(decoding: units[start..<index], as: UTF16.self).lowercased()
            // an apostrophe after a contraction ("can't'") goes
            if start > 0 && (units[start - 1] == apostrophe || units[start - 1] == curly) { return "" }
            if word.hasSuffix("in") || droppedEndings.contains(word) { return groups[0] }
            let speaker = start == 0 && start < index && isUpper(units[start]) && range.location + range.length < units.count
            return speaker ? ":" : "!"
        }
    }
}
