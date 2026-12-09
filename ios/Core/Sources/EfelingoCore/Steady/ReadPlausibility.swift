// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/steady/ReadPlausibility.kt.
import Foundation

/// A line that reading broke does not go to translation ("es aepressea arter Donnıas aeatIT"); see ReadPlausibility.kt.
public enum ReadPlausibility {
    enum Signal: String {
        case turkish = "İngilizce satırda Türkçe harf"
        case digit = "sözcük içinde rakam"
        case mixedCase = "karışık büyük-küçük harf"
        case vowelless = "ünlüsüz sözcük"
        case lowVowels = "ünlü oranı çok düşük"
    }

    /// Why the line counts as broken (Turkish, for the log); nil when it is fine.
    public static func reason(_ text: String) -> String? {
        let list = words(text)
        if list.count < 3 { return nil }
        if surelyTurkish(text) { return nil }
        var letters = 0
        var bad = 0
        var badWords = 0
        var known = 0
        var judgedLetters = 0
        var judgedVowels = 0
        var turkishLower = 0
        var reasons: [Signal] = []
        for word in list {
            let wordLetters = word.filter(\.isLetter)
            letters += wordLetters.count
            if isKnown(word) {
                known += 1
                continue
            }
            if let found = signal(word) {
                bad += wordLetters.count
                badWords += 1
                if !reasons.contains(found) { reasons.append(found) }
                if found == .turkish && wordLetters.first!.isLowercase { turkishLower += 1 }
            }
            // the vowel share: only Latin words that are not in capitals and not made of interjection letters
            if wordLetters.allSatisfy(isLatin) && !wordLetters.allSatisfy(\.isUppercase) &&
                !wordLetters.lowercased().allSatisfy({ GRUNT_LETTERS.contains($0) }) {
                judgedLetters += wordLetters.count
                judgedVowels += wordLetters.filter { VOWELS.contains($0) }.count
            }
        }
        // two words in small letters with Turkish letters: an English line read as Turkish
        if turkishLower >= 2 { return Signal.turkish.rawValue }
        if known * 2 >= list.count { return nil }
        if judgedLetters >= 12 && judgedVowels * 5 < judgedLetters { return Signal.lowVowels.rawValue }
        if badWords < 2 || bad * 3 < letters || !reasons.contains(where: { $0 != .turkish }) { return nil }
        return reasons.map(\.rawValue).joined(separator: ", ")
    }

    /// The word's sign of breakage (nil: fine, or not in Latin letters).
    static func signal(_ word: String) -> Signal? {
        let stem = String(word.prefix { $0 != "'" && $0 != "’" })
        let letters = stem.filter(\.isLetter)
        if letters.isEmpty || !letters.allSatisfy(isLatin) { return nil }
        if word.contains(where: { TURKISH_ONLY.contains($0) }) { return .turkish }
        if stem.contains(where: \.isLowercase) && digitInside(stem) { return .digit }
        if stem.split(separator: "-", omittingEmptySubsequences: false).contains(where: { oddCase(String($0.filter(\.isLetter))) }) {
            return .mixedCase
        }
        let lower = letters.lowercased()
        if letters.count >= 3 && !letters.allSatisfy(\.isUppercase) && !letters.contains(where: { VOWELS.contains($0) }) &&
            !INTERJECTIONS.contains(OcrNoise.collapsed(lower)) && !lower.allSatisfy({ GRUNT_LETTERS.contains($0) }) {
            return .vowelless
        }
        return nil
    }

    /// The line's words: runs of letters and digits; an apostrophe or dash inside does not split ("don't", "Sh-sh-shut").
    static func words(_ text: String) -> [String] {
        var result: [String] = []
        var current = ""
        let chars = Array(text)
        for i in chars.indices {
            let c = chars[i]
            if c.isLetterOrDigit {
                current.append(c)
            } else if (c == "'" || c == "’" || c == "-") && !current.isEmpty && i + 1 < chars.count && chars[i + 1].isLetterOrDigit {
                current.append(c)
            } else if !current.isEmpty {
                result.append(current)
                current = ""
            }
        }
        if !current.isEmpty { result.append(current) }
        return result.filter { $0.contains(where: \.isLetter) }
    }

