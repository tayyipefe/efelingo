// SPDX-License-Identifier: AGPL-3.0-only
// The game's lines and their words, kept on this phone to learn English from: each word has its Turkish meaning and a
// box that says how well it is known, as on flash cards. The meaning comes from the translator, a word on its own, or
// from the English teacher (Gemini, see Teacher), who reads the whole line: a line it checked has a right Turkish and
// each word's meaning in that line (Sense), and those meanings are "sure". See LessonBook.kt on Android.
import Foundation

public final class LessonBook {
    /// What a word means in one line: its Turkish there, its dictionary form, its kind (isim, fiil…) and a short note.
    public struct Sense: Equatable {
        public let meaning: String
        public let base: String
        public let kind: String
        public let note: String

        public init(_ meaning: String, _ base: String = "", _ kind: String = "", _ note: String = "") {
            self.meaning = meaning
            self.base = base
            self.kind = kind
            self.note = note
        }
    }

    public struct Line: Equatable {
        public let english: String
        public let turkish: String
        public let game: String
        public let at: Int64
        /// The teacher read this line: its Turkish and `senses` are its.
        public let checked: Bool
        public let senses: [String: Sense]

        public init(english: String, turkish: String, game: String, at: Int64, checked: Bool = false, senses: [String: Sense] = [:]) {
            self.english = english
            self.turkish = turkish
            self.game = game
            self.at = at
            self.checked = checked
            self.senses = senses
        }
    }

    public struct Token: Equatable {
        public let text: String
        /// The word to learn; nil for little words and names.
        public let key: String?
    }

    public struct Quiz: Equatable {
        public let word: String
        public let line: Line
        public let options: [String]
        public let answer: Int
    }

    /// A word and its Turkish, for the matching exercise.
    public struct Pair: Equatable {
        public let word: String
        public let meaning: String

        public init(word: String, meaning: String) {
            self.word = word
            self.meaning = meaning
        }
    }

    public struct Tally: Equatable {
        public let lines: Int
        public let words: Int
        public let learned: Int

        public init(lines: Int, words: Int, learned: Int) {
            self.lines = lines
            self.words = words
            self.learned = learned
        }
    }

    /// A word for Anki: its Turkish, and the last line of the game it came in with that line's Turkish.
    public struct Card: Equatable {
        public let word: String
        public let meaning: String
        public let english: String
        public let turkish: String
        /// The teacher's dictionary form, when it is not the word itself, and its kind.
        public let base: String
        public let kind: String

        public init(word: String, meaning: String, english: String, turkish: String, base: String = "", kind: String = "") {
            self.word = word
            self.meaning = meaning
            self.english = english
            self.turkish = turkish
            self.base = base
            self.kind = kind
        }
    }

    private final class Word {
        var seen = 0
        var box = 0
        var due: Int64 = 0
        var asked = 0
        /// nil: not asked of the translator yet; "": the translator gave no meaning (a name, a made-up word).
        var meaning: String?
        /// The meaning is the teacher's, which the phone's does not take the place of.
        var sure = false
    }

    public static let MOST_LINES = 400
    public static let MOST_WORDS = 3000
    /// A line read again within this time, longer and with the last one's letters first, grew from it.
    public static let GROWS_WITHIN: Int64 = 60_000
    /// Letters the start of a grown line needs, so that "Yes." and "Yes, sir." stay two lines.
    public static let GROWN_FROM = 8
    public static let LEARNED = 3
    /// How long a word waits in each box before it is asked again: now, 10 minutes, 1, 3, 7 and 21 days.
    public static let WAITS: [Int64] = [0, 10 * 60_000, 86_400_000, 3 * 86_400_000, 7 * 86_400_000, 21 * 86_400_000]

    private let file: URL?
    private let clock: () -> Int64
    private let lock = NSLock()
    private var lineList: [Line] = []
    private var order: [String] = []
    private var words: [String: Word] = [:]
    private var heard = Set<String>()

    public init(file: URL?, clock: @escaping () -> Int64 = { Int64(Date().timeIntervalSince1970 * 1000) }) {
        self.file = file
        self.clock = clock
        load()
    }

