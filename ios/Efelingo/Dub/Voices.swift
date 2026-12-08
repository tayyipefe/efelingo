// SPDX-License-Identifier: AGPL-3.0-only
// Dublaj on the iPhone: the Turkish of the spoken lines read aloud by the iPhone's own Turkish voice or by Google's speech
// model with the player's own key (only the Turkish text goes there). See Voices.kt on the Android phone.
import AVFoundation
import EfelingoCore
import Foundation

/// The sound plays over the game and lowers other apps while it speaks.
private func speaking() {
    try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
    try? AVAudioSession.sharedInstance().setActive(true)
}

/// The iPhone's own Turkish voice: free and without internet, a little robotic.
final class DeviceVoice {
    private let synthesizer = AVSpeechSynthesizer()
    private let voices: [AVSpeechSynthesisVoice]

    /// Whether this iPhone has a Turkish voice at all, for the Dublaj page.
    static var hasTurkish: Bool { AVSpeechSynthesisVoice.speechVoices().contains { $0.language.hasPrefix("tr") } }

    init() {
        voices = AVSpeechSynthesisVoice.speechVoices().filter { $0.language.hasPrefix("tr") }.sorted { $0.identifier < $1.identifier }
    }

    func say(_ text: String, voice: Int, speed: Float) {
        DispatchQueue.main.async { [self] in
            speaking()
            let utterance = AVSpeechUtterance(string: text)
            utterance.voice = voices.isEmpty ? AVSpeechSynthesisVoice(language: "tr-TR") : voices[voice % voices.count]
            utterance.pitchMultiplier = DubText.pitch(voice)
            utterance.rate = min(AVSpeechUtteranceMaximumSpeechRate, AVSpeechUtteranceDefaultSpeechRate * speed)
            synthesizer.stopSpeaking(at: .immediate)
            synthesizer.speak(utterance)
        }
    }

    func stop() {
        DispatchQueue.main.async { [self] in synthesizer.stopSpeaking(at: .immediate) }
    }
}

enum SpeechProblem: Error { case refused(Int, String), noSound }

/// Google's speech model with the player's own key. The key never goes to the log.
final class GeminiVoice {
    /// A sound asked for, and those who wait for it.
    private final class Pending {
        var result: Result<Data, Error>?
        var waiting: [(Result<Data, Error>) -> Void] = []
    }

    private let key: String
    private let work = DispatchQueue(label: "dub-google", attributes: .concurrent)
    private let lock = NSLock()
    private var ready: [(key: String, pending: Pending)] = []
    /// Goes up with every line: what was playing stops, and a sound that comes late is not played.
    private var turn = 0
    private var model = 0
    private var keepOff = true
    /// Only the main thread touches the player.
    private var player: AVAudioPlayer?

    init(key: String) { self.key = key }

    /// Starts asking for the sound of a line, so that it is there when the line is shown.
    func prepare(_ text: String, voice: String) {
        lock.lock()
        _ = pending(text, voice)
        lock.unlock()
    }

    /// Plays a line and stops the one before; failed hears Google's verdict when it gave no sound, played that it did.
    func play(_ text: String, voice: String, speed: Float, failed: @escaping (String) -> Void, played: @escaping () -> Void) {
        lock.lock()
        turn += 1
        let mine = turn
        let asked = pending(text, voice)
        let done: (Result<Data, Error>) -> Void = { [weak self] result in
            DispatchQueue.main.async {
                guard let self, self.current(mine) else { return }
                switch result {
                case .success(let wave):
                    self.start(wave, speed: speed)
                    played()
                case .failure(let problem):
                    failed(GeminiVoice.verdict(problem))
                }
            }
        }
        if let result = asked.result { lock.unlock(); done(result); return }
        asked.waiting.append(done)
        lock.unlock()
        DispatchQueue.main.async { [weak self] in self?.player?.stop() }
    }

    func stop() {
        lock.lock()
        turn += 1
        lock.unlock()
        DispatchQueue.main.async { [weak self] in self?.player?.stop() }
    }

    private func current(_ mine: Int) -> Bool {
        lock.lock(); defer { lock.unlock() }
        return turn == mine
    }

    private func start(_ wave: Data, speed: Float) {
        player?.stop()
        guard let next = try? AVAudioPlayer(data: wave) else { return }
        speaking()
        next.enableRate = true
        next.rate = speed
        next.prepareToPlay()
        next.play()
        player = next
    }

