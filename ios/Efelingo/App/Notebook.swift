// SPDX-License-Identifier: AGPL-3.0-only
// The notebook look of Efelingo, the same as on the Android phone and the television: squared paper with a red margin,
// blue ink, a yellow marker, a sticky note and coloured tabs. Only the look; the pages keep their plain iPhone controls.
import CoreText
import SwiftUI
import UIKit

/// The notebook's colours (Sketch.kt on Android).
enum Ink {
    static let paper = Color(hex: 0xfbfcf8)
    static let grid = Color(hex: 0xdbe6f2)
    static let margin = Color(hex: 0xf0a6a0)
    static let blue = Color(hex: 0x1c3c9e)
    static let pencil = Color(hex: 0x3d4450)
    static let faint = Color(hex: 0x7b8493)
    static let red = Color(hex: 0xd7342b)
    static let marker = Color(hex: 0xffe45c)
    static let note = Color(hex: 0xffec8a)
    static let tape = Color(hex: 0xe2dec4)
    static let blush = Color(hex: 0xffd9d4)
    static let cover = Color(hex: 0x202c5c)
    static let green = Color(hex: 0x2f9e44)
    static let tabText = Color(hex: 0x4a4320)
    static let version = Color(hex: 0xb9c1cf)
    static let tabs = [Color(hex: 0xf2cf63), Color(hex: 0xff9db0), Color(hex: 0x94d39a), Color(hex: 0x8fc3ee),
                       Color(hex: 0xf3b27a)]
    /// The Görünüm tab's own colour.
    static let lavender = Color(hex: 0xc9b8f2)
    static let lime = Color(hex: 0xc5e384)
}

extension Color {
    init(hex: UInt32) {
        self.init(red: Double((hex >> 16) & 0xff) / 255, green: Double((hex >> 8) & 0xff) / 255,
                  blue: Double(hex & 0xff) / 255)
    }
}

/// Handwriting, when the iPhone has one that knows every Turkish letter; else the rounded system letters.
enum Hand {
    private static let turkish = Array("ğĞşŞıİçÇöÖüÜ".utf16)
    private static let regularName = firstWithTurkish(["Noteworthy-Light", "ChalkboardSE-Regular", "MarkerFelt-Thin"])
    private static let boldName = firstWithTurkish(["Noteworthy-Bold", "ChalkboardSE-Bold", "MarkerFelt-Wide"])

    static func font(_ size: CGFloat, bold: Bool = false) -> Font {
        if let name = bold ? boldName : regularName { return .custom(name, size: size) }
        return .system(size: size, weight: bold ? .bold : .regular, design: .rounded)
    }

    static func uiFont(_ size: CGFloat, bold: Bool = false) -> UIFont {
        if let name = bold ? boldName : regularName, let font = UIFont(name: name, size: size) { return font }
        let plain = UIFont.systemFont(ofSize: size, weight: bold ? .bold : .regular)
        guard let rounded = plain.fontDescriptor.withDesign(.rounded) else { return plain }
        return UIFont(descriptor: rounded, size: size)
    }

    /// "Efelingo" in joined-up writing, as on the first page of the Android notebook (the word has no Turkish letter).
    static func logo(_ size: CGFloat) -> Font {
        UIFont(name: "SnellRoundhand-Bold", size: size) != nil ? .custom("SnellRoundhand-Bold", size: size) : font(size, bold: true)
    }

    private static func firstWithTurkish(_ names: [String]) -> String? {
        names.first { name in
            guard UIFont(name: name, size: 17) != nil else { return false }
            let font = CTFontCreateWithName(name as CFString, 17, nil)
            var glyphs = [CGGlyph](repeating: 0, count: turkish.count)
            return CTFontGetGlyphsForCharacters(font, turkish, &glyphs, turkish.count)
        }
    }
}

/// The navigation bars write their titles in blue handwriting on the paper.
enum Bars {
    static func style() {
        let title: [NSAttributedString.Key: Any] = [.font: Hand.uiFont(19, bold: true), .foregroundColor: UIColor(Ink.blue)]
        let large: [NSAttributedString.Key: Any] = [.font: Hand.uiFont(34, bold: true), .foregroundColor: UIColor(Ink.blue)]
        let edge = UINavigationBarAppearance()
        edge.configureWithTransparentBackground()
        edge.titleTextAttributes = title
        edge.largeTitleTextAttributes = large
        let scrolled = UINavigationBarAppearance()
        scrolled.configureWithOpaqueBackground()
        scrolled.backgroundColor = UIColor(Ink.paper)
        scrolled.titleTextAttributes = title
        scrolled.largeTitleTextAttributes = large
        UINavigationBar.appearance().scrollEdgeAppearance = edge
        UINavigationBar.appearance().standardAppearance = scrolled
        UINavigationBar.appearance().compactAppearance = scrolled
    }
}

/// Squared paper with a red margin, under every page.
struct Paper: View {
    var body: some View {
        Canvas { context, size in
            context.fill(Path(CGRect(origin: .zero, size: size)), with: .color(Ink.paper))
            let step: CGFloat = 24
            var grid = Path()
            for x in stride(from: CGFloat(0), through: size.width, by: step) {
                grid.move(to: CGPoint(x: x, y: 0))
                grid.addLine(to: CGPoint(x: x, y: size.height))
            }
            for y in stride(from: CGFloat(0), through: size.height, by: step) {
                grid.move(to: CGPoint(x: 0, y: y))
                grid.addLine(to: CGPoint(x: size.width, y: y))
            }
            context.stroke(grid, with: .color(Ink.grid), lineWidth: 0.8)
            var margin = Path()
            margin.move(to: CGPoint(x: 12, y: 0))
            margin.addLine(to: CGPoint(x: 12, y: size.height))
            context.stroke(margin, with: .color(Ink.margin), lineWidth: 1.2)
        }
        .ignoresSafeArea()
    }
}