    private func locked<T>(_ work: () -> T) -> T {
        lock.lock()
        defer { lock.unlock() }
        return work()
    }

    /// Keeps a line the game said with its Turkish; false when nothing changed or it has no word to learn. A newer
    /// Turkish of a kept line takes the old one's place, and so does a line that grew from the last one.
    @discardableResult
    public func record(_ english: String, _ turkish: String, game: String = "") -> Bool {
        locked {
            let en = splitSpeaker(english.trimmed).body.trimmed
            let tr = splitSpeaker(turkish.trimmed).body.trimmed
            let keys = Self.keys(en)
            if tr.isEmpty || keys.isEmpty { return false }
            let key = squeeze(en)
            if heard.contains(key) {
                // the same line again: its newer Turkish (the answer to the whole line, or a better one) is kept
                // the teacher's Turkish is kept: it read the whole line
                guard let at = lineList.lastIndex(where: { squeeze($0.english) == key }), !lineList[at].checked,
                      squeeze(lineList[at].turkish) != squeeze(tr) else { return false }
                let old = lineList[at]
                lineList[at] = Line(english: old.english, turkish: tr, game: old.game, at: old.at)
                save()
                return true
            }
            let last = lineList.last
            let start = last.map { squeeze($0.english) } ?? ""
            let lately = last.map { clock() - $0.at < Self.GROWS_WITHIN } ?? false
            // a piece of the last line read once more is no line of its own
            if lately && key.count < start.count && start.hasPrefix(key) { return false }
            if let last, lately, start.count >= Self.GROWN_FROM, key.count > start.count, key.hasPrefix(start) {
                // the line grew on the screen ("Stay close to the" → "Stay close to the ship."): it takes its start's place
                let before = Set(Self.keys(last.english))
                lineList[lineList.count - 1] = Line(english: en, turkish: tr, game: game, at: last.at)
                heard.remove(start)
                heard.insert(key)
                for word in keys where !before.contains(word) { self.word(word).seen += 1 }
                if words.count > Self.MOST_WORDS { forgetRareWords() }
                save()
                return true
            }
            heard.insert(key)
            lineList.append(Line(english: en, turkish: tr, game: game, at: clock()))
            while lineList.count > Self.MOST_LINES { heard.remove(squeeze(lineList.removeFirst().english)) }
            for key in keys { word(key).seen += 1 }
            if words.count > Self.MOST_WORDS { forgetRareWords() }
            save()
            return true
        }
    }

    public func lines() -> [Line] { locked { lineList } }

    /// The Turkish meaning of a word, when the translator gave one.
    public func meaning(_ key: String) -> String? { locked { meaningOf(key) } }

    private func meaningOf(_ key: String) -> String? {
        guard let meaning = words[key]?.meaning, !meaning.isEmpty else { return nil }
        return meaning
    }

    /// What a word means in this line: the teacher's meaning there, else the word's own.
    public func meaningIn(_ line: Line, _ key: String) -> String? { locked { meaningIn(line, key, locked: ()) } }

    private func meaningIn(_ line: Line, _ key: String, locked: Void) -> String? {
        if let sense = line.senses[key], !sense.meaning.isEmpty { return sense.meaning }
        return meaningOf(key)
    }

    /// The teacher's word on a word of this line, when it read the line.
    public func sense(_ line: Line, _ key: String) -> Sense? { line.senses[key] }

    /// The translator's answer for one word; an answer that is the word itself (a name, a made-up word) means none.
    /// A meaning the teacher gave stays.
    public func define(_ key: String, _ answer: String) {
        locked {
            guard let word = words[key], !word.sure else { return }
            let meaning = Self.plain(answer)
            word.meaning = meaning.lowercased() == key || meaning.trimmed.isEmpty ? "" : meaning
            save()
        }
    }