    /// The line is surely Turkish: a Turkish letter and a known Turkish word (letters folded, "şimdi" → "simdi").
    static func surelyTurkish(_ text: String) -> Bool {
        if !text.contains(where: { TURKISH_LETTERS.contains($0) }) { return false }
        return fold(text).contains { TURKISH_WORDS.contains($0) }
    }

    private static let NOT_WORD = Pattern(#"[^\p{L}\p{N}]+"#)

    private static func fold(_ text: String) -> [String] {
        let lower = text.lowercased().replacingOccurrences(of: "ı", with: "i")
        var plain = String.UnicodeScalarView()
        for scalar in lower.decomposedStringWithCanonicalMapping.unicodeScalars {
            switch scalar.properties.generalCategory {
            case .nonspacingMark, .spacingMark, .enclosingMark: continue
            default: plain.append(scalar)
            }
        }
        return NOT_WORD.split(String(plain)).filter { !$0.isEmpty }
    }

    private static func isKnown(_ word: String) -> Bool {
        let key = word.lowercased().replacingOccurrences(of: "’", with: "'")
        return COMMON.contains(key) || CHAT.contains(key)
    }

    /// A letter of the Latin alphabet (ASCII or U+00C0–U+024F); words of other scripts are not judged.
    private static func isLatin(_ c: Character) -> Bool {
        guard let value = c.unicodeScalars.first?.value else { return false }
        return value < 0x80 || (0xC0...0x24F).contains(value)
    }

    /// "b1r", "h3p": a digit between letters of a word in small letters. "PS5", "M4A1", "2nd", "100m" are fine.
    private static func digitInside(_ stem: String) -> Bool {
        let s = Array(stem)
        var i = 1
        while i < s.count {
            if s[i].isDecimalDigit && s[i - 1].isLetter {
                var end = i
                while end < s.count && s[end].isDecimalDigit { end += 1 }
                if end < s.count && s[end].isLetter { return true }
                i = end
            } else {
                i += 1
            }
        }
        return false
    }

    /// Odd letter case ("aeatIT", "DööStet"); "McDonald", "PlayStation", "iPhone", "eBay", "WebRTC" are usual.
    private static func oddCase(_ letters: String) -> Bool {
        let l = Array(letters)
        if l.count < 2 || l.allSatisfy(\.isUppercase) || l.dropFirst().allSatisfy(\.isLowercase) { return false }
        if l.allSatisfy(\.isASCII) { return l.prefix(while: \.isLowercase).count > 2 }
        return true
    }

    private static let VOWELS = Set("aeiouyäöüıàáâãåæèéêëìíîïòóôõøùúûýÿAEIOUYÄÖÜİÀÁÂÃÅÆÈÉÊËÌÍÎÏÒÓÔÕØÙÚÛÝ")
    private static let TURKISH_ONLY = Set("ıİşŞğĞ")
    private static let TURKISH_LETTERS = Set("ğĞşŞıİüÜöÖçÇ")
    /// Words of Turkish speech and of the PS5's Turkish screens that English does not have (folded letters).
    private static let TURKISH_WORDS: Set<String> = [
        "daha", "sonra", "simdi", "degil", "haydi", "tamam", "evet", "hayir", "devam", "iptal", "giris", "guncelle",
        "guncellemesi", "yazilimi", "kurulum", "sirasinda", "sisteminizi", "sistemindeki", "kapatmayin", "baglanti",
        "baglantinizi", "uzaktan", "oynama", "dosyasi", "gostergesi", "kablosunu", "bir", "canli", "yayin",
        "efendim", "yardimci", "olabilir", "miyim", "misin", "musun", "nasil", "neden", "burada", "tesekkurler", "merhaba",
        "gibi", "kadar", "belki", "hemen", "benim", "senin",
    ]
    /// Interjections without vowels (repeats count as one letter).
    private static let INTERJECTIONS: Set<String> = ["hm", "m", "sh", "br", "gr", "pst", "pft", "tsk", "hrm", "z", "pht"]
    /// A word without vowels made only of these letters is a grunt or an interjection ("Nnngh", "Grrr", "Pfft").
    private static let GRUNT_LETTERS = Set("hmngrszpfbt")
    /// Chat and slang shortenings (words even without vowels).
    static let CHAT: Set<String> = [
        "thx", "pls", "plz", "omg", "lol", "lmao", "brb", "ttyl", "idk", "wtf", "smh", "tbh", "btw", "ppl", "msg", "txt",
        "bro", "ya", "u", "ur", "r", "k", "kk", "nvm", "rn", "wyd", "hmu", "gtg", "ty", "np", "yo", "sry", "tho", "cuz",
        "gonna", "wanna", "gotta", "dunno", "ain't", "y'all", "c'mon", "nah", "yep", "nope", "dude", "mr", "mrs", "ms", "dr",
    ]
    /// The most common English words (mostly spoken). A line that is half these is not broken.
    static let COMMON: Set<String> = [
        "a", "about", "above", "after", "again", "against", "all", "almost", "alone", "along", "already", "also", "always",
        "am", "an", "and", "another", "any", "anyone", "anything", "are", "around", "as", "ask", "at", "away", "back", "bad",
        "be", "because", "been", "before", "behind", "being", "believe", "best", "better", "between", "big", "both", "boy",
        "bring", "but", "buy", "by", "call", "came", "can", "can't", "car", "check", "come", "cops", "could", "couldn't",
        "dad", "day", "dead", "did", "didn't", "die", "do", "does", "doesn't", "dog", "don't", "done", "door", "down",
        "drive", "each", "else", "end", "enough", "even", "ever", "every", "everyone", "everything", "eye", "face", "fact",
        "far", "feel", "few", "find", "fine", "first", "for", "found", "friend", "from", "fuck", "fucking", "get", "gets",
        "girl", "give", "go", "god", "going", "gone", "good", "got", "great", "guy", "guys", "had", "has", "hate", "have",
        "haven't", "he", "he's", "head", "hear", "hell", "help", "her", "here", "hey", "him", "his", "hold", "home", "hope",
        "house", "how", "i", "i'd", "i'll", "i'm", "i've", "if", "in", "inside", "into", "is", "isn't", "it", "it's", "job",
        "just", "keep", "kill", "kind", "know", "last", "leave", "left", "let", "let's", "life", "like", "listen", "little",
        "long", "look", "lot", "love", "made", "make", "man", "many", "may", "me", "mean", "men", "might", "mind", "miss",
        "mom", "money", "more", "most", "move", "much", "must", "my", "name", "need", "never", "new", "next", "nice",
        "night", "no", "not", "nothing", "now", "of", "off", "oh", "ok", "okay", "old", "on", "once", "one", "only", "or",
        "other", "our", "out", "over", "own", "people", "place", "play", "please", "police", "put", "real", "really",
        "right", "run", "said", "same", "saw", "say", "see", "seen", "she", "shit", "should", "show", "shut", "since", "so",
        "some", "someone", "something", "sorry", "still", "stop", "sure", "take", "talk", "tell", "than", "thank", "thanks",
        "that", "that's", "the", "their", "them", "then", "there", "there's", "these", "they", "they're", "thing", "think",
        "this", "those", "though", "thought", "through", "time", "to", "today", "together", "told", "tonight", "too", "took",
        "town", "try", "trying", "two", "up", "us", "use", "very", "wait", "want", "wanted", "was", "wasn't", "watch",
        "way", "we", "we're", "well", "went", "were", "what", "what's", "when", "where", "which", "while", "who", "why",
        "will", "with", "without", "won't", "work", "world", "would", "wouldn't", "yeah", "yes", "yet", "you", "you're",
        "your", "yourself",
    ]
}
