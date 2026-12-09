// SPDX-License-Identifier: AGPL-3.0-only
// Dublaj: what is said of a Turkish line and in which voice, and Google's speech model (Gemini TTS). The same as Dub.kt on
// the Android phone.
import Foundation

/// What is said of a line, and who says it (the name found in the English or in the Turkish).
public struct DubLine: Equatable {
    public let who: String?
    public let words: String

    public init(who: String?, words: String) {
        self.who = who
        self.words = words
    }
}

/// The order of the said lines. A line being said is always said to its end; the lines shown meanwhile wait, at most
/// `WAITING` of them (the oldest waiting one goes), and are said a little faster so that the voice catches up with the game.
public final class DubQueue {
    /// A line to say now, how fast, and its number for `done`.
    public struct Turn: Equatable {
        public let id: Int
        public let line: DubLine
        public let speed: Float
    }

    public static let WAITING = 2
    /// Each line behind the game makes the next one this much faster.
    public static let CATCH_UP: Float = 0.15
    public static let FASTEST: Float = 2

    private let speed: Float
    private let clock: () -> Double
    private let lock = NSLock()
    private var saying: Turn?
    private var since = 0.0
    private var count = 0
    /// Lines waiting, with the subtitle each belongs to (nil when not known).
    private var waiting: [(line: DubLine, key: AnyHashable?)] = []

    public init(speed: Float, clock: @escaping () -> Double = { ProcessInfo.processInfo.systemUptime }) {
        self.speed = speed
        self.clock = clock
    }

    /// A new line of the subtitle `key`: the turn to start now, or nil when it waits (or is said or waiting already).
    /// A newer Turkish of a waiting subtitle takes the older one's place.
    public func add(_ line: DubLine, key: AnyHashable? = nil) -> Turn? {
        lock.lock()
        defer { lock.unlock() }
        let now = clock()
        // a line whose end never came is taken as ended
        if let current = saying, now - since > Self.longest(current) { saying = nil }
        guard let current = saying else { return start(line, speed, now) }
        if current.line.words == line.words || waiting.contains(where: { $0.line.words == line.words }) { return nil }
        if let key, let same = waiting.firstIndex(where: { $0.key == key }) {
            waiting[same] = (line, key)
            return nil
        }
        waiting.append((line, key))
        while waiting.count > Self.WAITING { waiting.removeFirst() }
        return nil
    }

    /// The line of turn `id` ended: the next waiting one, a little faster; nil when none waits (or `id` is old).
    public func done(_ id: Int) -> Turn? {
        lock.lock()
        defer { lock.unlock() }
        guard saying?.id == id else { return nil }
        saying = nil
        guard !waiting.isEmpty else { return nil }
        let next = waiting.removeFirst().line
        return start(next, min(speed * (1 + Self.CATCH_UP * Float(waiting.count + 1)), Self.FASTEST), clock())
    }

    /// Nothing is said any more, nothing waits.
    public func clear() {
        lock.lock()
        saying = nil
        waiting.removeAll()
        lock.unlock()
    }

    private func start(_ line: DubLine, _ speed: Float, _ now: Double) -> Turn {
        since = now
        count += 1
        let turn = Turn(id: count, line: line, speed: speed)
        saying = turn
        return turn
    }

    /// Seconds after which a line still being said is taken as ended: its sound may have been fetched first.
    static func longest(_ turn: Turn) -> Double { 15 + Double(turn.line.words.count) / 8 / Double(turn.speed) }
}

/// What the dubbing says of a Turkish line, and in which voice. Only the subtitle is said: no names, no buttons.
public enum DubText {
    public static let OFF = "off"
    public static let DEVICE = "device"
    public static let GOOGLE = "gemini"
    /// How many voices the device's own speech makes out of its Turkish voices and pitches.
    public static let DEVICE_VOICES = 7

    /// The Hız choice of the Dublaj page: normal | fast | faster.
    public static func speed(_ choice: String) -> Float {
        switch choice {
        case "fast": return 1.25
        case "faster": return 1.5
        default: return 1
        }
    }

