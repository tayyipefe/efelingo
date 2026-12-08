// SPDX-License-Identifier: AGPL-3.0-only
// The streak for the home screen box (EfelingoWidget), as StreakWidget.update() on the Android phone: the app writes
// the streak and today's right answers where the widget can read them, and asks it to draw again. A widget cannot read
// the app's own files; they share only the app group, which a signed install has. Nothing leaves the phone.
import EfelingoCore
import Foundation
import WidgetKit

enum HomeBox {
    static func update(_ progress: LearnProgress) {
        guard let shared = UserDefaults(suiteName: StreakBox.GROUP),
              let data = try? JSONEncoder().encode(progress.box()) else { return }
        shared.set(data, forKey: StreakBox.KEY)
        WidgetCenter.shared.reloadAllTimelines()
    }
}
