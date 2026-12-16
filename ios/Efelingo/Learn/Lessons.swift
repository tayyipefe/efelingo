// SPDX-License-Identifier: AGPL-3.0-only
// The lesson book of this iPhone and the Turkish meanings of its words, as LessonBook.of() and Dictionary.kt on the
// Android phone. With the English teacher chosen (Gemini, the player's own key), whole lines go to it a few at a time
// and it gives each word's meaning in its line. Otherwise, or while it cannot be reached, meanings come from Apple's
// translation inside the phone when it can; else from Gemini, only when the person chose Gemini as the translator
// (those words are already in the lines that went to it).
import AVFoundation
import EfelingoCore
import Foundation
import SwiftUI

final class Lessons: ObservableObject {
    static let shared = Lessons()

    enum Lookup: Equatable { case idle, working, noTranslator }
    /// Where the meanings come from now.
    enum Source: Equatable { case phone, teacher, teacherAway }

    /// A word to learn of a line, with its Turkish when known.
    struct Word: Hashable {
        let word: String
        let meaning: String?
    }

    let book: LessonBook
    /// The streak, the daily goal and the points, next to the book on this iPhone.
    let progress: LearnProgress
    /// Grows at every change of the book, so the screens draw again.
    @Published private(set) var changes = 0
    @Published private(set) var lookup = Lookup.idle
    /// True while the teacher has lines to read.
    @Published private(set) var teaching = false
    /// True while the Öğren page is on the screen: the teacher does not wait for the subtitles then.
    var open = false
    /// True while the game is being read; set by the app.
    var reading: () -> Bool = { false }
    /// Set by a touched evening reminder or the home screen box: the Öğren page opens "Kelime sına".
    @Published var askQuiz = false
    /// Set by Öğren's "Oyuna dön" (on the page or at the end of a round): the Başla page, with the game, comes back.
    @Published var askGame = false
    /// Set when the day's goal is met for the first time with the reminder off: the quiz asks about it once.
    @Published var offerReminder = false

    private let settings = Settings()
    private let worker = DispatchQueue(label: "lessons-words")
    private let lock = NSLock()
    private var asked = Set<String>()
    private let voice = AVSpeechSynthesizer()
    private let queue = TeachQueue()
    private let teacherWorker = DispatchQueue(label: "lessons-teacher")
    private var teacherBusy = false

    private init() {
        let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        book = LessonBook(file: folder.appendingPathComponent("lessons.json"))
        progress = LearnProgress(file: folder.appendingPathComponent("progress.json"))
    }

    /// A line the game said with its Turkish (from any thread); its words are looked up.
    func record(english: String, turkish: String, game: String = "") {
        guard book.record(english, turkish, game: game) else { return }
        want(LessonBook.lastWords(english))
        changed()
    }

    /// The words to learn of a line, with their meanings when known. Only reads: a screen asks for the missing ones
    /// with want() once per line, never while it draws (a failed lookup would make it draw and ask again and again).
    func words(of english: String) -> [Word] {
        let line = book.lineOf(english)
        return LessonBook.lastWords(english).map { key in
            Word(word: key, meaning: line.flatMap { book.meaningIn($0, key) } ?? book.meaning(key))
        }
    }

    /// The meanings of a line's words: the teacher reads the line when it is chosen, else the words are looked up.
    func wantWords(of english: String) {
        if let line = book.lineOf(english), !line.checked { study([line]) } else { want(LessonBook.lastWords(english)) }
    }

    /// Looks up the words of the book that still have no meaning (for example after a lookup without internet).
    func catchUp() {
        want(book.undefined(60))
    }