    /// The teacher's answer for a line: its Turkish (a blank one keeps the old) and what its words mean in it. A word
    /// without a sure meaning takes the one it has here; false when the book has no such line.
    @discardableResult
    public func teach(_ english: String, _ turkish: String, _ senses: [String: Sense]) -> Bool {
        locked {
            let key = squeeze(splitSpeaker(english.trimmed).body)
            let own = Set(Self.keys(english))
            var kept: [String: Sense] = [:]
            for (word, s) in senses where own.contains(word) { kept[word] = Sense(Self.plain(s.meaning), s.base, s.kind, s.note) }
            var found = false
            for i in lineList.indices where squeeze(lineList[i].english) == key {
                let line = lineList[i]
                let tr = turkish.trimmed
                lineList[i] = Line(english: line.english, turkish: tr.isEmpty ? line.turkish : tr, game: line.game, at: line.at,
                                   checked: true, senses: kept)
                found = true
            }
            if !found { return false }
            for (word, sense) in kept {
                guard let known = words[word] else { continue }
                if known.sure, let meaning = known.meaning, !meaning.isEmpty { continue }
                known.meaning = sense.meaning
                known.sure = true
            }
            save()
            return true
        }
    }

    /// Lines the teacher did not read yet, the newest first.
    public func unchecked(_ count: Int) -> [Line] { locked { Array(lineList.reversed().filter { !$0.checked }.prefix(count)) } }

    /// For each of these words its last line the teacher did not read, each line once, in the book's order.
    public func linesOf(_ keys: [String]) -> [Line] {
        locked {
            let wanted = Set(keys)
            var last: [String: Int] = [:]
            for (n, line) in lineList.enumerated() where !line.checked {
                for key in Self.keys(line.english) where wanted.contains(key) { last[key] = n }
            }
            return Set(last.values).sorted().map { lineList[$0] }
        }
    }

    /// The kept line with this English, whatever its marks.
    public func lineOf(_ english: String) -> Line? {
        locked {
            let key = squeeze(splitSpeaker(english.trimmed).body)
            return lineList.last { squeeze($0.english) == key }
        }
    }

    /// Of these words, the ones in the book without the teacher's meaning.
    public func unsure(_ keys: [String]) -> [String] { locked { keys.filter { words[$0].map { !$0.sure } ?? false } } }

    /// Words still without a meaning, the most seen first.
    public func undefined(_ count: Int) -> [String] {
        locked { Array(stableSorted(order.filter { words[$0]?.meaning == nil }) { words[$0]!.seen > words[$1]!.seen }.prefix(count)) }
    }

    /// Of these words, the ones in the book the translator was not asked about yet.
    public func missing(_ keys: [String]) -> [String] {
        locked { keys.filter { key in words[key].map { $0.meaning == nil } ?? false } }
    }

    /// A right answer puts the word in the next box, which waits longer; a wrong one puts it back to the first.
    /// True when this answer made the word a learned one.
    @discardableResult
    public func answer(_ key: String, right: Bool) -> Bool {
        locked {
            guard let word = words[key] else { return false }
            word.asked += 1
            let before = word.box
            word.box = right ? min(word.box + 1, Self.WAITS.count - 1) : 0
            word.due = clock() + Self.WAITS[word.box]
            save()
            return before < Self.LEARNED && word.box >= Self.LEARNED
        }
    }

    /// Five words to match with their meanings, all meanings different: the words answered wrong or due again first,
    /// then the most seen new ones, then those due soonest. Nil while fewer than four words have a meaning.
    public func pairs<R: RandomNumberGenerator>(_ random: inout R, count: Int = 5) -> [Pair]? {
        lock.lock()
        defer { lock.unlock() }
        let now = clock()
        func rank(_ key: String) -> (Int, Int, Int, Int64) {
            let w = words[key]!
            let turn = w.asked > 0 && w.due <= now ? 0 : w.asked == 0 ? 1 : 2
            return (turn, w.box, -w.seen, w.due)
        }
        let ordered = stableSorted(askable()) { rank($0) < rank($1) }
        var picked: [Pair] = []
        var meanings = Set<String>()                  // so no meaning comes twice
        for key in ordered where picked.count < count {
            let meaning = meaningOf(key)!
            if meanings.insert(meaning).inserted { picked.append(Pair(word: key, meaning: meaning)) }
        }
        if picked.count < 4 { return nil }
        return picked.shuffled(using: &random)
    }

