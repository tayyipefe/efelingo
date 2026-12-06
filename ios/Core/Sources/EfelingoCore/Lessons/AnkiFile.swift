// SPDX-License-Identifier: AGPL-3.0-only
// The words learned from the games as a text file Anki reads by itself (Anki 2.1.54 and later read the # lines): the
// word on the front; its Turkish and the line of the game it came in on the back. See AnkiFile.kt on Android.
import Foundation

public enum AnkiFile {
    public static func write(_ cards: [LessonBook.Card]) -> String {
        var out = "#separator:tab\n#html:true\n#deck:Efelingo\n#tags:efelingo\n"
        for card in cards {
            out += clean(card.word) + "\t" + clean(card.meaning)
            if !card.english.trimmed.isEmpty { out += "<br><i>" + clean(card.english) + "</i>" }
            if !card.turkish.trimmed.isEmpty { out += "<br>" + clean(card.turkish) }
            out += "\n"
        }
        return out
    }

    private static func clean(_ text: String) -> String {
        text.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
            .replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
            .replacingOccurrences(of: ">", with: "&gt;")
    }
}
