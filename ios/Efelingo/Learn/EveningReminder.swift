// SPDX-License-Identifier: AGPL-3.0-only
// The evening reminder of the iPhone, as Reminder.kt on the Android phone: at eight, when the day's goal is not met
// yet, it says how many words are left to keep the streak. An iPhone runs nothing when a reminder rings, so the next
// seven evenings are set ahead with their words (Reminder.plan) and set again whenever the app is used. A touch on it
// opens "Kelime sına". Nothing leaves the phone.
import EfelingoCore
import Foundation
import UserNotifications

enum EveningReminder {
    private static let names = (0..<7).map { "learn-\($0)" }
    /// Opens the quiz from a touched reminder, and shows one that rings while the app is open.
    static let opener = Opener()

    /// Turns the reminder on (the iPhone asks its permission the first time) or off; `done` says whether it is on.
    static func set(_ on: Bool, done: @escaping (Bool) -> Void) {
        let settings = Settings()
        guard on else {
            settings.remind = false
            UNUserNotificationCenter.current().removePendingNotificationRequests(withIdentifiers: names)
            done(false)
            return
        }
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { granted, _ in
            DispatchQueue.main.async {
                settings.remind = granted
                update()
                done(granted)
            }
        }
    }

    /// Sets the coming evenings again with the streak and the goal of now; nothing when the reminder is off.
    static func update() {
        guard Settings().remind else { return }
        let now = Int64(Date().timeIntervalSince1970 * 1000)
        let rings = Reminder.plan(now: now, zone: .current, today: Lessons.shared.progress.today())
        let center = UNUserNotificationCenter.current()
        center.removePendingNotificationRequests(withIdentifiers: names)
        for (name, ring) in zip(names, rings) {
            let content = UNMutableNotificationContent()
            content.title = "Efelingo"
            content.body = ring.text
            content.sound = .default
            let when = Calendar.current.dateComponents([.year, .month, .day, .hour, .minute],
                                                       from: Date(timeIntervalSince1970: Double(ring.at) / 1000))
            center.add(UNNotificationRequest(identifier: name, content: content,
                                             trigger: UNCalendarNotificationTrigger(dateMatching: when, repeats: false)))
        }
    }

    final class Opener: NSObject, UNUserNotificationCenterDelegate {
        func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
                                    withCompletionHandler done: @escaping () -> Void) {
            if response.notification.request.identifier.hasPrefix("learn-") {
                DispatchQueue.main.async { Lessons.shared.askQuiz = true }
            }
            done()
        }

        func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification,
                                    withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) {
            done([.banner, .sound])
        }
    }
}
