// SPDX-License-Identifier: AGPL-3.0-only
// Kısa pratik: a round of five exercises of Kelime sına (a card, a word heard, or one matching), then a stop that
// offers the game or one more round. It only counts; the answers go to the lesson book and the progress as before.
// The same round as Round.kt on the Android phone and practice_round.py on the computer.
import Foundation

public struct PracticeRound: Equatable {
    public static let size = 5

    public let size: Int
    /// Exercises finished in this round.
    public private(set) var finished = 0
    /// Right answers in it (a matching counts each word matched at the first try).
    public private(set) var right = 0

    public init(size: Int = PracticeRound.size) { self.size = size }

    public var over: Bool { finished >= size }

    /// An exercise was finished; ones after the round is over are not counted.
    public mutating func finish() { if !over { finished += 1 } }

    public mutating func rightAnswer() { if !over { right += 1 } }

    public mutating func again() {
        finished = 0
        right = 0
    }

    /// "3 / 5": the exercise on the screen while it waits for its answer, the finished ones after.
    public func shown(waiting: Bool) -> String { "\(min(waiting ? finished + 1 : finished, size)) / \(size)" }

    public func summary() -> String { "\(size) / \(size) tamam. Bu turda \(right) doğru." }
}

extension LearnText {
    /// The words under Kısa pratik: a round of Kelime sına, and the words learned so far when there are some.
    public static func practice(learned: Int) -> String {
        "\(PracticeRound.size) soru, kelime sına" + (learned > 0 ? "; \(learned) kelime öğrenildi" : "")
    }

    /// Said on Öğren while "Defter ve ayarlar" is closed, so it stays seen that the lines leave the phone.
    public static let teacherOn = "Kelime anlamlarını Gemini öğretmen buluyor; cümlelerin yazısı Google'a gider. Defter ve ayarlar'dan değişir."
}
