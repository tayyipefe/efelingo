// SPDX-License-Identifier: AGPL-3.0-only
// The streak box of the iPhone's home screen, as StreakWidget.kt on the Android phone: the streak circled in red ink on
// squared paper, today's right answers against the goal with a marker bar, and a touch opens "Kelime sına". The app
// writes the streak into the shared app group (HomeBox); the box works out each new day from it, so at midnight it
// starts again from zero without the app. Without that data (an install with no app group) it only invites a touch.
import EfelingoCore
import SwiftUI
import UIKit
import WidgetKit

@main
struct EfelingoWidgets: WidgetBundle {
    var body: some Widget {
        StreakWidget()
    }
}

struct StreakWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "streak", provider: StreakProvider()) { entry in
            StreakView(entry: entry)
        }
        .configurationDisplayName("Efelingo serisi")
        .description("Günlük serin ve bugünkü kelime hedefin. Dokununca kelime sınavı açılır.")
        .supportedFamilies([.systemSmall, .systemMedium])
    }
}

struct StreakEntry: TimelineEntry {
    let date: Date
    /// nil when the app's streak cannot be read here.
    let today: LearnProgress.Today?
}

struct StreakProvider: TimelineProvider {
    func placeholder(in context: Context) -> StreakEntry {
        StreakEntry(date: Date(), today: LearnProgress.Today(right: 3, goal: 10, streak: 4, best: 4, freezes: 0, xp: 30))
    }

    func getSnapshot(in context: Context, completion: @escaping (StreakEntry) -> Void) {
        let now = entry(at: Date())
        completion(now.today == nil && context.isPreview ? placeholder(in: context) : now)
    }

    /// Now, and again just after midnight, when a new day starts at zero.
    func getTimeline(in context: Context, completion: @escaping (Timeline<StreakEntry>) -> Void) {
        let now = Date()
        let midnight = Calendar.current.startOfDay(for: now.addingTimeInterval(86_400)).addingTimeInterval(1)
        completion(Timeline(entries: [entry(at: now), entry(at: midnight)], policy: .after(midnight.addingTimeInterval(86_400))))
    }

    private func entry(at date: Date) -> StreakEntry {
        let box = UserDefaults(suiteName: StreakBox.GROUP)?.data(forKey: StreakBox.KEY)
            .flatMap { try? JSONDecoder().decode(StreakBox.self, from: $0) }
        return StreakEntry(date: date, today: box?.today(now: Int64(date.timeIntervalSince1970 * 1000), zone: .current))
    }
}

struct StreakView: View {
    let entry: StreakEntry
    @Environment(\.widgetFamily) private var family

    var body: some View {
        inset(content)
            .widgetURL(URL(string: "efelingo://sina"))
            .paperBackground()
    }

