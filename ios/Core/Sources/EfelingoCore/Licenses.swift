// SPDX-License-Identifier: AGPL-3.0-only
// The Lisanslar page, as Licenses.kt on the Android phone: the licence, where the whole source is and whose work the app
// carries. AGPL-3.0 (sections 4-6) wants every receiver to get the licence and a way to the source; the texts are
// ios/LICENSE and ios/NOTICE, which the build puts into the app.
import Foundation

public enum Licenses {
    public static let SOURCE = "https://github.com/tayyipefe/efelingo"

    public static let SONY = "Efelingo, Sony Interactive Entertainment ile bağlantılı değildir ve onun tarafından " +
        "onaylanmamıştır. \"PlayStation\" ve \"PS5\", Sony Interactive Entertainment Inc.'in ticari markalarıdır."

    public static func summary() -> String {
        "Efelingo özgür yazılımdır ve GNU AGPL-3.0 ile lisanslanmıştır. Kaynak kodun tamamı herkese açıktır: \(SOURCE)\n\n" +
            "CouchSubs'tan (Sinan Yorulmaz, https://github.com/yorulmazsinan/couchsubs) uyarlanan parçalar taşır; " +
            "uyarlanan dosyaların başında bu yazılıdır. PS5 bağlantısı chiaki-ng ile kurulur. " +
            "Yazı tanıma Apple'ın Vision'ı, telefondaki çeviri Apple'ın çevirisiyle yapılır.\n\n\(SONY)"
    }

    /// The summary, then the notices of every part and the whole licence; a missing text is left out.
    public static func page(notice: String?, license: String?) -> String {
        [summary(), notice?.trimmingCharacters(in: .whitespacesAndNewlines),
         license?.trimmingCharacters(in: .whitespacesAndNewlines)]
            .compactMap { $0 }
            .filter { !$0.isEmpty }
            .joined(separator: "\n\n\n")
    }
}

/// "Deneme sahnesi", as DemoActivity.kt on the Android phone: a made-up game scene with English subtitles, to try the
/// reading and the translation without a PS5. The talks come one after another and over again.
public enum DemoScript {
    public static let talks: [(text: String, seconds: Double)] = [
        ("CAL - I have a bad feeling about this.\nStay close to me.", 4.0),
        ("BODE - They are right behind us. We need to move!", 3.2),
        ("", 1.2),
        ("GREEZ - You know what they say: you can never\nhave too many plants.", 4.5),
        ("Nice try.", 1.4),
        ("MERRIN - Open the door before the guards come back.", 3.6),
        ("", 1.5),
    ]

    /// The seconds of one round of all the talks.
    public static var round: Double { talks.reduce(0) { $0 + $1.seconds } }

    /// The subtitle on the scene `seconds` after it began ("" between talks).
    public static func text(at seconds: Double) -> String {
        var left = max(0, seconds).truncatingRemainder(dividingBy: round)
        for talk in talks {
            left -= talk.seconds
            if left < 0 { return talk.text }
        }
        return talks[talks.count - 1].text
    }
}
