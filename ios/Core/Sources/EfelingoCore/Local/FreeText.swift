// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// Swift port of local/FreeText.kt of the Android app.
import Foundation

/// Phrases games use often, which the on-device machine translates word by word ("I've got your six" → "Altını aldım"),
/// become plain English with the same meaning before translation.
public enum GameEnglish {
    private static let plainPhrases: [(String, String)] = [
        ("friendlies", "allies"),
        ("(?:I've|I) got your six", "I've got your back"),
        ("check your six", "watch behind you"),
        ("heads up", "watch out"),
        ("took you long enough", "you're late"),
        ("we've got company", "enemies are coming"),
        ("lock and load", "get ready"),
        ("sitting ducks", "easy targets"),
        ("moving in", "going in"),
    ]
    private static let phrases: [(Pattern, String)] = plainPhrases.map { phrase, plain in
        (Pattern(#"\b"# + phrase + #"\b"#, ignoreCase: true), plain)
    }

    /// Known phrases become plain English; a capital at the start of the match stays.
    public static func plain(_ sentence: String) -> String {
        var text = sentence
        for (pattern, plain) in phrases {
            text = pattern.replace(text, transform: { groups in
                groups[0].first?.isUppercase == true ? plain.prefix(1).uppercased() + plain.dropFirst() : plain
            })
        }
        return text
    }
}

/// Safe fixes to the Turkish of the on-device machine: no space before punctuation, the source's "!", "?", "…" end is
/// kept, quotes as in the source; when the line talks with "sen", known polite orders become "sen" orders.
public enum TurkishPostEdit {
    private static let spaceBeforePunctuation = Pattern("[ \\t\u{00A0}]+(?=[,.!?;:…])")
    private static let repeatedSpaces = Pattern("[ \\t\u{00A0}]{2,}")
    private static let notLetters = Pattern(#"[^\p{L}]+"#)

    /// Fixes the translation of one sentence; `source` is the English sentence.
    public static func apply(_ source: String, _ translation: String) -> String {
        if !translation.contains(where: \.isLetter) { return translation }
        var text = quotes(source, translation)
        text = spaceBeforePunctuation.replace(text, with: "")
        text = repeatedSpaces.replace(text, with: " ").trimmed
        return ending(source, text)
    }

    /// When the source ends in an exclamation, question or ellipsis and the translation in another end, the source's goes.
    static func ending(_ source: String, _ translation: String) -> String {
        let (_, sourceEnd, sourceClosers) = splitEnd(source)
        if !isExpressive(sourceEnd) { return translation }
        let (body, end, closers) = splitEnd(translation)
        // with the end inside quotes in the source (He said "Run!") the quote may not be last in the translation
        if sourceClosers.isEmpty != closers.isEmpty { return translation }
        if end == sourceEnd || !(end.isEmpty || end == "." || isExpressive(end)) || !body.contains(where: \.isLetter) {
            return translation
        }
        return body + sourceEnd + closers
    }

    private static func isExpressive(_ end: String) -> Bool {
        !end.isEmpty && (end.contains("!") || end.contains("?") || end.contains("…") || end == "...")
    }

    /// Text = body + final punctuation (. ! ? …) + closing quotes and brackets.
    private static func splitEnd(_ text: String) -> (String, String, String) {
        var chars = Array(text)
        while let last = chars.last, last.isWhitespace { chars.removeLast() }
        var closerStart = chars.count
        while closerStart > 0 && "\"'”’)]»".contains(chars[closerStart - 1]) { closerStart -= 1 }
        var endStart = closerStart
        while endStart > 0 && ".!?…".contains(chars[endStart - 1]) { endStart -= 1 }
        return (String(chars[0..<endStart]), String(chars[endStart..<closerStart]), String(chars[closerStart...]))
    }

    /// Curly quotes in the source make curly quotes in the translation; otherwise straight ones.
    static func quotes(_ source: String, _ translation: String) -> String {
        let curlyDouble = source.contains("“") || source.contains("”")
        let curlySingle = source.contains("’") || source.contains("‘")
        var out = ""
        var previous: Character?
        for c in translation {
            let opening = previous.map { $0.isWhitespace || "([-–—".contains($0) } ?? true
            if "“”„‟".contains(c) && !curlyDouble {
                out.append("\"")
            } else if c == "\"" && curlyDouble {
                out.append(opening ? "“" : "”")
            } else if "’‘".contains(c) && !curlySingle {
                out.append("'")
            } else if c == "'" && curlySingle {
                out.append(opening ? "‘" : "’")
            } else {
                out.append(c)
            }
            previous = c
        }
        return out
    }

    private static let senWords: Set<String> = ["sen", "seni", "sana", "senin", "sende", "senden", "seninle", "senle"]
    private static let sizWords: Set<String> = ["siz", "sizi", "size", "sizin", "sizde", "sizden", "sizinle", "sizler"]
    /// Polite order → "sen" order; words that may also mean a plural or a courtesy are left out on purpose.
    private static let politeOrders: [(String, String)] = [
        ("dikkat edin", "dikkat et"), ("acele edin", "acele et"), ("ateş edin", "ateş et"), ("yardım edin", "yardım et"),
        ("takip edin", "takip et"), ("sessiz olun", "sessiz ol"), ("hazır olun", "hazır ol"), ("sakin olun", "sakin ol"),
        ("bekleyin", "bekle"), ("durun", "dur"), ("gelin", "gel"), ("koşun", "koş"), ("gidin", "git"), ("bakın", "bak"),
        ("dinleyin", "dinle"), ("saklanın", "saklan"), ("kaçın", "kaç"), ("savaşın", "savaş"), ("dövüşün", "dövüş"),
        ("durdurun", "durdur"), ("çekilin", "çekil"), ("eğilin", "eğil"), ("atlayın", "atla"), ("tutun", "tut"),
        ("bırakın", "bırak"), ("söyleyin", "söyle"), ("gösterin", "göster"), ("getirin", "getir"), ("kalkın", "kalk"),
        ("odaklanın", "odaklan"), ("yaklaşın", "yaklaş"), ("uzaklaşın", "uzaklaş"),
    ]
    private static let imperatives: [(Pattern, String)] = politeOrders.map { polite, informal in
        (Pattern(#"(?<!\p{L})"# + NSRegularExpression.escapedPattern(for: polite) + #"(?=\s*[!.,?…]|\s*$)"#, ignoreCase: true),
         informal)
    }

    /// The sentence translations of one subtitle: when any of them says "sen" (seni, sana…), the known polite orders in
    /// sentences without "siz" become "sen" orders. Nothing else is touched.
    public static func register(_ translations: [String?]) -> [String?] {
        if !translations.contains(where: { $0.map { containsWord($0, senWords) } ?? false }) { return translations }
        return translations.map { sentence in
            guard let sentence, !containsWord(sentence, sizWords) else { return sentence }
            return informal(sentence)
        }
    }

    private static func informal(_ sentence: String) -> String {
        var text = sentence
        for (pattern, informal) in imperatives {
            text = pattern.replace(text, transform: { groups in
                groups[0].first?.isUppercase == true
                    ? String(informal.prefix(1)).uppercased(with: TurkishSuffix.turkish) + informal.dropFirst()
                    : informal
            })
        }
        return text
    }

    private static func containsWord(_ text: String, _ words: Set<String>) -> Bool {
        notLetters.split(text.lowercased(with: TurkishSuffix.turkish)).contains { words.contains($0) }
    }
}
