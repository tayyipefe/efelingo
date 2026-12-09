// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/TextLogic.kt (Box, Line, talks on the screen).
import Foundation

/// A place on the picture; every value is a share of the picture (0..1).
public struct Box: Equatable {
    public var x: Float, y: Float, w: Float, h: Float
    public init(_ x: Float, _ y: Float, _ w: Float, _ h: Float) { self.x = x; self.y = y; self.w = w; self.h = h }
    public var right: Float { x + w }
    public var bottom: Float { y + h }
    public var centerX: Float { x + w / 2 }
    public var centerY: Float { y + h / 2 }

    public func union(_ o: Box) -> Box {
        let left = min(x, o.x)
        let top = min(y, o.y)
        return Box(left, top, max(right, o.right) - left, max(bottom, o.bottom) - top)
    }

    /// Share of the smaller box that lies in the other one.
    public func overlap(_ o: Box) -> Float {
        let wide = min(right, o.right) - max(x, o.x)
        let tall = min(bottom, o.bottom) - max(y, o.y)
        if wide <= 0 || tall <= 0 { return 0 }
        return wide * tall / max(1e-9, min(w * h, o.w * o.h))
    }
}

public struct Line: Equatable {
    public var text: String
    public var box: Box
    public init(_ text: String, _ box: Box) { self.text = text; self.box = box }
}

public let TALK_LOW: Float = 0.58          // talks have their middle below this part of the picture
public let TALK_OFF_CENTER: Float = 0.2    // and at most this far from its middle
private let MANY_WORDS = 4                 // words that make a sentence even without punctuation
private let PIECE_GAP: Float = 3           // line heights between two pieces of one row
private let ROW_GAP: Float = 1.3           // line heights between two rows of one talk
private let SAME_SIZE: Float = 1.7         // how much the letter heights of one talk may differ

