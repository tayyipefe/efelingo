// SPDX-License-Identifier: AGPL-3.0-only
// The Görünüm page of the iPhone, as on the Android phone: a drawn television with a game's English on it, where the
// Turkish is dragged to its place and made bigger with two fingers, and its background, letters and name colours. The
// choice goes to the television's Efelingo with every line (TalkPainter.kt, Placer.kt).
import EfelingoCore
import SwiftUI
import UIKit

extension Color {
    init(argb: UInt32) {
        self.init(.sRGB, red: Double((argb >> 16) & 0xff) / 255, green: Double((argb >> 8) & 0xff) / 255,
                  blue: Double(argb & 0xff) / 255, opacity: Double(argb >> 24) / 255)
    }
}

/// The Turkish of one line laid out on a screen, as TalkPainter.kt does it on the television.
struct TalkLayout {
    let box: CGRect
    let lines: [String]
    let extra: [String]
    let letters: CGFloat
    let step: CGFloat
    let smallStep: CGFloat
    let padY: CGFloat

    static func make(in frame: CGRect, turkish: String, english: String, where box: Box?, look: TvLook) -> TalkLayout? {
        // under the English the letters get a little smaller before the Turkish goes above it
        if look.place.kind == "below" {
            for letters: CGFloat in [0.040, 0.037, 0.034, 0.031] {
                if let shown = at(frame, turkish, english, box, look.place, look, letters, 0.88) { return shown }
            }
            return at(frame, turkish, english, box, Place("above"), look, 0.040, 0.66)
        }
        return at(frame, turkish, english, box, look.place, look, 0.040, 0.66)
    }

    /// The top and the height of the sample Turkish, in shares of the screen (the same on every 16:9 screen).
    static func sample(_ look: TvLook) -> (top: Float, tall: Float)? {
        let frame = CGRect(x: 0, y: 0, width: 1600, height: 900)
        guard let shown = make(in: frame, turkish: Placing.SAMPLE_TURKISH, english: Placing.SAMPLE_ENGLISH_TEXT,
                               where: Placing.SAMPLE_ENGLISH, look: look) else { return nil }
        return (Float(shown.box.minY / frame.height), Float(shown.box.height / frame.height))
    }

    static func font(_ size: CGFloat, paper: Bool) -> UIFont {
        paper ? Hand.uiFont(size, bold: true) : .systemFont(ofSize: size, weight: .bold)
    }

    static func measure(_ text: String, _ font: UIFont) -> CGFloat {
        (text as NSString).size(withAttributes: [.font: font]).width
    }

    /// Lines that fit, broken between words.
    static func wrap(_ text: String, _ font: UIFont, _ wide: CGFloat) -> [String] {
        var out: [String] = []
        for part in text.components(separatedBy: "\n") {
            var line = ""
            for word in part.components(separatedBy: " ") {
                let longer = line.isEmpty ? word : "\(line) \(word)"
                if !line.isEmpty && measure(longer, font) > wide {
                    out.append(line)
                    line = word
                } else {
                    line = longer
                }
            }
            out.append(line)
        }
        return out
    }

    private static func at(_ frame: CGRect, _ turkish: String, _ english: String, _ box: Box?, _ place: Place,
                           _ look: TvLook, _ share: CGFloat, _ room: CGFloat) -> TalkLayout? {
        let width = frame.width
        let height = frame.height
        var size = height * share * CGFloat(look.size) / 100
        var lines = wrap(turkish, font(size, paper: look.paper), width * room)
        while lines.count > 3 && size > height * 0.026 {
            size *= 0.92
            lines = wrap(turkish, font(size, paper: look.paper), width * room)
        }
        let main = font(size, paper: look.paper)
        let small = UIFont.systemFont(ofSize: size * 0.62)
        let extra = look.english && !english.isEmpty ? wrap(english, small, width * room) : []
        let step = main.lineHeight
        let tall = CGFloat(lines.count) * step + CGFloat(extra.count) * small.lineHeight + (extra.isEmpty ? 0 : step * 0.12)
        let wide = max(lines.map { measure($0, main) }.max() ?? 0, extra.map { measure($0, small) }.max() ?? 0)
        let padX = step * 0.45
        let padY = step * 0.16
        let middle = frame.minX + (box.map { CGFloat($0.centerX) * width } ?? width / 2)
        guard let top = place.top(box, ceiling: nil, tall: Float((tall + 2 * padY) / height)) else { return nil }
        let bottom = frame.minY + CGFloat(top) * height + tall + 2 * padY
        let lowest = frame.minX + padX + 4
        let left = min(max(middle - wide / 2, lowest), max(lowest, frame.maxX - wide - padX - 4))
        return TalkLayout(box: CGRect(x: left - padX, y: bottom - tall - 2 * padY, width: wide + 2 * padX, height: tall + 2 * padY),
                          lines: lines, extra: extra, letters: size, step: step, smallStep: small.lineHeight, padY: padY)
    }

