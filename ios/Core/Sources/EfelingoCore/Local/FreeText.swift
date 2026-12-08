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
/// kept, quotes as in the source; an order the machine gave as an infinitive ("Beklemek!") becomes an order again;
/// when the line talks with "sen", known polite orders become "sen" orders.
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
        text = orders(source, text)
        return ending(source, text)
    }

    /// Who an English sentence tells to do something: nobody, "you" ("Wait!") or "us" ("Let's go!").
    enum Order { case nobody, you, us }

    /// Verbs an English order starts with in games.
    private static let orderVerbs: Set<String> = [
        "go", "come", "run", "wait", "stop", "look", "listen", "watch", "get", "take", "give", "bring", "hold", "keep",
        "follow", "move", "help", "stay", "find", "use", "open", "close", "shut", "press", "push", "pull", "hurry",
        "climb", "jump", "fight", "kill", "attack", "defend", "protect", "leave", "let", "tell", "say", "try", "grab",
        "hide", "duck", "shoot", "fire", "check", "see", "show", "make", "do", "put", "turn", "sit", "stand", "rest",
        "eat", "drink", "think", "remember", "forget", "trust", "believe", "catch", "throw", "cut", "break", "save",
        "search", "explore", "collect", "talk", "speak", "call", "ask", "answer", "be", "calm", "relax", "breathe",
        "focus", "mind", "pick", "drop", "lead", "return", "head", "meet", "destroy", "escape", "retreat", "charge",
        "cover", "aim", "reload", "wake", "sleep", "finish", "start", "begin", "continue", "hang", "clear", "step",
        "back", "carry", "lift", "release", "enter", "exit", "kneel", "swim", "dive", "fly", "land", "ride", "drive",
        "read", "write", "play", "pay", "buy", "sell", "choose", "prepare", "feed", "burn", "dig", "build", "fix",
        "repair", "heal", "survive", "hit", "strike", "block", "dodge", "roll", "sprint", "crouch", "sneak", "quit",
        "end", "forgive", "have", "learn", "fall", "knock", "light", "load", "mark", "send", "set", "sing", "spread",
        "stick", "kick", "lock", "unlock",
    ]
    /// Said before an order ("Please wait", "Hey, run"); passed over.
    private static let beforeOrder: Set<String> = [
        "please", "just", "now", "quick", "quickly", "hey", "oh", "okay", "ok", "so", "then", "and", "alright", "well",
        "guys", "everyone", "everybody", "kid", "boy",
    ]
    /// A short line starting with these says who does something or what something is: no order.
    private static let notOrder: Set<String> = [
        "i", "you", "he", "she", "it", "we", "they", "the", "a", "an", "my", "your", "his", "her", "its", "our", "their",
        "this", "that", "these", "those", "to", "there", "here", "what", "who", "why", "how", "when", "where", "is",
        "are", "was", "were", "not", "no", "yes", "i'm", "you're", "we're", "they're", "he's", "she's", "it's", "that's",
        "there's", "i'll", "you'll", "we'll", "they'll", "i've", "you've", "we've", "all", "some", "any", "every", "one",
    ]
    private static let letsAnywhere = Pattern(#"(?<![\p{L}])let(?:'s| us)(?![\p{L}])"#)
    private static let sentenceEnd = Pattern("[.!?…]")
    private static let edges = Pattern(#"^[^\p{L}]+|[^\p{L}]+$"#)
    private static let gaps = Pattern(#"\s+"#)

    /// Is `source` an order, and to whom.
    static func order(_ source: String) -> Order {
        let plain = source.replacingOccurrences(of: "’", with: "'").trimmed
        let raw = gaps.split(plain).filter { !$0.isEmpty }
        let words = raw.map { edges.replace($0, with: "") }
        var i = 0
        // a called name ("Cal, wait") and words said before the order ("Please wait") are passed over
        while i < words.count - 1 {
            let word = words[i]
            let lower = word.lowercased()
            var token = Substring(raw[i])
            while let last = token.last, "\"'”)".contains(last) { token.removeLast() }
            let called = token.hasSuffix(",") &&
                (word.first?.isUppercase ?? false) && !orderVerbs.contains(lower) && !notOrder.contains(lower)
            if beforeOrder.contains(lower) || called { i += 1 } else { break }
        }
        guard i < words.count else { return .nobody }
        let first = words[i].lowercased()
        let next = i + 1 < words.count ? words[i + 1].lowercased() : nil
        if first == "let's" || (first == "let" && next == "us") { return .us }
        let you = first == "don't" || first == "dont" || first == "never" || (first == "do" && next == "not") ||
            orderVerbs.contains(first) ||
            // a short prompt with no end mark: "Meditate", "Hold to skip"
            (words.count <= 4 && !sentenceEnd.containsMatch(in: source) && !notOrder.contains(first) &&
                !first.hasSuffix("ing") && !first.isEmpty && first.allSatisfy(\.isLetter))
        if !you { return .nobody }
        return letsAnywhere.containsMatch(in: plain.lowercased()) ? .us : .you
    }

    /// An infinitive at the end of a part of the sentence: before punctuation or at the very end.
    private static let infinitive = Pattern(#"(?<![\p{L}])(\p{L}+?)(m[ae]k)(?=\s*(?:[,.!?;:…"'”’)»]|$))"#, ignoreCase: true)
    /// Words ending like an infinitive that are things.
    private static let things: Set<String> = ["ekmek", "emek", "parmak", "ırmak", "çakmak", "kaymak", "tokmak", "damak", "yamak"]
    private static let vowels: Set<Character> = ["a", "ı", "o", "u", "e", "i", "ö", "ü", "â", "î", "û"]
    private static let backVowels: Set<Character> = ["a", "ı", "o", "u", "â", "û"]

    /// In an order, the infinitives ending a part become the order: "Beklemek!" → "Bekle!", with "let's" "Bekleyelim!".
    static func orders(_ source: String, _ translation: String) -> String {
        let who = order(source)
        if who == .nobody { return translation }
        return infinitive.replace(translation, transform: { groups in
            if things.contains(groups[0].lowercased(with: TurkishSuffix.turkish)) { return groups[0] }
            return who == .you ? groups[1] : us(groups[1])
        })
    }

    /// "Let us" of a verb stem: "git" → "gidelim", "yap" → "yapalım", "bekle" → "bekleyelim".
    private static func us(_ stem: String) -> String {
        let lower = stem.lowercased(with: TurkishSuffix.turkish)
        var base = stem
        // these few stems soften their last t before a vowel
        if ["git", "et", "tat", "güt"].contains(lower), let last = stem.last {
            base = String(stem.dropLast()) + (last.isUppercase ? "D" : "d")
        }
        let back = backVowels.contains(lower.last(where: { vowels.contains($0) }) ?? "e")
        let suffix = (lower.last.map { vowels.contains($0) } == true ? "y" : "") + (back ? "alım" : "elim")
        return base + (stem.count > 1 && !stem.contains(where: \.isLowercase) ? suffix.uppercased(with: TurkishSuffix.turkish) : suffix)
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
