// SPDX-License-Identifier: AGPL-3.0-only
// Dublaj: what is said of a Turkish line and in which voice, and Google's speech model (Gemini TTS). The same as Dub.kt on
// the Android phone.
import Foundation

public enum DubText {
    public static let OFF = "off"
    public static let DEVICE = "device"
    public static let GOOGLE = "gemini"
    /// How many voices the device's own speech makes out of its Turkish voices and pitches.
    public static let DEVICE_VOICES = 7

    private static let NOTES = Pattern(#"\[[^\]]*\]|\([^)]*\)|♪[^♪]*♪?"#)
    private static let DASHES = Pattern(#"(^|\n)\s*[-–—]+\s*"#)
    private static let LETTER = Pattern(#"\p{L}"#)
    private static let BUTTONS = [("✕", "çarpı"), ("○", "daire"), ("△", "üçgen"), ("□", "kare")]
    private static let PITCHES: [Float] = [1, 0.85, 1.15, 0.75, 1.25, 0.95, 1.08, 0.8, 1.2, 0.9]

    /// The words to say: without the speaker's name the English carried, without sound notes in brackets or
    /// parentheses, with the controller's buttons as words; nil when no word is left.
    public static func words(_ turkish: String, speaker: String?) -> String? {
        var text = turkish.trimmingCharacters(in: .whitespacesAndNewlines)
        if let name = speaker?.trimmingCharacters(in: .whitespaces), !name.isEmpty {
            let prefix = Pattern(#"^\s*"# + NSRegularExpression.escapedPattern(for: name) + #"\s*(?::|[-–—]+)\s*"#, ignoreCase: true)
            text = prefix.replace(text, with: "")
        }
        text = NOTES.replace(text, with: " ")
        text = DASHES.replace(text, with: "$1")
        for (sign, word) in BUTTONS { text = text.replacingOccurrences(of: sign, with: word) }
        text = SPACES.replace(text, with: " ").trimmingCharacters(in: .whitespaces)
        return LETTER.containsMatch(in: text) ? text : nil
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