    /// Draws the Turkish in its box; `behind` draws the game under it, for the blurred background.
    func draw(_ context: GraphicsContext, turkish: String, look: TvLook, behind: ((GraphicsContext) -> Void)?) {
        let shape = Path(roundedRect: box, cornerRadius: step * 0.3)
        if look.paper {
            context.drawLayer { layer in
                layer.addFilter(.shadow(color: .black.opacity(0.45), radius: 4, x: 1, y: 2))
                layer.fill(Path(box), with: .color(Ink.paper))
            }
            var grid = Path()
            var y = box.minY + padY + step
            while y < box.maxY {
                grid.move(to: CGPoint(x: box.minX, y: y))
                grid.addLine(to: CGPoint(x: box.maxX, y: y))
                y += step
            }
            context.stroke(grid, with: .color(Ink.grid), lineWidth: 1)
        } else if look.box == TalkColors.BLUR, let behind {
            context.drawLayer { layer in
                layer.clip(to: shape)
                layer.addFilter(.blur(radius: step * 0.6))
                behind(layer)
            }
            context.fill(shape, with: .color(.black.opacity(75.0 / 255)))
        } else if let backing = TalkColors.box(look.box) {
            context.fill(shape, with: .color(Color(argb: backing)))
        }

        let edged = !look.paper && TalkColors.box(look.box) == nil
        let textColor = look.paper ? Ink.blue : Color(argb: TalkColors.text(look.text))
        let nameColor = look.paper ? Ink.red : Color(argb: TalkColors.name(look.name))
        let letterFont = look.paper ? Hand.font(letters, bold: true) : Font.system(size: letters, weight: .bold)
        let speaker = splitSpeaker(turkish).speaker
        context.drawLayer { layer in
            if edged {
                // no box: a dark edge round every letter
                layer.addFilter(.shadow(color: .black, radius: letters * 0.05))
                layer.addFilter(.shadow(color: .black, radius: letters * 0.05))
            } else if !look.paper {
                layer.addFilter(.shadow(color: .black.opacity(0.86), radius: step * 0.07, x: 0, y: step * 0.03))
            }
            var y = box.minY + padY
            for (n, line) in lines.enumerated() {
                var text = Text(line).foregroundColor(textColor)
                if n == 0, let speaker, line.hasPrefix("\(speaker):") {
                    let head = "\(speaker):"
                    text = Text(head).foregroundColor(nameColor) + Text(String(line.dropFirst(head.count))).foregroundColor(textColor)
                }
                layer.draw(text.font(letterFont), at: CGPoint(x: box.midX, y: y), anchor: .top)
                y += step
            }
            y += extra.isEmpty ? 0 : step * 0.12
            let smallColor = look.paper ? Ink.faint : Color(argb: 0xd7e6_e8ee)
            for line in extra {
                layer.draw(Text(line).font(.system(size: letters * 0.62)).foregroundColor(smallColor),
                           at: CGPoint(x: box.midX, y: y), anchor: .top)
                y += smallStep
            }
        }
    }
}