    private static let NOTES = Pattern(#"\[[^\]]*\]|\([^)]*\)|♪[^♪]*♪?"#)
    private static let DASH = Pattern(#"^[-–—]+\s*"#)
    /// A controller's button: a line with one is a hint of the game, not something said.
    private static let BUTTON = Pattern(#"[✕✖⨯○◯△□▢◻]|(?<![\p{L}\d])[LR][1-3](?![\p{L}\d\-])"#)
    /// "Cal:", "BD-1:", "Dikkat:": up to three capitalised words before a colon.
    private static let COLON_NAME = Pattern(#"^(\p{Lu}[\p{L}\d'’.\-]*(?: [\p{Lu}\d][\p{L}\d'’.\-]*){0,2}) ?:(?: (.*)|$)"#, dotAll: true)
    /// "CAL - ...": a name in capitals before a dash.
    private static let DASH_NAME = Pattern(#"^(\p{Lu}[\p{Lu}\d'’.\-]{1,20}(?: [\p{Lu}\d][\p{Lu}\d'’.\-]{0,20}){0,2}) ?[-–—]+ (.*)"#, dotAll: true)
    /// "CAL İyi denemeydi.": a name in capitals right before the sentence (or on the line above it).
    private static let CAPS_NAME = Pattern(#"^(\p{Lu}[\p{Lu}\d'’.\-]{1,20}(?: [\p{Lu}\d][\p{Lu}\d'’.\-]{0,20}){0,2}) (?=\p{Lu}\p{Ll})(.*)"#, dotAll: true)
    private static let ENDS = Pattern(#"[.!?…]["'”’)»]*$"#)
    private static let MARK = Pattern(#"[.!?…,;]"#)
    private static let PITCHES: [Float] = [1, 0.85, 1.15, 0.75, 1.25, 0.95, 1.08, 0.8, 1.2, 0.9]

    /// The words to say of a line; nil when nothing in it is a sentence.
    public static func words(_ turkish: String, speaker: String?) -> String? { line(turkish, speaker: speaker)?.words }

    /// Only the subtitle: without the speaker's name (or a name the Turkish itself carries), without sound notes in
    /// brackets or parentheses, without lines that show the controller's buttons and without what is not a sentence
    /// (a name alone, "Atla", "Devam et"); nil when nothing is left. As DubText.line on the Android phone.
    public static func line(_ turkish: String, speaker: String?) -> DubLine? {
        let given = speaker.map { $0.trimmingCharacters(in: .whitespaces) }.flatMap { $0.isEmpty ? nil : $0 }
        var pieces: [String] = []
        for raw in NOTES.replace(turkish, with: " ").components(separatedBy: "\n") {
            let line = SPACES.replace(raw, with: " ").trimmingCharacters(in: .whitespaces)
            if line.isEmpty || BUTTON.containsMatch(in: line) { continue }
            let dashed = DASH.containsMatch(in: line)
            let body = DASH.replace(line, with: "")
            // a line that goes on with the sentence above it joins it ("Oğlum, bu yolculuk" / "çok uzun olacak.")
            if pieces.isEmpty || dashed || name(body, given).name != nil || ENDS.containsMatch(in: pieces[pieces.count - 1]) {
                pieces.append(body)
            } else {
                pieces[pieces.count - 1] += " " + body
            }
        }
        var who = given
        var said: [String] = []
        for piece in pieces {
            let found = name(piece, given)
            if who == nil { who = found.name }
            let words = found.rest.trimmingCharacters(in: .whitespaces)
            if sentence(words) { said.append(words) }
        }
        return said.isEmpty ? nil : DubLine(who: who, words: said.joined(separator: " "))
    }

    /// The name at the start of a piece and what comes after it.
    private static func name(_ piece: String, _ given: String?) -> (name: String?, rest: String) {
        if let given {
            let own = Pattern("^" + NSRegularExpression.escapedPattern(for: given) + #" ?(?::|[-–—]+) ?"#, ignoreCase: true)
            if own.containsMatch(in: piece) { return (given, own.replace(piece, with: "")) }
        }
        for pattern in [COLON_NAME, DASH_NAME, CAPS_NAME] {
            if let groups = pattern.find(piece) { return (groups[1], groups[2]) }
        }
        return (nil, piece)
    }

    /// A sentence has letters and a mark of one, or at least three words; a name or a title in capitals is not one.
    private static func sentence(_ text: String) -> Bool {
        if !text.contains(where: { $0.isLetter }) { return false }
        if !text.contains(where: { $0.isLowercase }) && !ENDS.containsMatch(in: text) { return false }
        return MARK.containsMatch(in: text) || text.split(separator: " ").count >= 3
    }

    /// Lines without a name have voice 0; a name keeps one of the others, the same every time and on every version.
    public static func voice(_ speaker: String?, count: Int, many: Bool) -> Int {
        guard many, let speaker, count > 1 else { return 0 }
        let key = String(speaker.uppercased().filter { $0.isLetter || $0.isNumber })
        if key.isEmpty { return 0 }
        // FNV-1a over the name's UTF-8 bytes
        var hash: UInt32 = 0x811c_9dc5
        for byte in key.utf8 { hash = (hash ^ UInt32(byte)) &* 0x0100_0193 }
        return 1 + Int(hash % UInt32(count - 1))
    }

    /// The device has few Turkish voices: a pitch of its own tells the talkers apart.
    public static func pitch(_ voice: Int) -> Float {
        let n = PITCHES.count
        return PITCHES[((voice % n) + n) % n]
    }
}

/// Google's speech model with the player's own key: the request and what comes back. Only the Turkish text goes there.
public enum GeminiSpeech {
    public static let ADDRESS = "https://generativelanguage.googleapis.com/v1beta/interactions"
    /// Fastest first; a model that is not there (404) hands over to the next.
    public static let MODELS = ["gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview"]
    /// Deep and light voices in turns; the first one reads the lines without a name.
    public static let VOICES = ["Charon", "Kore", "Puck", "Aoede", "Fenrir", "Leda", "Orus", "Zephyr", "Algenib", "Despina"]
    /// Google's sound: 24 kHz, one channel, 16-bit little-endian samples.
    public static let RATE = 24000

    public struct Pcm: Equatable {
        public let rate: Int
        public let channels: Int
        public let bytes: Data

        public init(rate: Int, channels: Int, bytes: Data) {
            self.rate = rate
            self.channels = channels
            self.bytes = bytes
        }
    }

    /// keepOff: asks Google not to keep the exchange; left out if the service does not know the field.
    public static func body(_ text: String, voice: String, model: String, keepOff: Bool) -> Data {
        var object: [String: Any] = [
            "model": model,
            "input": [["type": "user_input", "content": [["type": "text", "text": text]]]],
            "response_format": ["type": "audio"],
            "generation_config": ["speech_config": [["voice": voice]]],
        ]
        if keepOff { object["store"] = false }
        return (try? JSONSerialization.data(withJSONObject: object)) ?? Data()
    }

    /// The sound in Google's answer, wherever this version of the service puts it; nil when there is none.
    public static func audio(_ answer: Data) -> Data? {
        guard let object = (try? JSONSerialization.jsonObject(with: answer)) as? [String: Any] else { return nil }
        let found = fromSteps(object) ?? fromOutputs(object["outputs"]) ?? fromCandidates(object)
            ?? ((object["output_audio"] as? [String: Any])?["data"] as? String).flatMap { $0.isEmpty ? nil : $0 }
        guard let found, let sound = Data(base64Encoded: found, options: .ignoreUnknownCharacters), !sound.isEmpty else { return nil }
        return sound
    }

    private static func fromSteps(_ answer: [String: Any]) -> String? {
        guard let steps = answer["steps"] as? [[String: Any]] else { return nil }
        var last: String?
        for step in steps where step["type"] as? String == "model_output" {
            if let found = fromOutputs(step["content"]) { last = found }
        }
        return last
    }

    private static func fromOutputs(_ items: Any?) -> String? {
        guard let items = items as? [[String: Any]] else { return nil }
        var last: String?
        for item in items where item["type"] as? String == "audio" {
            if let data = item["data"] as? String, !data.isEmpty { last = data }
        }
        return last
    }

    private static func fromCandidates(_ answer: [String: Any]) -> String? {
        guard let candidates = answer["candidates"] as? [[String: Any]], let content = candidates.first?["content"] as? [String: Any],
              let parts = content["parts"] as? [[String: Any]] else { return nil }
        for part in parts {
            let inline = part["inlineData"] as? [String: Any] ?? part["inline_data"] as? [String: Any]
            if let data = inline?["data"] as? String, !data.isEmpty { return data }
        }
        return nil
    }

    /// The samples of a WAV, or the bytes themselves when they have no header (Google's usual sound).
    public static func pcm(_ sound: Data) -> Pcm {
        let b = [UInt8](sound)
        func text(_ at: Int) -> String { String(decoding: b[at..<at + 4], as: UTF8.self) }
        func le16(_ at: Int) -> Int { Int(b[at]) | Int(b[at + 1]) << 8 }
        func le32(_ at: Int) -> Int { (0..<4).reduce(0) { $0 | Int(b[at + $1]) << (8 * $1) } }
        guard b.count >= 12, text(0) == "RIFF", text(8) == "WAVE" else { return Pcm(rate: RATE, channels: 1, bytes: sound) }
        var rate = RATE
        var channels = 1
        var at = 12
        while at + 8 <= b.count {
            let start = at + 8
            let id = text(at)
            let size = le32(at + 4)
            if id == "fmt ", start + 8 <= b.count {
                channels = max(1, le16(start + 2))
                let told = le32(start + 4)
                rate = told > 0 ? told : RATE
            }
            if id == "data" {
                let end = size > b.count - start ? b.count : start + size
                return Pcm(rate: rate, channels: channels, bytes: Data(b[start..<end]))
            }
            at = start + size + (size & 1)
        }
        return Pcm(rate: rate, channels: channels, bytes: Data())
    }

    /// A WAV of the samples, for the iPhone's player.
    public static func wave(_ pcm: Pcm) -> Data {
        func le32(_ v: Int) -> [UInt8] { [UInt8(v & 0xff), UInt8((v >> 8) & 0xff), UInt8((v >> 16) & 0xff), UInt8((v >> 24) & 0xff)] }
        func le16(_ v: Int) -> [UInt8] { [UInt8(v & 0xff), UInt8((v >> 8) & 0xff)] }
        let size = pcm.bytes.count
        var out = [UInt8]("RIFF".utf8) + le32(36 + size) + [UInt8]("WAVE".utf8)
        out += [UInt8]("fmt ".utf8) + le32(16) + le16(1) + le16(pcm.channels) + le32(pcm.rate)
        out += le32(pcm.rate * pcm.channels * 2) + le16(pcm.channels * 2) + le16(16)
        out += [UInt8]("data".utf8) + le32(size)
        return Data(out) + pcm.bytes
    }

    /// works | wrong | quota | credit | offline | other, from Google's error table (nil: no answer came).
    public static func verdict(status: Int?, body: String) -> String {
        guard let status else { return "offline" }
        switch status {
        case 200: return "works"
        case 400 where body.contains("API_KEY_INVALID"), 401, 403: return "wrong"
        case 429: return "quota"
        case 402: return "credit"
        default: return "other"
        }
    }

    /// The verdict as the Dublaj page says it.
    public static func label(_ verdict: String) -> String {
        switch verdict {
        case "works": return "çalışıyor"
        case "wrong": return "anahtar yanlış"
        case "quota": return "kota doldu"
        case "credit": return "kredi bitti"
        case "offline": return "internet yok"
        default: return "cevap vermedi"
        }
    }
}
