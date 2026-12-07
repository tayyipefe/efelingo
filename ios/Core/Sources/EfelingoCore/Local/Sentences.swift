// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-07
// Swift port of local/Sentences.kt of the Android app. Places in a text are UTF-16 offsets, as in Kotlin.
import Foundation

private extension String {
    func droppingLast(while drop: Set<Character>) -> String {
        var text = Substring(self)
        while let last = text.last, drop.contains(last) { text.removeLast() }
        return String(text)
    }

    func droppingFirst(while drop: Set<Character>) -> String { String(self.drop(while: { drop.contains($0) })) }

    /// The word before the final character ("go now." → "now").
    var lastWordBeforeEnd: String {
        let ns = self as NSString
        let space = ns.range(of: " ", options: .backwards).location
        let from = space == NSNotFound ? 0 : space + 1
        return ns.substring(with: NSRange(location: from, length: max(ns.length - 1 - from, 0)))
    }
}

private func isLowerCase(_ unit: unichar) -> Bool { Unicode.Scalar(unit)?.properties.isLowercase ?? false }

/// A subtitle is given to the machine sentence by sentence; speaker labels and dialogue dashes are not touched.
public enum Sentences {
    /// A piece to translate, or a separator or label that stays as it is.
    public struct Piece: Equatable {
        public let text: String
        public let translate: Bool
    }