    /// How many words were heard for the first time at `since` or later.
    public func newWords(since: Int64) -> Int {
        locked {
            var first: [String: Int64] = [:]
            for line in lineList { for key in Self.keys(line.english) where first[key] == nil { first[key] = line.at } }
            return first.values.filter { $0 >= since }.count
        }
    }

    public func box(_ key: String) -> Int { locked { words[key]?.box ?? 0 } }
    public func due(_ key: String) -> Int64 { locked { words[key]?.due ?? 0 } }

    /// A word to ask with its line and four meanings to choose from: first a word answered wrong or due again, then
    /// the most seen new word, else the one due soonest; the words in `avoid` (just asked) only when there is no other.
    /// Nil while fewer than four words have a meaning.
    public func quiz<R: RandomNumberGenerator>(_ random: inout R, avoid: Set<String> = []) -> Quiz? {
        lock.lock()
        defer { lock.unlock() }
        let known = askable()
        if known.count < 4 { return nil }
        let lineOf = lastLines()
        let now = clock()
        let all = known.filter { lineOf[$0] != nil }
        let free = all.filter { !avoid.contains($0) }
        let asking = free.isEmpty ? all : free
        let again = asking.filter { words[$0]!.asked > 0 && words[$0]!.due <= now }
        let fresh = asking.filter { words[$0]!.asked == 0 }
        guard let pick = firstLeast(again, by: { (words[$0]!.box, words[$0]!.due) < (words[$1]!.box, words[$1]!.due) })
            ?? firstLeast(fresh, by: { words[$0]!.seen > words[$1]!.seen })
            ?? firstLeast(asking, by: { words[$0]!.due < words[$1]!.due }) else { return nil }
        let line = lineOf[pick]!
        let right = meaningIn(line, pick, locked: ())!
        // the word's other meanings would be right as well
        var seenMeanings: Set<String> = [right, meaningOf(pick) ?? right]
        let others = known.filter { $0 != pick }.compactMap { meaningOf($0) }.filter { seenMeanings.insert($0).inserted }
        let three = Array(others.shuffled(using: &random).prefix(3))
        if three.count < 3 { return nil }
        let options = (three + [right]).shuffled(using: &random)
        return Quiz(word: pick, line: line, options: options, answer: options.firstIndex(of: right)!)
    }

    /// The words heard most, with how many lines had them.
    public func frequent(_ count: Int) -> [(word: String, count: Int)] {
        locked {
            let most = stableSorted(order) { words[$0]!.seen > words[$1]!.seen }.prefix(count)
            return most.map { (word: $0, count: words[$0]!.seen) }
        }
    }

    /// The words heard most that are not among the most common English words (the notebook's "En çok geçenler").
    public func frequentFresh(_ count: Int) -> [(word: String, count: Int)] {
        Array(frequent(60).filter { !ReadPlausibility.COMMON.contains($0.word) }.prefix(count))
    }

    /// How many words have a meaning: the cards Anki would get.
    public func known() -> Int { locked { order.filter { meaningOf($0) != nil }.count } }

    /// Every word the translator gave a meaning for, in the order first heard, with its meaning in the line shown.
    public func cards() -> [Card] {
        locked {
            let last = lastLines()
            return order.compactMap { key in
                guard let meaning = meaningOf(key) else { return nil }
                guard let line = last[key] else { return Card(word: key, meaning: meaning, english: "", turkish: "") }
                let sense = line.senses[key]
                let base = sense.map { $0.base == key ? "" : $0.base } ?? ""
                return Card(word: key, meaning: meaningIn(line, key, locked: ()) ?? meaning, english: line.english,
                            turkish: line.turkish, base: base, kind: sense?.kind ?? "")
            }
        }
    }

    /// The words to ask, those with a meaning: only the sure ones once four are sure, so that the phone's guesses are
    /// not asked beside the teacher's.
    private func askable() -> [String] {
        let known = order.filter { meaningOf($0) != nil }
        let sure = known.filter { words[$0]!.sure }
        return sure.count >= 4 ? sure : known
    }