/// A night in a game on the drawn television, with its English where English usually stands.
enum Night {
    static func draw(_ context: GraphicsContext, _ s: CGRect) {
        let wide = s.width
        let tall = s.height
        context.fill(Path(s), with: .linearGradient(Gradient(colors: [Color(hex: 0x2c4260), Color(hex: 0x0c1017)]),
                                                    startPoint: CGPoint(x: s.minX, y: s.minY),
                                                    endPoint: CGPoint(x: s.minX, y: s.maxY)))
        let moon = tall * 0.065
        context.fill(Path(ellipseIn: CGRect(x: s.minX + wide * 0.8 - moon, y: s.minY + tall * 0.2 - moon,
                                            width: 2 * moon, height: 2 * moon)),
                     with: .color(Color(argb: 0xd2ec_e7d2)))
        hills(context, s, 0.58, Color(hex: 0x1a2332), 1)
        hills(context, s, 0.7, Color(hex: 0x0d1219), 2)

        let english = Placing.SAMPLE_ENGLISH
        var size = tall * 0.036
        while TalkLayout.measure(Placing.SAMPLE_ENGLISH_TEXT, .systemFont(ofSize: size)) > wide * CGFloat(english.w),
              size > tall * 0.02 {
            size *= 0.94
        }
        context.drawLayer { layer in
            layer.addFilter(.shadow(color: .black, radius: tall * 0.004, x: 0, y: tall * 0.002))
            layer.draw(Text(Placing.SAMPLE_ENGLISH_TEXT).font(.system(size: size)).foregroundColor(.white),
                       at: CGPoint(x: s.minX + CGFloat(english.centerX) * wide, y: s.minY + CGFloat(english.bottom) * tall),
                       anchor: .bottom)
        }
    }

    private static func hills(_ context: GraphicsContext, _ s: CGRect, _ at: CGFloat, _ color: Color, _ seed: Int) {
        var path = Path()
        let level = s.minY + s.height * at
        path.move(to: CGPoint(x: s.minX, y: s.maxY))
        path.addLine(to: CGPoint(x: s.minX, y: level))
        var x = s.minX
        var n = seed
        while x < s.maxX {
            let step = s.width * (0.12 + 0.05 * CGFloat(n % 3))
            let rise = s.height * (n % 2 == 0 ? -0.06 : 0.05)
            path.addQuadCurve(to: CGPoint(x: x + step, y: level), control: CGPoint(x: x + step / 2, y: level + rise))
            x += step
            n += 1
        }
        path.addLine(to: CGPoint(x: s.maxX, y: s.maxY))
        path.closeSubpath()
        context.fill(path, with: .color(color))
    }
}

/// The drawn television: the Turkish is held and dragged with a finger, two fingers make it bigger or smaller.
struct TvPlacer: View {
    @Binding var look: TvLook
    /// The look while a finger moves it; kept when the finger leaves.
    @State private var live: TvLook?
    @State private var grab: CGFloat?
    @State private var sizeFrom: Int?

    private static let bezel: CGFloat = 6
    private static let stand: CGFloat = 14