    /// An exercise answered: the word's box, the points and the day's goal; a goal met just now and a new badge give
    /// the words to cheer with. The evening reminders and the home screen box are set again, as they carry the streak.
    /// The first goal met while the reminder is off asks once whether to turn it on.
    @discardableResult
    func answer(_ word: String, right: Bool) -> String? {
        let learned = book.answer(word, right: right)
        let before = progress.goalMetToday()
        progress.answered(right: right, learned: learned)
        let goalMet = !before && progress.goalMetToday()
        let fresh = Badges.fresh(badgeStats(), kept: progress.badges())
        if !fresh.isEmpty { progress.keep(fresh.map(\.id)) }
        EveningReminder.update()
        HomeBox.update(progress)
        if goalMet && Reminder.offer(on: settings.remind, asked: settings.remindAsked) {
            settings.remindAsked = true
            DispatchQueue.main.async { [self] in offerReminder = true }
        }
        changed()
        let said = [goalMet ? "Günlük hedef tamam! Seri: \(progress.today().streak) gün." : nil,
                    fresh.isEmpty ? nil : LearnText.cheer(fresh)].compactMap { $0 }
        return said.isEmpty ? nil : said.joined(separator: "  ")
    }

    /// What the badges are counted from: the longest streak, the learned words and the words met in the games.
    func badgeStats() -> Badges.Stats {
        let tally = book.tally()
        return Badges.Stats(best: progress.today().best, learned: tally.learned, met: tally.words)
    }

    /// The day's goal of right answers: 5, 10 or 20.
    var goal: Int {
        get { progress.goal }
        set {
            progress.goal = newValue
            EveningReminder.update()
            HomeBox.update(progress)
            changed()
        }
    }

    /// Whether the iPhone has an English voice for the listening exercise.
    var canSpeak: Bool { AVSpeechSynthesisVoice(language: "en-US") != nil }

    /// Whether the teacher is chosen for the meanings and there is a Gemini key.
    var teacherOn: Bool { settings.meanings == "gemini" && !settings.geminiKey.isEmpty }

    var source: Source { !teacherOn ? .phone : queue.paused() ? .teacherAway : .teacher }

    /// Meanings for these words, when the book has no sure one for them yet.
    func want(_ keys: [String]) {
        guard source == .teacher else { lookUp(keys); return }
        let lines = book.linesOf(book.unsure(keys))
        teach(lines)
        // a word whose every line was read already, or dropped, has only the phone left
        let covered = Set(lines.flatMap { LessonBook.keys($0.english) })
        lookUp(keys.filter { !covered.contains($0) })
    }

    /// These lines for the teacher, the first one first; their words from the phone when there is no teacher.
    func study(_ lines: [LessonBook.Line]) {
        let open = lines.filter { !$0.checked }
        if open.isEmpty { return }
        guard source == .teacher else {
            var seen = Set<String>()
            lookUp(open.flatMap { LessonBook.keys($0.english) }.filter { seen.insert($0).inserted })
            return
        }
        teach(open)
    }

    private func teach(_ lines: [LessonBook.Line]) {
        if lines.isEmpty { return }
        queue.want(lines.map(\.english))
        lock.lock()
        if teacherBusy || !queue.waiting() { lock.unlock(); return }
        teacherBusy = true
        lock.unlock()
        setTeaching(true)
        teacherWorker.async { [self] in teachAll() }
    }

    private func teachAll() {
        while true {
            let wait = queue.waitBefore(busy: reading() && !open)
            if wait > 0 { Thread.sleep(forTimeInterval: Double(wait) / 1000) }
            lock.lock()
            let batch = queue.next(TeachQueue.BATCH)
            if batch.isEmpty { teacherBusy = false }
            lock.unlock()
            if batch.isEmpty { break }
            guard teacherOn else {
                var seen = Set<String>()
                lookUp(batch.flatMap { LessonBook.keys($0) }.filter { seen.insert($0).inserted })
                continue
            }
            let lessons = batch.map { Teacher.Lesson($0, LessonBook.keys($0)) }
            queue.asked()
            do {
                for (lesson, study) in zip(lessons, try askTeacher(lessons)) {
                    if let study { book.teach(lesson.english, study.turkish, study.senses) }
                }
            } catch {
                logger.warning("öğretmen cevap vermedi: \(String(describing: error), privacy: .public)")
                lock.lock()
                queue.failed(batch, limit: { if case EngineProblem.refused(429) = error { return true }; return false }())
                teacherBusy = false
                lock.unlock()
                var seen = Set<String>()
                lookUp(lessons.flatMap(\.keys).filter { seen.insert($0).inserted })
                setTeaching(false)
                changed()
                return
            }
            changed()
        }
        setTeaching(false)
        changed()
    }

