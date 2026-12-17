// SPDX-License-Identifier: AGPL-3.0-only
// The engines that translate on the iPhone: Apple's own translation inside the phone (iOS 18 and later) and Google's
// Gemini with the player's own key (only text goes there, never a picture). See Engines.kt on the Android phone.
import EfelingoCore
import Foundation
import SwiftUI
#if canImport(Translation)
import Translation
#endif

enum EngineProblem: Error { case refused(Int), unreachable, notReady }

/// Waits for an answer of the network on a background thread.
func send(_ request: URLRequest) throws -> (Data, Int) {
    let done = DispatchSemaphore(value: 0)
    var result: (Data, Int)?
    let task = URLSession.shared.dataTask(with: request) { data, response, _ in
        if let data, let http = response as? HTTPURLResponse { result = (data, http.statusCode) }
        done.signal()
    }
    task.resume()
    if done.wait(timeout: .now() + request.timeoutInterval + 1) == .timedOut {
        task.cancel()
        throw EngineProblem.unreachable
    }
    guard let result else { throw EngineProblem.unreachable }
    return result
}

/// Google's Gemini with the player's own key. The key never goes to the log.
final class GeminiEngine: Engine {
    let name = "Gemini"
    private let key: String
    /// The game chosen now: its names are not translated, its terms are.
    private let pack: () -> GamePack

    init(key: String, pack: @escaping () -> GamePack) {
        self.key = key
        self.pack = pack
    }

    func translate(_ texts: [String]) throws -> [String?] { try translate(texts, context: []) }

    func translate(_ texts: [String], context: [String]) throws -> [String?] {
        var request = URLRequest(url: URL(string: GeminiRequest.URL_TEXT)!, timeoutInterval: 9)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue(key, forHTTPHeaderField: "x-goog-api-key")
        request.httpBody = GeminiRequest.body(texts, pack: pack(), context: context)
        let (data, status) = try send(request)
        if status != 200 { throw EngineProblem.refused(status) }
        return try GeminiRequest.parse(data, count: texts.count)
    }
}

/// Apple's translation used the way the Android phone uses ML Kit: one sentence at a time, for PhoneEngine.
enum AppleMachine {
    static func translate(_ text: String) throws -> String {
        guard let answer = try AppleEngine(kept: false).translate([text]).first ?? nil else { throw EngineProblem.unreachable }
        return answer
    }
}

/// An engine that only stands in for the chosen one: its answers are not kept.
final class Unkept: Engine {
    let name = ROUGH
    private let engine: Engine

    init(_ engine: Engine) { self.engine = engine }

    func translate(_ texts: [String]) throws -> [String?] { try engine.translate(texts) }
}

/// Apple's translation inside the iPhone (iOS 18 and later). Its session lives in a SwiftUI view (AppleTranslationHost);
/// the engine hands it texts and waits for the answer.
final class AppleEngine: Engine {
    let name: String

    /// kept: its answers go to the memory (it is the chosen engine); a stand-in after another engine is not kept.
    init(kept: Bool) { name = kept ? "Telefon" : ROUGH }

    func translate(_ texts: [String]) throws -> [String?] {
        #if canImport(Translation)
        if #available(iOS 18.0, *) {
            return try AppleTranslation.shared.translate(texts)
        }
        #endif
        throw EngineProblem.notReady
    }

    static var supported: Bool {
        #if canImport(Translation)
        if #available(iOS 18.0, *) { return true }
        #endif
        return false
    }

    /// Asks for the session (and the Turkish language the first time); on the main thread.
    static func open() {
        #if canImport(Translation)
        if #available(iOS 18.0, *) { AppleTranslation.shared.open() }
        #endif
    }
}

#if canImport(Translation)
@available(iOS 18.0, *)
final class AppleTranslation: ObservableObject {
    static let shared = AppleTranslation()

    private final class Job {
        let texts: [String]
        var answer: Result<[String?], Error>?
        let done = DispatchSemaphore(value: 0)
        init(_ texts: [String]) { self.texts = texts }
    }

    @Published var configuration: TranslationSession.Configuration?
    private let lock = NSLock()
    private var jobs: [Job] = []
    private var waiting: CheckedContinuation<Void, Never>?
    private(set) var ready = false

    /// Opens the session: English to Turkish. The first time the system asks to download the Turkish language.
    func open() {
        if configuration == nil {
            configuration = TranslationSession.Configuration(source: Locale.Language(identifier: "en"),
                                                             target: Locale.Language(identifier: "tr"))
        }
    }

    /// Runs inside the view's translation task for as long as the view stands.
    func serve(_ session: TranslationSession) async {
        do {
            try await session.prepareTranslation()
        } catch {
            logger.warning("Apple çevirisi hazırlanamadı: \(error.localizedDescription, privacy: .public)")
        }
        lock.lock()
        ready = true
        lock.unlock()
        while !Task.isCancelled {
            guard let job = await nextJob() else { continue }
            do {
                let responses = try await session.translations(from: job.texts.map { TranslationSession.Request(sourceText: $0) })
                job.answer = .success(responses.map { $0.targetText })
            } catch {
                job.answer = .failure(error)
            }
            job.done.signal()
        }
        lock.lock()
        ready = false
        lock.unlock()
    }

    private func nextJob() async -> Job? {
        lock.lock()
        if !jobs.isEmpty {
            let job = jobs.removeFirst()
            lock.unlock()
            return job
        }
        lock.unlock()
        await withCheckedContinuation { (continuation: CheckedContinuation<Void, Never>) in
            lock.lock()
            if jobs.isEmpty {
                waiting = continuation
                lock.unlock()
            } else {
                lock.unlock()
                continuation.resume()
            }
        }
        return nil
    }

    /// From a background thread: the texts in Turkish, waiting at most 10 s.
    func translate(_ texts: [String]) throws -> [String?] {
        let job = Job(texts)
        lock.lock()
        guard ready else {
            lock.unlock()
            throw EngineProblem.notReady
        }
        jobs.append(job)
        let wake = waiting
        waiting = nil
        lock.unlock()
        wake?.resume()
        if job.done.wait(timeout: .now() + 10) == .timedOut { throw EngineProblem.unreachable }
        switch job.answer {
        case let .success(list)?: return list
        case let .failure(error)?: throw error
        case nil: throw EngineProblem.unreachable
        }
    }
}

/// Keeps Apple's translation session alive while the app runs.
struct AppleTranslationHost: ViewModifier {
    @ViewBuilder
    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content.modifier(Hosting())
        } else {
            content
        }
    }

    @available(iOS 18.0, *)
    private struct Hosting: ViewModifier {
        @ObservedObject private var translation = AppleTranslation.shared

        func body(content: Content) -> some View {
            content.translationTask(translation.configuration) { session in
                await translation.serve(session)
            }
        }
    }
}
#else
struct AppleTranslationHost: ViewModifier {
    func body(content: Content) -> some View { content }
}
#endif