    var body: some View {
        GeometryReader { geo in
            let shown = live ?? look
            let screen = Self.screen(in: geo.size)
            let talk = TalkLayout.make(in: screen, turkish: Placing.SAMPLE_TURKISH, english: Placing.SAMPLE_ENGLISH_TEXT,
                                       where: Placing.SAMPLE_ENGLISH, look: shown)
            Canvas { context, _ in
                Self.drawTelevision(context, screen: screen)
                context.drawLayer { inside in
                    inside.clip(to: Path(screen))
                    Night.draw(inside, screen)
                    talk?.draw(inside, turkish: Placing.SAMPLE_TURKISH, look: shown) { Night.draw($0, screen) }
                }
                if let talk { Self.drawHandle(context, around: talk.box) }
            }
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 0)
                .onChanged { dragged($0, screen: screen, talk: talk) }
                .onEnded { _ in finish() })
            .simultaneousGesture(MagnificationGesture()
                .onChanged { pinched($0) }
                .onEnded { _ in finish() })
        }
        .aspectRatio(16.0 / 10.0, contentMode: .fit)
        .accessibilityElement()
        .accessibilityLabel("Televizyon resmi: \(Placing.label(look.place.kind, look.size))")
    }

    private static func screen(in size: CGSize) -> CGRect {
        let wide = min(size.width - 2 * bezel, (size.height - stand - 2 * bezel) * 16 / 9)
        return CGRect(x: (size.width - wide) / 2, y: bezel, width: wide, height: wide * 9 / 16)
    }

    private static func drawTelevision(_ context: GraphicsContext, screen: CGRect) {
        let frame = screen.insetBy(dx: -bezel, dy: -bezel)
        var foot = Path()
        foot.move(to: CGPoint(x: frame.midX - 26, y: frame.maxY))
        foot.addLine(to: CGPoint(x: frame.midX + 26, y: frame.maxY))
        foot.addLine(to: CGPoint(x: frame.midX + 42, y: frame.maxY + stand))
        foot.addLine(to: CGPoint(x: frame.midX - 42, y: frame.maxY + stand))
        foot.closeSubpath()
        context.fill(foot, with: .color(Color(hex: 0x1d2027)))
        context.drawLayer { layer in
            layer.addFilter(.shadow(color: .black.opacity(0.55), radius: 5, x: 0, y: 2))
            layer.fill(Path(roundedRect: frame, cornerRadius: 5), with: .color(Color(hex: 0x111317)))
        }
        context.stroke(Path(roundedRect: frame, cornerRadius: 5), with: .color(Color(hex: 0x5b6474)), lineWidth: 1)
    }

    /// A dashed red pencil line round the Turkish, with arrows: it can be moved.
    private static func drawHandle(_ context: GraphicsContext, around box: CGRect) {
        let line = box.insetBy(dx: -3, dy: -3)
        context.stroke(Path(roundedRect: line, cornerRadius: 4), with: .color(Ink.red),
                       style: StrokeStyle(lineWidth: 1.2, dash: [5, 3.5]))
        let x = line.maxX + 8
        var arrows = Path()
        arrows.move(to: CGPoint(x: x, y: line.minY - 1))
        arrows.addLine(to: CGPoint(x: x - 4.5, y: line.minY + 5))
        arrows.addLine(to: CGPoint(x: x + 4.5, y: line.minY + 5))
        arrows.closeSubpath()
        arrows.move(to: CGPoint(x: x, y: line.maxY + 1))
        arrows.addLine(to: CGPoint(x: x - 4.5, y: line.maxY - 5))
        arrows.addLine(to: CGPoint(x: x + 4.5, y: line.maxY - 5))
        arrows.closeSubpath()
        context.fill(arrows, with: .color(Ink.red))
    }

    private func dragged(_ value: DragGesture.Value, screen: CGRect, talk: TalkLayout?) {
        guard sizeFrom == nil, let talk else { return }
        let current = live ?? look
        if grab == nil {
            // held on the Turkish it moves with the finger; elsewhere on the television it jumps under it
            let start = value.startLocation
            guard screen.contains(start) else {
                grab = -1
                return
            }
            let box = talk.box
            grab = start.y >= box.minY - 12 && start.y <= box.maxY + 12 ? min(max(start.y - box.minY, 0), box.height) : box.height / 2
        }
        guard let grab, grab >= 0 else { return }
        var next = current
        next.place = Placing.dragged(follow: current.follows, top: Float((value.location.y - grab - screen.minY) / screen.height),
                                     tall: Float(talk.box.height / screen.height), english: Placing.SAMPLE_ENGLISH)
        if next != current { live = next }
    }

    private func pinched(_ scale: CGFloat) {
        let current = live ?? look
        if sizeFrom == nil { sizeFrom = current.size }
        var next = current
        next.size = Placing.sized(Int((CGFloat(sizeFrom ?? current.size) * scale).rounded()))
        if next != current { live = next }
    }

    private func finish() {
        if let live { look = live }
        live = nil
        grab = nil
        sizeFrom = nil
    }
}

