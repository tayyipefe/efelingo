// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// Swift port of local/TurkishSuffix.kt of the Android app.
import Foundation

/// The Turkish suffix of a kept term. The machine puts a suffix on the placeholder name ("Zarmon'a"); the suffix is made
/// again for the real term in the same case: vowel harmony, buffer letters (Freya'ya), consonant assimilation (Kratos'ta),
/// an apostrophe after a proper name, a common noun joined and softened (kılıcı), and a many-word term ending in a high
/// vowel as a compound (Leviathan Baltası'nı).
public enum TurkishSuffix {
    static let turkish = Locale(identifier: "tr_TR")
    private static let vowels: Set<Character> = ["a", "e", "ı", "i", "o", "ö", "u", "ü"]
    private static let backVowels: Set<Character> = ["a", "ı", "o", "u"]
    private static let roundedVowels: Set<Character> = ["o", "u", "ö", "ü"]
    private static let highVowels: Set<Character> = ["ı", "i", "u", "ü"]
    private static let voiceless: Set<Character> = ["f", "s", "t", "k", "ç", "ş", "h", "p"]
    /// A longer "suffix" is most likely none; it is left alone.
    private static let MAX_SUFFIX_LENGTH = 12

    /// `term` with a suffix. `suffix` is the one the machine put on the placeholder (without apostrophe).
    public static func attach(_ term: String, _ suffix: String, apostrophe: Character = "'") -> String {
        guard let firstLetter = term.first, !suffix.isEmpty else { return term }
        var body = Array(suffix.lowercased(with: turkish))
        if body.count > MAX_SUFFIX_LENGTH || !body.allSatisfy(\.isLetter) { return term + String(apostrophe) + suffix }
        let proper = firstLetter.isUppercase
        let lastWord = (term.components(separatedBy: " ").last ?? term).lowercased(with: turkish)
        let lastLetter = lastWord.last(where: \.isLetter) ?? " "
        let foundVowel = lastWord.last(where: { vowels.contains($0) })
        // an abbreviation without vowels ("XP", "HP") is read by its letter names: front, ending in a vowel
        let endsWithVowel = foundVowel == nil || vowels.contains(lastLetter)
        let lastVowel = foundVowel ?? "e"
        let compound = term.contains(" ") && highVowels.contains(lastLetter) && lastWord.count >= 3
        let isVoiceless = !endsWithVowel && voiceless.contains(lastLetter)
        // a leading buffer letter was for the placeholder ("Zarmon" ends in a consonant); it goes
        if body.count >= 2 && body[0] == "y" && (vowels.contains(body[1]) || body[1] == "l") {
            body.removeFirst()
        } else if body.count >= 3 && body[0] == "n" && highVowels.contains(body[1]) && body[2] == "n" {
            body.removeFirst()
        }
        let genitive = body.count >= 2 && highVowels.contains(body[0]) && body[1] == "n" &&
            (body.count == 2 || !vowels.contains(body[2]))
        let instrumental = body.count >= 2 && body[0] == "l" && (body[1] == "a" || body[1] == "e") &&
            !(body.count >= 3 && body[2] == "r")
        var buffer = ""
        if vowels.contains(body[0]) {
            if compound || (endsWithVowel && genitive) {
                buffer = "n"
            } else if endsWithVowel {
                buffer = "y"
            }
        } else if body[0] == "d" || body[0] == "t" {
            if compound { buffer = "n" }
            body[0] = compound || !isVoiceless ? "d" : "t"
        } else if instrumental && (endsWithVowel || compound) {
            buffer = "y"
        }
        let harmonized = harmonize(body, lastVowel)
        if proper { return term + String(apostrophe) + buffer + harmonized }
        let stem = buffer.isEmpty && harmonized.first.map { vowels.contains($0) } == true ? soften(term) : term
        return stem + buffer + harmonized
    }

    /// The a/e and ı/i/u/ü of the suffix follow the vowel before; "-ki" (Midgard'daki) does not change.
    static func harmonize(_ body: [Character], _ lastVowel: Character) -> String {
        var output = ""
        var previous = lastVowel
        for (index, original) in body.enumerated() {
            var c = original
            let invariantKi = c == "i" && index > 0 && body[index - 1] == "k" && index == body.count - 1
            if !invariantKi && (c == "a" || c == "e") {
                c = backVowels.contains(previous) ? "a" : "e"
            } else if !invariantKi && highVowels.contains(c) {
                let back = backVowels.contains(previous)
                let rounded = roundedVowels.contains(previous)
                c = back ? (rounded ? "u" : "ı") : (rounded ? "ü" : "i")
            }
            if vowels.contains(c) { previous = c }
            output.append(c)
        }
        return output
    }

    /// The last p/ç/k of a common noun softens before a suffix starting with a vowel; one-syllable words and t do not.
    static func soften(_ term: String) -> String {
        guard term.count >= 2, let last = term.last else { return term }
        let word = term.lowercased(with: turkish).components(separatedBy: " ").last ?? ""
        if word.hasSuffix("nk") { return String(term.dropLast()) + "g" }
        if word.filter({ vowels.contains($0) }).count < 2 { return term }
        switch last {
        case "p": return String(term.dropLast()) + "b"
        case "ç": return String(term.dropLast()) + "c"
        case "k": return String(term.dropLast()) + "ğ"
        default: return term
        }
    }
}
