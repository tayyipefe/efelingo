// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/steady/ButtonPrompts.kt.
import Foundation

/// Knows the games' controller hints: "R2 Swing", "L1 + R1 Spartan Rage", "△ Pick up", "Press ✕ to jump".
public enum ButtonPrompts {
    private static let buttons: Set<String> = [
        "r1", "r2", "r3", "l1", "l2", "l3", "options", "touchpad",
        "✕", "×", "⨯", "✖", "○", "◯", "●", "□", "▢", "◻", "■", "△", "▲", "δ", "⨂",
    ]
    /// A word that is only brackets is a button read as text: □ "[]", ○ "()".
    private static let bracketIcons = ["[]": "□", "()": "○"]
    /// Buttons that reading may turn into letters; they count only in a hint's shape.
    private static let lookalikes: Set<String> = ["X", "O"]
    private static let verbs: Set<String> = ["press", "hold", "tap", "push", "use", "mash", "release"]
    private static let separators = Pattern(#"[ \t+/]+"#)
    private static let BRACKETS = Set("()[]{}<>「」")

    private static func isButton(_ token: String) -> Bool { buttons.contains(token.lowercased()) }

    public static func isPrompt(_ line: String) -> Bool {
        let tokens = separators.split(line)
            .map { bracketIcons[$0] ?? $0.trimming(where: { BRACKETS.contains($0) }) }
            .filter { !$0.isEmpty }
        if tokens.isEmpty { return false }
        let first = tokens[0]
        let words = tokens.filter { !isButton($0) && $0.contains(where: \.isLetter) }.count
        if isButton(first) { return words <= 5 }
        if isButton(tokens.last!) && words <= 4 && !endsSentence(line) { return true }
        if lookalikes.contains(first) && (2...4).contains(tokens.count) && tokens[1].first!.isUppercase && !endsSentence(line) {
            return true
        }
        // "A Turn Off": △ read as "A". Every word after it starts with a capital ("A little help" is speech); a line in
        // capitals only ("A LIBERTY CITY MEMOIR") is a title.
        if first == "A" && (2...4).contains(tokens.count) && !endsSentence(line) &&
            tokens.dropFirst().allSatisfy({ $0.first!.isUppercase }) && line.contains(where: \.isLowercase) { return true }
        if verbs.contains(first.lowercased()) && (2...10).contains(tokens.count) && (isButton(tokens[1]) || lookalikes.contains(tokens[1])) {
            return true
        }
        return isIconPrompt(tokens, line) || isGlyphPrompt(line) || isGlyphBar(line) || isColonGlyphPrompt(line) ||
            isColonActionPrompt(line)
    }

    /// A button stuck to a colon: "A:Rest", "):Marker", "L :Map", ":Zoom", "Ove :Back".
    private static let colonMark = Pattern(#"^[^\s:]{3}\s?:(?=\p{Lu})|(?:^|(?<=\s))(?:[^\s:]{1,2}\s?)?:(?=\p{Lu})"#)
    /// A button read as a letter stuck to the action's first letter ("ATouch grace": Xbox Ⓐ).
    private static let gluedGlyph = Pattern(#"^[AXYB](?=\p{Lu}\p{Ll}{2,}(?:\s|$))"#)

    /// Elden Ring: "Ⓐ:Rest at site of grace" read as "A:Rest at site of grace", "O :Remove", "ATouch grace", bars.
    static func isColonActionPrompt(_ line: String) -> Bool {
        let trimmed = line.trimmed
        if trimmed.contains(where: { "!?\"“”".contains($0) }) || endsSentence(trimmed) { return false }
        let marks = colonMark.ranges(in: trimmed)
        let words = withoutColonGlyphs(trimmed).words.filter { $0.contains(where: \.isLetter) }
        // a bar may start with a letter crumb of the button ("ck O:Remove A:Switch view")
        if marks.count >= 2 { return (1...16).contains(words.count) }
        if words.isEmpty || words.count > 6 { return false }
        let upper = words[0].first!.isUppercase
        // one trace not at the line's start follows a cut word in small letters ("t view :Help")
        if marks.count == 1 { return marks[0].location == 0 ? upper : !upper }
        return upper && gluedGlyph.containsMatch(in: trimmed) && !trimmed.contains(where: { ",;:".contains($0) })
    }

    /// The line without the button traces stuck to colons or to the action ("A:Rest at site" → "Rest at site").
    static func withoutColonGlyphs(_ line: String) -> String {
        let trimmed = line.trimmed
        var text = colonMark.replace(trimmed, with: " ")
        if text == trimmed { text = gluedGlyph.replace(trimmed, with: "") }
        return text.words.joined(separator: " ")
    }

    private static let colonGlyph = Pattern(#"^[^\s:]\s*:\s*\p{Lu}[\p{Lu}'’\-]+(?:\s+\p{Lu}[\p{Lu}'’\-]*){0,5}$"#)

    /// "◯ : SPEAK WITH DAISY" with the button read as one character ("O :SPEAK WITH DAISY", "e: LISTEN").
    static func isColonGlyphPrompt(_ line: String) -> Bool { colonGlyph.matchesWhole(line.trimmed) }

    /// Lies of P: a bar of buttons and actions ("(U) Equip (O Unequip Rotate (e) Charactc"); see ButtonPrompts.kt.
    static func isGlyphBar(_ line: String) -> Bool {
        if endsSentence(line) { return false }
        let raw = line.words
        if raw.count < 2 { return false }
        var strong = 0
        var weak = 0
        var words = 0
        var run = 0
        var instruction = false
        for token in raw {
            let core = token.filter(\.isLetterOrDigit)
            if core.isEmpty {
                if token.contains("•") { weak += 1 }
                continue
            }
            let bracketed = token.contains { BRACKETS.contains($0) }
            if isButton(core) || bracketed && (core.count == 1 || core.count == 2 && !core.contains(where: \.isLowercase)) {
                strong += 1
                run = 0
                continue
            }
            if core.count == 1 && !bracketed {
                let c = core.first!
                if c.isDecimalDigit { continue }
                if c.isUppercase && core != "A" && core != "I" {
                    weak += 1
                    run = 0
                    continue
                }
            }
            if token.contains(where: { "!?\"“”:".contains($0) }) { return false }
            if words == 0 && strong > 0 && weak == 0 && verbs.contains(core.lowercased()) { instruction = true }
            if !instruction && !token.first!.isUppercase { return false }
            words += 1
            run += 1
            let tooMany = instruction ? words > 5 : (run > 3 || words > 8)
            if tooMany { return false }
        }
        return words > 0 && (strong > 0 || weak >= 2)
    }

    /// The one-character reading of a button: "(8)", "(8", "x)", "(A)", "X'", "8", "0", "o", "R", "L".
    static func isGlyphRemnant(_ token: String) -> Bool {
        let bracketed = token.contains { BRACKETS.contains($0) }
        let core = token.trimming { BRACKETS.contains($0) || "'’‘`.,;".contains($0) }
        if core.isEmpty { return bracketed }
        if core.count != 1 { return false }
        let c = core.first!
        return bracketed || "08xXoORL".contains(c) || (c == "i" && token.count == 1)
    }

    /// Lies of P: "✕ Investigate" read as "(8) Investigate", "X' Investigate", "i x) Investigate"; see ButtonPrompts.kt.
    static func isGlyphPrompt(_ line: String) -> Bool {
        if line.contains(where: { "!?\"“”:".contains($0) }) || endsSentence(line) { return false }
        let raw = line.words
        if raw.count < 2 { return false }
        var lead = 0
        while lead < min(2, raw.count - 1) && isGlyphRemnant(raw[lead]) { lead += 1 }
        let trail = lead == 0 && raw.last!.contains(where: { "()[]".contains($0) }) && isGlyphRemnant(raw.last!) ? 1 : 0
        if lead + trail == 0 { return false }
        let words = raw[lead..<(raw.count - trail)].filter { $0.contains(where: \.isLetter) }
        if words.isEmpty || !raw[lead].contains(where: \.isLetter) || !words[0].first!.isUppercase ||
            verbs.contains(words[0].lowercased()) { return false }
        return words.count <= 3 || (words.count <= 6 && words.allSatisfy { $0.first!.isUppercase })
    }

    private static let connectors: Set<String> = ["and", "or"]
    /// Short English words in capitals are no button remnant ("HOLD ON TO IT").
    private static let shortWords: Set<String> = [
        "on", "up", "it", "in", "at", "out", "off", "me", "us", "him", "her", "my", "an", "the", "you", "its",
    ]
    /// After "to" one of these instead of an action makes speech ("Hold to your course").
    private static let objects: Set<String> = [
        "the", "a", "an", "my", "your", "his", "her", "our", "their", "me", "you", "him", "them", "us", "it", "this", "that",
    ]

    /// What reading leaves of a button's picture: "@", "•", "9", "D", "i", a button name, "and"/"or", "LI", "RB".
    private static func isIconRemnant(_ token: String) -> Bool {
        if !token.contains(where: \.isLetter) || isButton(token) || lookalikes.contains(token) ||
            connectors.contains(token.lowercased()) { return true }
        if token.count == 1 { return token != "a" }
        return token.count <= 3 && token.contains(where: \.isUppercase) && !shortWords.contains(token.lowercased())
    }

    /// GTA 6: "Press  to open the map", "Press @ to", "Hold I LI to", "Press [RB] to take cover"; see ButtonPrompts.kt.
    private static func isIconPrompt(_ tokens: [String], _ line: String) -> Bool {
        if line.contains(where: { "!?\"“”:".contains($0) }) { return false }
        let all = Array(tokens.drop { !$0.contains(where: \.isLetter) })
        if all.count < 3 || !verbs.contains(all[0].lowercased()) { return false }
        guard let to = (1..<all.count).first(where: { all[$0].lowercased() == "to" }) else { return false }
        if to > 4 || !all[1..<to].allSatisfy(isIconRemnant) { return false }
        guard let next = all.dropFirst(to + 1).first(where: { $0.contains(where: \.isLetter) }) else { return false }
        return all.count - to - 1 <= 10 && !objects.contains(next.lowercased())
    }

    /// An interaction or HUD label: at most three words, no small letter, no sentence end ("TAKE AMMO PACK (0/3)").
    public static func isActionLabel(_ line: String) -> Bool {
        let words = line.words.filter { $0.contains(where: \.isLetter) }.count
        return (1...3).contains(words) && line.contains(where: \.isUppercase) && !line.contains(where: \.isLowercase) &&
            !endsSentence(line)
    }
}
