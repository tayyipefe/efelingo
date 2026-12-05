// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/steady/LineCleaner.kt.
import Foundation

/// The PS5's readings cleaned as CouchSubs does before they become talks; every kept line keeps its box.
public enum LineCleaner {
    public static func clean(_ lines: [Line]) -> [Line] {
        let alone = lines.count == 1
        return lines.compactMap { line in
            let folded = LatinLookalikes.fold(OcrNoise.clean(line.text))
            let text = folded.contains(where: \.isLetter) && !folded.contains(where: \.isLowercase)
                ? OcrLetters.repairCaps(folded) : OcrLetters.repair(folded)
            return dropped(text, alone) ? nil : Line(text, line.box)
        }
    }

    /// Blank, a crumb, junk, a controller hint, a label read on its own, or a reading that broke the line.
    private static func dropped(_ text: String, _ alone: Bool) -> Bool {
        text.trimmed.isEmpty || OcrNoise.isCrumb(text) || OcrNoise.looksGarbled(text) || OcrNoise.looksBracketGarbled(text) ||
            ButtonPrompts.isPrompt(text) || (alone && ButtonPrompts.isActionLabel(text)) || ReadPlausibility.reason(text) != nil
    }
}