    /// The asking of a line, started once; the lock is held.
    private func pending(_ text: String, _ voice: String) -> Pending {
        let name = "\(voice)|\(text)"
        if let found = ready.first(where: { $0.key == name }) { return found.pending }
        let asked = Pending()
        ready.append((name, asked))
        if ready.count > 6 { ready.removeFirst() }
        work.async { [weak self] in
            guard let self else { return }
            let result = Result { try self.fetch(text, voice) }
            self.lock.lock()
            asked.result = result
            let waiting = asked.waiting
            asked.waiting = []
            self.lock.unlock()
            waiting.forEach { $0(result) }
        }
        return asked
    }

    /// The WAV of a line; a model that is not there hands over to the next.
    private func fetch(_ text: String, _ voice: String) throws -> Data {
        while true {
            lock.lock()
            let name = GeminiSpeech.MODELS[min(model, GeminiSpeech.MODELS.count - 1)]
            let keep = keepOff
            lock.unlock()
            var request = URLRequest(url: URL(string: GeminiSpeech.ADDRESS)!, timeoutInterval: 10)
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.setValue(key, forHTTPHeaderField: "x-goog-api-key")
            request.httpBody = GeminiSpeech.body(text, voice: voice, model: name, keepOff: keep)
            let (data, status) = try send(request)
            if status == 200 {
                guard let sound = GeminiSpeech.audio(data) else { throw SpeechProblem.noSound }
                return GeminiSpeech.wave(GeminiSpeech.pcm(sound))
            }
            let start = String(decoding: data.prefix(4096), as: UTF8.self)
            lock.lock()
            let next = status == 404 && model < GeminiSpeech.MODELS.count - 1
            if next { model += 1 }
            let unkept = status == 400 && keepOff && start.contains("store")
            if unkept { keepOff = false }
            lock.unlock()
            if !next && !unkept { throw SpeechProblem.refused(status, start) }
        }
    }

    static func verdict(_ problem: Error) -> String {
        switch problem {
        case SpeechProblem.refused(let status, let body): return GeminiSpeech.verdict(status: status, body: body)
        case EngineProblem.unreachable: return GeminiSpeech.verdict(status: nil, body: "")
        default: return "other"
        }
    }
}

/// Reads the Turkish of the spoken lines aloud, as chosen on the Dublaj page.
final class Dubber {
    private let many: Bool
    private let speed: Float
    private let device = DeviceVoice()
    private let google: GeminiVoice?
    /// What Google's voice answered (GeminiSpeech's verdict), for the Dublaj page.
    private let heard: (String) -> Void

    init(settings: Settings, heard: @escaping (String) -> Void = { _ in }) {
        many = settings.dubVoices != "one"
        speed = settings.dubFast ? 1.25 : 1
        let key = settings.geminiKey
        google = settings.dub == DubText.GOOGLE && !key.isEmpty ? GeminiVoice(key: key) : nil
        self.heard = heard
    }

    /// Asks Google for the sound as soon as the Turkish is there; the iPhone's voice needs nothing ahead.
    func prepare(_ turkish: String, speaker: String?) {
        guard let google, let line = DubText.line(turkish, speaker: speaker) else { return }
        google.prepare(line.words, voice: googleVoice(line.who))
    }

    /// Says a line at once; the one being said stops. Only the subtitle is said, in the voice of whoever says it.
    func say(_ turkish: String, speaker: String?) {
        guard let line = DubText.line(turkish, speaker: speaker) else { return }
        let words = line.words
        let own = DubText.voice(line.who, count: DubText.DEVICE_VOICES, many: many)
        guard let google else { device.say(words, voice: own, speed: speed); return }
        device.stop()
        google.play(words, voice: googleVoice(line.who), speed: speed, failed: { [device, speed, heard] verdict in
            heard(verdict)
            device.say(words, voice: own, speed: speed)
        }, played: { [heard] in heard("works") })
    }

    func stop() {
        google?.stop()
        device.stop()
    }

    private func googleVoice(_ speaker: String?) -> String {
        GeminiSpeech.VOICES[DubText.voice(speaker, count: GeminiSpeech.VOICES.count, many: many)]
    }
}