    /// Each word's last line, a line the teacher read before one it did not.
    private func lastLines() -> [String: Line] {
        var last: [String: Line] = [:]
        for line in lineList {
            for key in Self.keys(line.english) where line.checked || last[key]?.checked != true { last[key] = line }
        }
        return last
    }

    /// Lines, words, and words in the fourth box or later: answered right three times in a row.
    public func tally() -> Tally {
        locked { Tally(lines: lineList.count, words: order.count, learned: words.values.filter { $0.box >= Self.LEARNED }.count) }
    }

    public func clear() {
        locked {
            lineList.removeAll()
            order.removeAll()
            words.removeAll()
            heard.removeAll()
            if let file { try? FileManager.default.removeItem(at: file) }
        }
    }

    private func word(_ key: String) -> Word {
        if let word = words[key] { return word }
        let word = Word()
        words[key] = word
        order.append(key)
        return word
    }

    /// Many words seen once are dropped first, never one being learned.
    private func forgetRareWords() {
        let rare = stableSorted(order.filter { words[$0]!.asked == 0 }) { words[$0]!.seen < words[$1]!.seen }
            .prefix(words.count - Self.MOST_WORDS)
        let gone = Set(rare)
        for key in gone { words.removeValue(forKey: key) }
        order.removeAll { gone.contains($0) }
    }

    // MARK: the file (kept only on the phone)

    private struct SavedSense: Codable {
        let m: String
        let b: String
        let k: String
        let n: String
    }

    private struct SavedLine: Codable {
        let e: String
        let t: String
        let g: String
        let at: Int64
        /// Only for lines the teacher read; older files have neither.
        let c: Bool?
        let s: [String: SavedSense]?
    }

    private struct SavedWord: Codable {
        let k: String
        let n: Int
        let b: Int
        let d: Int64
        let a: Int
        let m: String?
        let u: Bool?
    }

    private struct Saved: Codable {
        let lines: [SavedLine]
        let words: [SavedWord]
    }

    private func load() {
        guard let file, let data = try? Data(contentsOf: file) else { return }
        // a broken file is started again rather than stopping the app
        guard let saved = try? JSONDecoder().decode(Saved.self, from: data) else { return }
        for line in saved.lines {
            lineList.append(Line(english: line.e, turkish: line.t, game: line.g, at: line.at, checked: line.c ?? false,
                                 senses: (line.s ?? [:]).mapValues { Sense($0.m, $0.b, $0.k, $0.n) }))
            heard.insert(squeeze(line.e))
        }
        for saved in saved.words where words[saved.k] == nil {
            let entry = word(saved.k)
            entry.seen = saved.n
            entry.box = saved.b
            entry.due = saved.d
            entry.asked = saved.a
            entry.meaning = saved.m
            entry.sure = saved.u ?? false
        }
    }

    private func save() {
        guard let file else { return }
        let saved = Saved(lines: lineList.map { line in
                              SavedLine(e: line.english, t: line.turkish, g: line.game, at: line.at, c: line.checked ? true : nil,
                                        s: line.senses.isEmpty ? nil : line.senses.mapValues { SavedSense(m: $0.meaning, b: $0.base, k: $0.kind, n: $0.note) })
                          },
                          words: order.map { key in
                              let w = words[key]!
                              return SavedWord(k: key, n: w.seen, b: w.box, d: w.due, a: w.asked, m: w.meaning, u: w.sure ? true : nil)
                          })
        guard let data = try? JSONEncoder().encode(saved) else { return }
        try? data.write(to: file, options: .atomic)
    }

    // MARK: words

    private static let MARKS = CharacterSet(charactersIn: ".!?,;:\"'")

    /// A meaning as the book keeps it: small letters, no marks around it.
    static func plain(_ text: String) -> String { turkishLower(text.trimmed.trimmingCharacters(in: MARKS).trimmed) }
    private static let WORD = try! NSRegularExpression(pattern: "[A-Za-z]+(?:'[A-Za-z]+)*")
    private static let SENTENCE_END = try! NSRegularExpression(pattern: "[.!?…][\"'”’)]*\\s*$")