    /// One question to the teacher with the player's own key; only the lines' text and the game's name go there.
    private func askTeacher(_ lessons: [Teacher.Lesson]) throws -> [Teacher.Study?] {
        var request = URLRequest(url: URL(string: GeminiRequest.URL_TEXT)!, timeoutInterval: 30)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue(settings.geminiKey, forHTTPHeaderField: "x-goog-api-key")
        request.httpBody = Teacher.body(lessons, game: Games.shared.current.game)
        let (data, status) = try send(request)
        if status != 200 { throw EngineProblem.refused(status) }
        return try Teacher.parse(data, lessons)
    }

    private func setTeaching(_ on: Bool) {
        DispatchQueue.main.async { [self] in if teaching != on { teaching = on } }
    }

    /// Looks these words up with the phone's translator, when the book has no meaning for them yet.
    private func lookUp(_ keys: [String]) {
        lock.lock()
        let needed = book.missing(keys).filter { asked.insert($0).inserted }
        lock.unlock()
        guard !needed.isEmpty else { return }
        worker.async { [self] in
            guard let engine = engine() else {
                forget(needed)
                setLookup(.noTranslator)
                return
            }
            setLookup(.working)
            var defined = 0
            for start in stride(from: 0, to: needed.count, by: 20) {
                let part = Array(needed[start..<min(start + 20, needed.count)])
                do {
                    let answers = try engine.translate(part)
                    for (key, answer) in zip(part, answers) {
                        if let answer {
                            book.define(key, answer)
                            defined += 1
                        }
                    }
                } catch {
                    logger.warning("kelime anlamı alınamadı: \(String(describing: error), privacy: .public)")
                }
                forget(part)
            }
            setLookup(.idle)
            if defined > 0 { changed() }
        }
    }

    /// The translator for words: the chosen one, else Apple's inside the phone; nil when there is none.
    private func engine() -> Engine? {
        let gemini = settings.translator == "gemini" && !settings.geminiKey.isEmpty
        if AppleEngine.supported && !gemini {
            DispatchQueue.main.sync { AppleEngine.open() }
            return AppleEngine(kept: true)
        }
        return gemini ? GeminiEngine(key: settings.geminiKey, pack: { Games.shared.current }) : nil
    }

    private func forget(_ keys: [String]) {
        lock.lock()
        asked.subtract(keys)
        lock.unlock()
    }

    private func setLookup(_ state: Lookup) {
        DispatchQueue.main.async { [self] in if lookup != state { lookup = state } }
    }

    func changed() {
        DispatchQueue.main.async { [self] in changes += 1 }
    }

    func clear() {
        book.clear()
        progress.clear()
        EveningReminder.update()
        HomeBox.update(progress)
        changed()
    }

    /// The Anki file in a temporary folder, ready to be shared; nil when no word has a meaning yet.
    func ankiFile() -> URL? {
        let cards = book.cards()
        guard !cards.isEmpty else { return nil }
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("Efelingo-kelimeler.txt")
        do {
            try AnkiFile.write(cards).write(to: url, atomically: true, encoding: .utf8)
            return url
        } catch {
            return nil
        }
    }

    /// Says an English word or line aloud.
    func speak(_ text: String) {
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(language: "en-US")
        utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.9
        voice.stopSpeaking(at: .immediate)
        voice.speak(utterance)
    }
}