/// The Görünüm page: the drawn television on top, the choices under it.
struct LookPage: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        let look = model.tvLook
        VStack(spacing: 0) {
            TvPlacer(look: $model.tvLook)
                .padding(.horizontal, 16)
                .padding(.top, 8)
            Hint(text: "Türkçe yazıyı parmağınla tut ve kaydır. İki parmakla büyüt ya da küçült.")
                .padding(.horizontal, 20)
                .padding(.top, 4)
                .frame(maxWidth: .infinity, alignment: .leading)
            Form {
                MessageSection()
                if model.tvAddress.isEmpty {
                    Section {
                        Hint(text: "Bu ayarlar televizyondaki Türkçe içindir. Önce Bağlantı > Televizyon'dan TV'yi seç; şimdiden ayarlayabilirsin, seçince geçerli olur.")
                    }
                    .listRowBackground(Ink.note)
                }
                Section {
                    HStack(spacing: 8) {
                        Chip(text: "İngilizceyi takip et", chosen: look.follows) { choose(follow: true) }
                        Chip(text: "Sabit yer", chosen: !look.follows) { choose(follow: false) }
                    }
                    Hint(text: look.follows ? "İngilizce nereye giderse Türkçe onun altında ya da üstünde, aynı uzaklıkta durur."
                                            : "Türkçe hep burada durur, İngilizce nerede olursa olsun.")
                    HStack {
                        Chip(text: "  −  ", chosen: false) { model.tvLook.size = Placing.sized(look.size - 10) }
                        Spacer()
                        Text(sizeName(look.size)).font(Hand.font(20, bold: true)).foregroundStyle(Ink.blue)
                        Spacer()
                        Chip(text: "  +  ", chosen: false) { model.tvLook.size = Placing.sized(look.size + 10) }
                    }
                } header: {
                    Heading(text: "Yazının yeri ve boyu")
                }

                Section {
                    ChoiceRow(choices: TalkColors.BACKS, chosen: TalkColors.back(style: look.style, box: look.box)) { key in
                        if key == TalkColors.PAPER {
                            model.tvLook.style = TalkColors.PAPER
                        } else {
                            model.tvLook.style = "soft"
                            model.tvLook.box = key
                        }
                    }
                } header: {
                    Heading(text: "Arka plan")
                } footer: {
                    if look.box == TalkColors.BLUR && !look.paper {
                        Hint(text: "Bulanık: Türkçenin arkasında oyunun kendisi bulanık görünür. Resim yoksa koyu kutu çıkar.")
                    } else if look.box == TalkColors.NONE && !look.paper {
                        Hint(text: "Saydam: kutu yok, harflerin çevresi koyu çizilir.")
                    }
                }

                if !look.paper {
                    Section {
                        ChoiceRow(choices: TalkColors.TEXTS, chosen: look.text) { model.tvLook.text = $0 }
                    } header: {
                        Heading(text: "Yazı rengi")
                    }
                    Section {
                        ChoiceRow(choices: TalkColors.NAMES, chosen: look.name) { model.tvLook.name = $0 }
                    } header: {
                        Heading(text: "İsim rengi")
                    }
                }

                Section {
                    HStack(spacing: 8) {
                        Chip(text: "Görünmesin", chosen: !look.english) { model.tvLook.english = false }
                        Chip(text: "Altına yazılsın", chosen: look.english) { model.tvLook.english = true }
                    }
                } header: {
                    Heading(text: "İngilizcesi de")
                }

                Section {
                    Button("Örnek altyazıyı TV'de göster") { model.sampleOnTv() }
                } footer: {
                    Hint(text: "Seçtiğin görünüş TV'deki Efelingo'ya her cümleyle gider; oynarken değiştirirsen hemen görünür.")
                }
            }
            .onPaper()
        }
        .background(Paper())
        .navigationTitle("Görünüm")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func sizeName(_ size: Int) -> String {
        let name = Placing.sizeName(size)
        return name.prefix(1).uppercased(with: Locale(identifier: "tr")) + name.dropFirst()
    }

    /// Following or fixed, the Turkish stays where it stands now.
    private func choose(follow: Bool) {
        guard model.tvLook.follows != follow, let now = TalkLayout.sample(model.tvLook) else { return }
        model.tvLook.place = Placing.dragged(follow: follow, top: now.top, tall: now.tall, english: Placing.SAMPLE_ENGLISH)
    }
}

/// A row of chips, one chosen.
struct ChoiceRow: View {
    let choices: [TalkColors.Choice]
    let chosen: String
    let pick: (String) -> Void

    var body: some View {
        FlowLayout(spacing: 8, lineSpacing: 8) {
            ForEach(choices, id: \.key) { choice in
                Chip(text: choice.name, chosen: choice.key == chosen) { pick(choice.key) }
            }
        }
        .padding(.vertical, 4)
    }
}