    /// Little words that carry no meaning of their own to learn.
    private static let LITTLE: Set<String> = [
        "a", "an", "the", "and", "or", "but", "if", "so", "of", "to", "in", "on", "at", "by", "for", "from", "with", "as",
        "is", "am", "are", "was", "were", "be", "been", "being", "do", "does", "did", "have", "has", "had",
        "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them", "my", "your", "his", "its", "our",
        "their", "mine", "yours", "this", "that", "these", "those", "there", "here", "what", "who", "which", "when",
        "where", "why", "how", "not", "no", "yes", "oh", "ok", "okay", "ah", "uh", "um", "hmm", "hey", "yeah", "just",
        "very", "too", "all", "any", "some", "can", "could", "will", "would", "shall", "should", "may", "might", "must",
        "i'm", "you're", "he's", "she's", "it's", "we're", "they're", "i've", "you've", "we've", "they've", "i'll",
        "you'll", "he'll", "she'll", "we'll", "they'll", "i'd", "you'd", "he'd", "she'd", "we'd", "they'd", "don't",
        "doesn't", "didn't", "can't", "won't", "isn't", "aren't", "wasn't", "weren't", "hasn't", "haven't", "hadn't",
        "let's", "that's", "there's", "what's", "who's", "here's", "then", "than", "also", "s", "t", "ll", "re", "ve", "d",
    ]

    /// Every word of a line in order; `Token.key` is the word to learn, nil for little words and names.
    public static func tokens(_ english: String) -> [Token] {
        let text = english.replacingOccurrences(of: "’", with: "'").replacingOccurrences(of: "‘", with: "'")
        let shouted = !text.contains { $0.isLowercase }
        let whole = text as NSString
        return WORD.matches(in: text, range: NSRange(location: 0, length: whole.length)).map { match in
            let word = whole.substring(with: match.range)
            let key = word.lowercased()
            let before = whole.substring(to: match.range.location)
            let start = match.range.location == 0 || before.trimmed.isEmpty ||
                SENTENCE_END.firstMatch(in: before, range: NSRange(location: 0, length: (before as NSString).length)) != nil
            let name = !shouted && word.first!.isUppercase && !start && key != "i"
            return Token(text: word, key: name || LITTLE.contains(key) || key.count < 3 ? nil : key)
        }
    }

    /// The words to learn in a line, each once.
    public static func keys(_ english: String) -> [String] {
        var seen = Set<String>()
        return tokens(english).compactMap(\.key).filter { seen.insert($0).inserted }
    }

    /// The words to learn that are not among the most common English words.
    public static func fresh(_ english: String) -> [String] { keys(english).filter { !ReadPlausibility.COMMON.contains($0) } }

    /// Up to four words of a line to show with their meanings, the less common first (the notebook's "Son konuşma").
    public static func lastWords(_ english: String) -> [String] {
        var seen = Set<String>()
        return Array((fresh(english) + keys(english)).filter { seen.insert($0).inserted }.prefix(4))
    }
}

/// Sorted by `before`, keeping the first order among equals (as Kotlin's sortedBy).
private func stableSorted(_ keys: [String], by before: (String, String) -> Bool) -> [String] {
    keys.enumerated().sorted { a, b in
        if before(a.element, b.element) { return true }
        if before(b.element, a.element) { return false }
        return a.offset < b.offset
    }.map(\.element)
}

/// The first of the least by `before` (Kotlin's minWithOrNull; with a "greater" test, its maxByOrNull).
private func firstLeast(_ keys: [String], by before: (String, String) -> Bool) -> String? {
    var best: String?
    for key in keys where best == nil || before(key, best!) { best = key }
    return best
}

/// Lower case as in Turkish: I is ı and İ is i.
private func turkishLower(_ text: String) -> String {
    text.replacingOccurrences(of: "I", with: "ı").replacingOccurrences(of: "İ", with: "i").lowercased()
}

/// A random source that gives the same numbers for the same seed (SplitMix64), for tests and repeatable quizzes.
public struct SeededRandom: RandomNumberGenerator {
    private var state: UInt64

    public init(seed: UInt64) { state = seed }

    public mutating func next() -> UInt64 {
        state &+= 0x9E37_79B9_7F4A_7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
        z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
        return z ^ (z >> 31)
    }
}