    @ViewBuilder
    private var content: some View {
        if let today = entry.today {
            let lines = LearnText.box(today)
            if family == .systemMedium {
                HStack(spacing: 16) {
                    VStack(spacing: 2) {
                        circled(lines[0], size: 46)
                        Text(lines[1]).font(Pen.font(16)).foregroundStyle(Pen.pencil)
                    }
                    .frame(width: 112)
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Efelingo").font(Pen.font(15)).foregroundStyle(Pen.faint)
                        day(today, lines[2], size: 19)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
            } else {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Efelingo").font(Pen.font(13)).foregroundStyle(Pen.faint)
                    HStack(spacing: 8) {
                        circled(lines[0], size: 34)
                        Text(lines[1]).font(Pen.font(15)).foregroundStyle(Pen.pencil).lineLimit(2)
                    }
                    Spacer(minLength: 0)
                    day(today, lines[2], size: 15)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        } else {
            VStack(alignment: .leading, spacing: 6) {
                Text("Efelingo").font(Pen.font(15)).foregroundStyle(Pen.faint)
                Text("Bugünkü kelimelerin için dokun").font(Pen.font(17, bold: true)).foregroundStyle(Pen.blue)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    /// The day's right answers, a yellow marker as far as they reach the goal, and what is left.
    private func day(_ today: LearnProgress.Today, _ line: String, size: CGFloat) -> some View {
        let met = today.right >= today.goal
        return VStack(alignment: .leading, spacing: 4) {
            Text(line).font(Pen.font(size, bold: true)).foregroundStyle(met ? Pen.green : Pen.blue)
            GeometryReader { space in
                ZStack(alignment: .leading) {
                    Capsule().fill(Pen.grid)
                    Capsule().fill(Pen.marker)
                        .frame(width: space.size.width * min(1, CGFloat(today.right) / CGFloat(max(1, today.goal))))
                }
            }
            .frame(height: 8)
            Text(met ? "Yarın da gel" : "\(today.goal - today.right) kelime kaldı")
                .font(Pen.font(size - 3))
                .foregroundStyle(Pen.faint)
        }
    }

    /// The streak, circled in red ink as on the Android box.
    private func circled(_ number: String, size: CGFloat) -> some View {
        Text(number)
            .font(Pen.font(size, bold: true))
            .foregroundStyle(Pen.blue)
            .minimumScaleFactor(0.5)
            .lineLimit(1)
            .padding(.horizontal, size * 0.3)
            .padding(.vertical, size * 0.05)
            .overlay(Ellipse().stroke(Pen.red, lineWidth: 2).rotationEffect(.degrees(-6)))
    }

    /// iOS 17 keeps its own margins around a widget; iOS 16 needs them here.
    @ViewBuilder
    private func inset<V: View>(_ view: V) -> some View {
        if #available(iOS 17.0, *) { view } else { view.padding(14) }
    }
}

private extension View {
    /// The squared paper behind the box: from iOS 17 the system's container background, before that a plain one.
    @ViewBuilder
    func paperBackground() -> some View {
        if #available(iOS 17.0, *) {
            containerBackground(for: .widget) { WidgetPaper() }
        } else {
            background(WidgetPaper())
        }
    }
}

/// Squared paper with a red margin, as the app's Paper.
private struct WidgetPaper: View {
    var body: some View {
        Canvas { context, size in
            context.fill(Path(CGRect(origin: .zero, size: size)), with: .color(Pen.paper))
            var grid = Path()
            for x in stride(from: CGFloat(0), through: size.width, by: 16) {
                grid.move(to: CGPoint(x: x, y: 0))
                grid.addLine(to: CGPoint(x: x, y: size.height))
            }
            for y in stride(from: CGFloat(0), through: size.height, by: 16) {
                grid.move(to: CGPoint(x: 0, y: y))
                grid.addLine(to: CGPoint(x: size.width, y: y))
            }
            context.stroke(grid, with: .color(Pen.grid), lineWidth: 0.6)
            var margin = Path()
            margin.move(to: CGPoint(x: 8, y: 0))
            margin.addLine(to: CGPoint(x: 8, y: size.height))
            context.stroke(margin, with: .color(Pen.margin), lineWidth: 1.2)
        }
    }
}

/// The notebook's colours and handwriting (Ink and Hand of the app), for the box.
private enum Pen {
    static let paper = Color(red: 0xfb / 255, green: 0xfc / 255, blue: 0xf8 / 255)
    static let grid = Color(red: 0xdb / 255, green: 0xe6 / 255, blue: 0xf2 / 255)
    static let margin = Color(red: 0xf0 / 255, green: 0xa6 / 255, blue: 0xa0 / 255)
    static let blue = Color(red: 0x1c / 255, green: 0x3c / 255, blue: 0x9e / 255)
    static let pencil = Color(red: 0x3d / 255, green: 0x44 / 255, blue: 0x50 / 255)
    static let faint = Color(red: 0x7b / 255, green: 0x84 / 255, blue: 0x93 / 255)
    static let red = Color(red: 0xd7 / 255, green: 0x34 / 255, blue: 0x2b / 255)
    static let marker = Color(red: 0xff / 255, green: 0xe4 / 255, blue: 0x5c / 255)
    static let green = Color(red: 0x2f / 255, green: 0x9e / 255, blue: 0x44 / 255)

    /// Noteworthy knows every Turkish letter; else the rounded system letters.
    static func font(_ size: CGFloat, bold: Bool = false) -> Font {
        let name = bold ? "Noteworthy-Bold" : "Noteworthy-Light"
        return UIFont(name: name, size: size) != nil ? .custom(name, size: size)
            : .system(size: size, weight: bold ? .bold : .regular, design: .rounded)
    }
}
