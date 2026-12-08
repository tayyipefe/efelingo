// SPDX-License-Identifier: AGPL-3.0-only
// The lesson book of this iPhone and the Turkish meanings of its words, as LessonBook.of() and Dictionary.kt on the
// Android phone. Meanings come from Apple's translation inside the phone when it can; else from Gemini, only when the
// person chose Gemini (those words are already in the lines that went to it). Nothing of the book leaves the phone.
import AVFoundation
import EfelingoCore
import Foundation
import SwiftUI

final class Lessons: ObservableObject {
    static let shared = Lessons()

    enum Lookup: Equatable { case idle, working, noTranslator }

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
    /// Set by a touched evening reminder or the home screen box: the Öğren page opens "Kelime sına".
    @Published var askQuiz = false
    /// Set when the day's goal is met for the first time with the reminder off: the quiz asks about it once.
    @Published var offerReminder = false

    private let settings = Settings()
    private let worker = DispatchQueue(label: "lessons-words")
    private let lock = NSLock()
    private var asked = Set<String>()
    private let voice = AVSpeechSynthesizer()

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
        LessonBook.lastWords(english).map { Word(word: $0, meaning: book.meaning($0)) }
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

    /// Looks these words up, when the book has no meaning for them yet.
    func want(_ keys: [String]) {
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