    // A label at the start of a line or sentence: a name of up to three words and a colon. Either all capitals
    // ("ATREUS:", "OLD MAN:") or every word starting with a capital ("Kratos:", "Mimir Head:"). Group 1 is the label,
    // group 2 the name.
    private static let SPEAKER_LABEL = Pattern(
        #"^((\p{Lu}[\p{Lu}\d'’.\-]+(?:[ ]\p{Lu}[\p{Lu}\d'’.\-]*){0,2}|\p{Lu}\p{Ll}[\p{L}'’.\-]*(?:[ ]\p{Lu}[\p{L}'’.\-]*){0,2}):)(?:\s+|$)"#)
    /// Game headings that start with a capital and end with a colon but are no names; these are translated.
    private static let NOT_NAMES: Set<String> = [
        "note", "warning", "tip", "hint", "objective", "objectives", "quest", "goal", "new", "reward", "rewards",
        "location", "chapter", "mission", "task", "tutorial", "update", "info", "status", "level", "controls",
        "press", "hold", "tap", "remember", "example", "question", "answer", "result", "results", "time",
        "listen", "look", "wait", "okay", "ok", "well", "so", "yes", "no", "now", "then", "and", "but",
    ]
    private static let DIALOGUE_DASH = Pattern(#"^([-–—]+)\s*"#)
    // The end of a sentence: . ! ? … then closing quotes or brackets and a space.
    private static let SENTENCE_GAP = Pattern(#"(?<=[.!?…]["'”’)\]]{0,10})\s+"#)
    private static let WHITESPACE = Pattern(#"\s+"#)
    /// Abbreviations after whose dot the sentence goes on ("Mr. Smith").
    private static let ABBREVIATIONS: Set<String> = [
        "mr", "mrs", "ms", "dr", "st", "jr", "sr", "prof", "mt", "vs", "etc", "e.g", "i.e", "lt", "sgt", "capt", "gen", "col",
    ]
    private static let CLOSERS: Set<Character> = ["\"", "'", "”", "’", ")", "]"]
    private static let OPENERS: Set<Character> = ["\"", "'", "“", "‘", "¿", "¡"]

    /// The sentences of `text`, without labels and separators.
    public static func split(_ text: String) -> [String] { pieces(text).filter(\.translate).map(\.text) }

    /// The name in a label piece ("ATREUS: " → "ATREUS"); nil for any other piece.
    public static func labelName(_ piece: Piece) -> String? {
        !piece.translate && piece.text.hasSuffix(": ") ? String(piece.text.dropLast(2)) : nil
    }

    /// The speaker label at the start of a line (its groups); one-word headings ("Note:", "Objective:") are no names.
    private static func speakerLabel(_ text: String) -> [String]? {
        guard let match = SPEAKER_LABEL.find(text) else { return nil }
        let name = match[2]
        return !name.contains(" ") && NOT_NAMES.contains(name.lowercased()) ? nil : match
    }

    public static func pieces(_ text: String) -> [Piece] {
        var pieces: [Piece] = []
        var block = ""
        var pendingSeparator = ""
        func flushBlock() {
            if block.isEmpty { return }
            if !pendingSeparator.isEmpty { pieces.append(Piece(text: pendingSeparator, translate: false)) }
            addBlock(&pieces, block)
            block = ""
            pendingSeparator = "\n"
        }
        for raw in text.replacingOccurrences(of: "\r\n", with: "\n").components(separatedBy: "\n") {
            let line = raw.trimmed
            if line.isEmpty { continue }
            // A line with a label or a dash is a new talk; other lines are the wrap of the one above and are joined.
            let named = speakerLabel(line) != nil || splitSpeaker(line).speaker != nil
            if named || DIALOGUE_DASH.containsMatch(in: line) || startsReply(line, block) { flushBlock() }
            if !block.isEmpty { block += " " }
            block += line
        }
        flushBlock()
        return pieces
    }

    /// A line that starts with a capital below a line that ended its sentence is another speaker's reply: games show two
    /// speakers one below the other. A wrap that goes on in small letters and an abbreviation ("Mr.") are joined.
    static func startsReply(_ line: String, _ block: String) -> Bool {
        if block.isEmpty { return false }
        let end = block.trimmed.droppingLast(while: CLOSERS)
        let chars = Array(end)
        guard let last = chars.last else { return false }
        // a talk that was cut off ("Yeah, maybe we can-") is answered too; a split word ("rein-") goes on
        let interrupted = chars.count >= 2 && "-–—".contains(last) && !chars[chars.count - 2].isWhitespace
        if (!interrupted && !".!?…".contains(last)) || endsWithAbbreviation(end) { return false }
        let start = line.droppingFirst(while: OPENERS)
        guard let first = start.first else { return false }
        if first.isUppercase { return true }
        // after a whole sentence a wrap does not start in small letters: it is the other speaker going on
        return first.isLowercase && !interrupted && endsWithWord(end)
    }

    /// The line ends with a plain word and one ". ! ?" ("Manifestick.", "okay?"; not "...", "p.m.").
    private static func endsWithWord(_ end: String) -> Bool {
        guard end.count >= 3, let last = end.last, ".!?".contains(last) else { return false }
        let word = end.lastWordBeforeEnd
        return word.count >= 2 && word.allSatisfy { $0.isLetter || $0 == "'" || $0 == "’" } &&
            !ABBREVIATIONS.contains(word.lowercased())
    }

    private static func addBlock(_ pieces: inout [Piece], _ original: String) {
        var block = WHITESPACE.replace(original, with: " ")
        if let dash = DIALOGUE_DASH.find(block) {
            pieces.append(Piece(text: dash[1] + " ", translate: false))
            block = (block as NSString).substring(from: (dash[0] as NSString).length)
        }
        var first = true
        for sentence in splitSentences(block) {
            if !first { pieces.append(Piece(text: " ", translate: false)) }
            first = false
            var body = sentence
            if let label = speakerLabel(body) {
                pieces.append(Piece(text: label[1] + " ", translate: false))
                body = (body as NSString).substring(from: (label[0] as NSString).length)
            }
            if !body.isEmpty { pieces.append(Piece(text: body, translate: body.contains(where: \.isLetter))) }
        }
    }

    private static func splitSentences(_ block: String) -> [String] {
        let ns = block as NSString
        var result: [String] = []
        var start = 0
        for gap in SENTENCE_GAP.ranges(in: block) {
            let candidate = ns.substring(with: NSRange(location: start, length: gap.location - start))
            let after = gap.location + gap.length
            // "wait... what" going on in small letters and abbreviations do not end a sentence
            if (after < ns.length && isLowerCase(ns.character(at: after))) || endsWithAbbreviation(candidate) { continue }
            result.append(candidate)
            start = after
        }
        if start < ns.length { result.append(ns.substring(from: start)) }
        return result
    }

    private static func endsWithAbbreviation(_ sentence: String) -> Bool {
        guard sentence.hasSuffix(".") else { return false }
        let word = sentence.lastWordBeforeEnd
        // one capital letter is an initial ("J. R. R.")
        return (word.count == 1 && word.first!.isUppercase) || ABBREVIATIONS.contains(word.lowercased())
    }

    /// An all-capitals sentence ("THE GATE WILL NOT HOLD.") goes in sentence case: the machine took capital words for
    /// names and left them untranslated. Known `names` (lower case) keep their capital.
    public static func normalizeCase(_ sentence: String, _ names: Set<String> = []) -> String {
        var letters = 0
        for c in sentence {
            if c.isLowercase { return sentence }
            if c.isLetter { letters += 1 }
        }
        if letters < 2 || !sentence.trimmed.contains(" ") { return sentence }
        var output = ""
        var word = ""
        var startOfSentence = true
        func flushWord() {
            if word.isEmpty { return }
            let lower = word.lowercased()
            let capital = startOfSentence || lower == "i" || names.contains(lower)
            output += capital ? lower.prefix(1).uppercased() + lower.dropFirst() : lower
            startOfSentence = false
            word = ""
        }
        for c in sentence {
            if c.isLetter || c == "'" || c == "’" {
                word.append(c)
                continue
            }
            flushWord()
            if c == "." || c == "!" || c == "?" || c == "…" { startOfSentence = true }
            output.append(c)
        }
        flushWord()
        return output
    }
}