// Java's \w is ASCII only: [A-Za-z0-9_]
private let SPEAKER = Pattern(#"^([A-Z][A-Za-z0-9_'’.\-]*(?: [A-Z0-9][A-Za-z0-9_'’.\-]*){0,2}):\s+(\S.*)$"#, dotAll: true)
private let CAPS_SPEAKER = Pattern(
    #"^([A-Z][A-Z0-9'’.\-]{1,20}(?: [A-Z0-9][A-Z0-9'’.\-]{0,20}){0,2})\s+(?:[-–—]\s?[-–—]\s*|[-–—]\s+)(\S.*)$"#, dotAll: true)
/// The same when the reading lost the spaces around the dash; a small letter tells it from names like AT-ST.
private let TIGHT_SPEAKER = Pattern(#"^([A-Z][A-Z0-9'’.]{1,20})\s*[-–—]\s*((?:I|[A-Z]['’]?[a-z])\S*\s.*)$"#, dotAll: true)
private let END = Pattern(#"[.!?,…:;\-–—]['"”’)]*$"#)
private let LOWER = Pattern("[a-z]")
private let WORD = Pattern("[A-Za-z]{2}")
let SPACES = Pattern(#"\s+"#)

/// The speaker's name and what is said ("CAL: Stay close." gives "CAL" and "Stay close.").
public func splitSpeaker(_ text: String) -> (speaker: String?, body: String) {
    guard let groups = SPEAKER.find(text) ?? CAPS_SPEAKER.find(text) ?? TIGHT_SPEAKER.find(text) else { return (nil, text) }
    return (groups[1], groups[2])
}

/// Only plain letters and digits: spaces and accents are what reading gets wrong most.
public func squeeze(_ text: String) -> String {
    String(text.lowercased().decomposedStringWithCompatibilityMapping.unicodeScalars
        .filter { ($0.value >= 97 && $0.value <= 122) || ($0.value >= 48 && $0.value <= 57) }
        .map(Character.init))
}

/// 1 for equal texts, 0 for texts without a common letter.
public func similarity(_ a: String, _ b: String) -> Float {
    if a.isEmpty && b.isEmpty { return 1 }
    let one = Array(a.lowercased())
    let two = Array(b.lowercased())
    var above = [Int](repeating: 0, count: two.count + 1)
    for c in one {
        var row = [Int](repeating: 0, count: two.count + 1)
        for j in 0..<two.count { row[j + 1] = c == two[j] ? above[j] + 1 : max(above[j + 1], row[j]) }
        above = row
    }
    return 2 * Float(above[two.count]) / Float(one.count + two.count)
}

private let NEGATIONS: Set<String> = ["not", "no", "never"]
/// Contractions written without their apostrophe, as reading often leaves them.
private let BARE_NEGATIONS: Set<String> = [
    "cant", "dont", "wont", "isnt", "arent", "didnt", "doesnt", "wasnt", "werent", "havent", "hasnt", "hadnt",
    "shouldnt", "wouldnt", "couldnt", "aint", "mustnt", "neednt",
]
private let CLOSING: Set<Character> = ["\"", "'", "”", "’", "»", ")", "]"]
private let NOT_WORD = Pattern("[^a-z']+")

private func negations(_ text: String) -> Int {
    NOT_WORD.split(text.lowercased().replacingOccurrences(of: "’", with: "'")).filter { word in
        let bare = word.trimmingCharacters(in: CharacterSet(charactersIn: "'"))
        return NEGATIONS.contains(bare) || BARE_NEGATIONS.contains(bare) || bare.hasSuffix("n't")
    }.count
}

/// The "?" and "!" that end the text.
private func finalMarks(_ text: String) -> Set<Character> {
    var chars = Array(text.trimmed)
    while let last = chars.last, CLOSING.contains(last) { chars.removeLast() }
    var marks = Set<Character>()
    while let last = chars.last, ".!?…".contains(last) {
        if last == "?" || last == "!" { marks.insert(last) }
        chars.removeLast()
    }
    return marks
}

/// A reread that says something else: a negation or a final "?"/"!" came or went. Spelling noise alone is no change.
public func meaningChanged(_ old: String, _ new: String) -> Bool {
    negations(old) != negations(new) || finalMarks(old) != finalMarks(new)
}

private let TURKISH_ONLY: Set<Character> = ["ğ", "ş", "ı", "Ğ", "Ş", "İ"]
public func looksTurkish(_ text: String) -> Bool { text.filter { TURKISH_ONLY.contains($0) }.count >= 2 }

private func inTalkArea(_ box: Box) -> Bool { box.centerY > TALK_LOW && abs(box.centerX - 0.5) < TALK_OFF_CENTER }

public func isTalk(_ text: String, _ box: Box) -> Bool {
    if !inTalkArea(box) { return false }
    let (speaker, body) = splitSpeaker(text)
    if !LOWER.containsMatch(in: body) { return false }   // labels are written in capitals
    if speaker != nil { return true }
    let words = SPACES.split(body).filter { WORD.containsMatch(in: $0) || $0 == "I" || $0 == "a" }
    return words.count >= MANY_WORDS || !words.isEmpty && END.containsMatch(in: body.trimmed)
}

extension Array {
    /// Kotlin sortedBy: equal keys keep their order.
    func stableSorted<K: Comparable>(by key: (Element) -> K) -> [Element] {
        enumerated().sorted { a, b in
            let ka = key(a.element), kb = key(b.element)
            return ka == kb ? a.offset < b.offset : ka < kb
        }.map(\.element)
    }
}

/// A text of a whole screen: its wrapped lines joined, in the place of all of them, with the height of one line.
public struct Block: Equatable {
    public var text: String
    public var box: Box
    public var lineHeight: Float
    public init(_ text: String, _ box: Box, _ lineHeight: Float) { self.text = text; self.box = box; self.lineHeight = lineHeight }
}

/// The rows of a whole screen, the wrapped lines of one text joined: a sentence is translated whole, a menu item alone.
public func blocks(_ lines: [Line]) -> [Block] {
    struct Open {
        var text: String
        var box: Box
        var last: Line
        var heights: Float
        var count: Int
    }
    var open: [Open] = []
    for row in rows(lines) {
        guard let i = open.firstIndex(where: { wraps($0.last, row) }) else {
            open.append(Open(text: row.text, box: row.box, last: row, heights: row.box.h, count: 1))
            continue
        }
        let text = open[i].text
        // a word cut in two at the end of the line ("fro-" "zen") is joined whole
        let cut = text.count > 1 && text.last == "-" && text.dropLast().last?.isLetter == true
        open[i].text = cut ? String(text.dropLast()) + row.text : "\(text) \(row.text)"
        open[i].box = open[i].box.union(row.box)
        open[i].last = row
        open[i].heights += row.box.h
        open[i].count += 1
    }
    return open.map { Block($0.text, $0.box, $0.heights / Float($0.count)) }
}

/// `next` goes on with `above`: a long line, a next one just under it, of the same size and over the same place.
private func wraps(_ above: Line, _ next: Line) -> Bool {
    if SPACES.split(above.text.trimmed).count < 4 { return false }
    let low = min(above.box.h, next.box.h)
    if max(above.box.h, next.box.h) > 1.3 * low { return false }
    let gap = next.box.y - above.box.bottom
    if gap < -0.3 * low || gap > 0.6 * low { return false }
    return min(above.box.right, next.box.right) - max(above.box.x, next.box.x) >= 0.5 * min(above.box.w, next.box.w)
}

/// Pieces that stand next to each other become rows, from top to bottom.
func rows(_ lines: [Line]) -> [Line] {
    var rows: [[Line]] = []
    for line in lines.stableSorted(by: { $0.box.centerY }) {
        if let first = rows.last?.first, abs(first.box.centerY - line.box.centerY) < 0.5 * min(first.box.h, line.box.h) {
            rows[rows.count - 1].append(line)
        } else {
            rows.append([line])
        }
    }
    var out: [Line] = []
    for row in rows {
        var run: Line?
        for piece in row.stableSorted(by: { $0.box.x }) {
            // heights are shares of the picture height, so a wide picture needs the ratio 16:9
            if let last = run, piece.box.x - last.box.right < PIECE_GAP * last.box.h * 9 / 16 {
                run = Line("\(last.text) \(piece.text)", last.box.union(piece.box))
            } else {
                if let last = run { out.append(last) }
                run = piece
            }
        }
        if let last = run { out.append(last) }
    }
    return out
}

/// What is said on the screen right now; two speakers are two parts.
public func joinTalks(_ lines: [Line]) -> [Line] {
    let centered = rows(lines.filter { $0.text.contains(where: \.isLetter) }).filter { inTalkArea($0.box) }
    var groups: [[Line]] = []
    for row in centered {
        if let above = groups.last?.last,
           row.box.y - above.box.bottom < ROW_GAP * above.box.h,
           max(row.box.h, above.box.h) < SAME_SIZE * min(row.box.h, above.box.h),
           splitSpeaker(row.text).speaker == nil {
            groups[groups.count - 1].append(row)
        } else {
            groups.append([row])
        }
    }
    return groups.flatMap { group -> [Line] in
        if isMenu(group) { return group }
        return [Line(SPACES.replace(group.map { $0.text.trimmed }.joined(separator: " "), with: " "),
                     group.dropFirst().reduce(group[0].box) { $0.union($1.box) })]
    }.filter { isTalk($0.text, $0.box) }
}

/// Rows of a menu one under the other ("Continue", "New Game", "Quit to Desktop"): short, each starting with a capital,
/// none ending like speech. They are no talk together; the whole screen translates them one by one.
private func isMenu(_ rows: [Line]) -> Bool {
    rows.count >= 2 && rows.allSatisfy { row in
        let text = row.text.trimmed
        return SPACES.split(text).count <= 3 && text.first?.isUppercase == true && !END.containsMatch(in: text)
    }
}

/// Tells whether a picture, given as small gray cells, differs from the last changed one.
public final class ChangeWatch {
    private let threshold: Float
    private var last: [Float]?
    public init(threshold: Float = 10) { self.threshold = threshold }

    public func changed(_ cells: [Float]) -> Bool {
        // the largest difference is used: one new word barely moves the average
        if let old = last, old.count == cells.count, cells.indices.allSatisfy({ abs(cells[$0] - old[$0]) < threshold }) {
            return false
        }
        last = cells
        return true
    }

    public func forget() { last = nil }
}