/// A red heading, as "Son konuşma" on the Android notebook.
struct Heading: View {
    let text: String
    var underline = false

    var body: some View {
        Text(text)
            .font(Hand.font(19, bold: true))
            .foregroundStyle(Ink.red)
            .textCase(nil)
            .overlay(alignment: .bottomLeading) {
                if underline {
                    Capsule().fill(Ink.red.opacity(0.7)).frame(width: 64, height: 1.6).offset(y: 3)
                }
            }
    }
}

/// A small grey line under a part of a page.
struct Hint: View {
    let text: String

    var body: some View {
        Text(text).font(Hand.font(14)).foregroundStyle(Ink.faint).textCase(nil)
    }
}

/// The yellow sticky note with a strip of tape, where the notebook writes what Efelingo is doing.
struct StickyNote<Content: View>: View {
    @ViewBuilder var content: Content

    var body: some View {
        content
            .padding(.horizontal, 16)
            .padding(.top, 20)
            .padding(.bottom, 14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Rectangle().fill(Ink.note).shadow(color: .black.opacity(0.18), radius: 3, x: 1, y: 2))
            .overlay(alignment: .top) {
                Rectangle().fill(Ink.tape.opacity(0.8)).frame(width: 74, height: 16).offset(y: -7)
            }
            .rotationEffect(.degrees(-0.8))
    }
}

/// The big yellow marker button of the first page; light red while Efelingo reads.
struct MarkerButtonStyle: ButtonStyle {
    var on: Bool
    @Environment(\.isEnabled) private var enabled

    init(on: Bool) {
        self.on = on
    }

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .frame(maxWidth: .infinity, minHeight: 62)
            .background(RoundedRectangle(cornerRadius: 14).fill(on ? Ink.blush : Ink.marker))
            .overlay(RoundedRectangle(cornerRadius: 14).stroke(Ink.pencil, lineWidth: 1.5))
            .opacity(enabled ? (configuration.isPressed ? 0.7 : 1) : 0.45)
            .scaleEffect(configuration.isPressed ? 0.98 : 1)
    }
}

/// One choice among a few, marked in yellow with a red ring when chosen.
struct Chip: View {
    let text: String
    let chosen: Bool
    let pick: () -> Void

    var body: some View {
        Button(action: pick) {
            Text(text)
                .font(Hand.font(16, bold: chosen))
                .foregroundStyle(chosen ? Ink.blue : Ink.pencil)
                .padding(.horizontal, 14)
                .padding(.vertical, 7)
                .background(RoundedRectangle(cornerRadius: 9).fill(chosen ? Ink.marker : Color.white.opacity(0.7)))
                .overlay(RoundedRectangle(cornerRadius: 9).stroke(chosen ? Ink.red : Ink.faint.opacity(0.5),
                                                                  lineWidth: chosen ? 1.5 : 1))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(chosen ? [.isSelected] : [])
    }
}

/// The seven pages, as the coloured tabs of the notebook. Görünüm (where and how the Turkish stands on the TV) and
/// Dublaj (the Turkish read aloud) have their own tabs next to Başla: they are too important to be hidden in another page.
enum NotebookTab: Int, CaseIterable {
    case start, look, dub, learn, link, translate, help

    var title: String { ["Başla", "Görünüm", "Dublaj", "Öğren", "Bağlantı", "Çeviri", "Yardım"][rawValue] }
    var icon: String {
        ["play.circle", "textformat.size", "speaker.wave.2", "book", "link", "character.bubble", "questionmark.circle"][rawValue]
    }
    /// Every tab keeps the colour it had; Görünüm and Dublaj get their own.
    var color: Color {
        switch self {
        case .start: return Ink.tabs[0]
        case .look: return Ink.lavender
        case .dub: return Ink.lime
        case .learn: return Ink.tabs[1]
        case .link: return Ink.tabs[2]
        case .translate: return Ink.tabs[3]
        case .help: return Ink.tabs[4]
        }
    }
}

/// The tabs along the bottom, on the notebook's dark blue cover; the open one stands a little higher.
struct TabStrip: View {
    @Binding var selected: NotebookTab

    var body: some View {
        HStack(alignment: .bottom, spacing: 4) {
            ForEach(NotebookTab.allCases, id: \.self) { tab in
                let open = tab == selected
                Button {
                    selected = tab
                } label: {
                    VStack(spacing: 2) {
                        Image(systemName: tab.icon).font(.system(size: 17, weight: .semibold))
                        Text(tab.title).font(Hand.font(14, bold: open)).lineLimit(1).minimumScaleFactor(0.6)
                    }
                    .foregroundStyle(open ? Ink.blue : Ink.tabText)
                    .frame(maxWidth: .infinity)
                    .padding(.top, open ? 10 : 7)
                    .padding(.bottom, 8)
                    .padding(.horizontal, 2)
                    .background(RoundedRectangle(cornerRadius: 10).fill(tab.color)
                        .shadow(color: .black.opacity(0.25), radius: 2, x: 0, y: 1))
                    .opacity(open ? 1 : 0.85)
                    .offset(y: open ? -4 : 0)
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(open ? [.isSelected] : [])
            }
        }
        .padding(.horizontal, 6)
        .padding(.top, 12)
        .padding(.bottom, 4)
        .background(Ink.cover.ignoresSafeArea(edges: .bottom))
    }
}

/// "Sürüm 0.2", written small in the lower right corner as on Android, so builds can be told apart.
enum Version {
    static var text: String {
        let short = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""
        return short.isEmpty ? "" : "Sürüm \(short)"
    }
}
