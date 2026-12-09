// SPDX-License-Identifier: AGPL-3.0-only
// Ekranı çevir on the iPhone, as ScreenView.kt, PatchPainter and BlurPainter on the Android phone: the PS5's picture as
// it was when asked, every English text on it covered by its Turkish. A finger on a text shows its English, to learn
// from it. The picture is in memory only, never saved.
import CoreGraphics
import EfelingoCore
import SwiftUI

struct ScreenSheet: View {
    @EnvironmentObject private var model: AppModel
    /// The text showing its English.
    @State private var english: Int?

    var body: some View {
        VStack(spacing: 0) {
            GeometryReader { geo in
                ZStack {
                    Color.black
                        .contentShape(Rectangle())
                        .onTapGesture { english = nil }
                    if let screen = model.screen, let picture = screen.picture {
                        picturePart(screen, picture, in: geo.size)
                    } else {
                        VStack(spacing: 14) {
                            ProgressView().tint(.white)
                            Text("Ekran çevriliyor...").font(Hand.font(20)).foregroundStyle(.white)
                        }
                    }
                }
            }
            bar
        }
        .background(Color.black.ignoresSafeArea())
        .onChange(of: model.screen?.found) { _ in english = nil }
    }

    private func picturePart(_ screen: GameScreen, _ picture: CGImage, in size: CGSize) -> some View {
        let frame = Self.fitted(CGSize(width: picture.width, height: picture.height), in: size)
        return ZStack {
            Image(decorative: picture, scale: 1)
                .resizable()
                .interpolation(.medium)
                .frame(width: frame.width, height: frame.height)
                .position(x: frame.midX, y: frame.midY)
                .allowsHitTesting(false)
            Canvas { context, _ in
                for (i, patch) in screen.patches.enumerated() {
                    PatchPainter.draw(&context, frame: frame, patch: patch, english: english == i)
                }
            }
            .allowsHitTesting(false)
            ForEach(Array(screen.patches.enumerated()), id: \.offset) { i, patch in
                let spot = PatchPainter.spot(frame, patch)
                Color.clear
                    .contentShape(Rectangle())
                    .frame(width: spot.width, height: spot.height)
                    .position(x: spot.midX, y: spot.midY)
                    .onTapGesture { english = english == i ? nil : i }
                    .accessibilityElement()
                    .accessibilityLabel(patch.turkish)
                    .accessibilityHint(patch.english.isEmpty ? "" : "İngilizcesi: \(patch.english)")
            }
        }
    }

    /// What this is, and its two buttons.
    private var bar: some View {
        HStack(spacing: 10) {
            Text(say)
                .font(Hand.font(16))
                .foregroundStyle(Ink.pencil)
                .lineLimit(3)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button("Yeniden çevir") { model.translateScreen() }
                .font(Hand.font(16, bold: true))
                .foregroundStyle(Ink.blue)
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
                .background(RoundedRectangle(cornerRadius: 9).fill(Ink.marker))
                .disabled(model.screenAsked)
                .opacity(model.screenAsked ? 0.5 : 1)
            Button("Kapat") { model.closeScreen() }
                .font(Hand.font(16, bold: true))
                .foregroundStyle(Ink.blue)
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
                .background(RoundedRectangle(cornerRadius: 9).stroke(Ink.pencil, lineWidth: 1.2))
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
        .background(Paper().ignoresSafeArea(edges: .bottom))
    }

    private var say: String {
        guard let screen = model.screen else { return "PS5'in ekranı okunup çevriliyor..." }
        if model.screenAsked { return "Ekran yeniden çevriliyor..." }
        if screen.patches.isEmpty { return "Bu ekranda çevrilecek İngilizce yazı bulunamadı." }
        if let english, english < screen.patches.count, !screen.patches[english].english.isEmpty {
            return "İngilizcesi: \(screen.patches[english].english)"
        }
        return "\(screen.patches.count) yazı çevrildi. Bir yazıya dokun: İngilizcesi görünür."
    }

    /// The picture as big as it fits, in the middle.
    static func fitted(_ picture: CGSize, in room: CGSize) -> CGRect {
        guard picture.width > 0, picture.height > 0 else { return .zero }
        let scale = min(room.width / picture.width, room.height / picture.height)
        let w = picture.width * scale
        let h = picture.height * scale
        return CGRect(x: (room.width - w) / 2, y: (room.height - h) / 2, width: w, height: h)
    }
}

/// Draws one translated text where its English stood, on the game blurred, on the game's own colours or on a box.
enum PatchPainter {
    private static let gold = Color(red: 0.96, green: 0.76, blue: 0.2)

    static func rect(_ frame: CGRect, _ box: Box) -> CGRect {
        CGRect(x: frame.minX + CGFloat(box.x) * frame.width, y: frame.minY + CGFloat(box.y) * frame.height,
               width: CGFloat(box.w) * frame.width, height: CGFloat(box.h) * frame.height)
    }

    /// Where `patch` was drawn on `frame`, roughly: for a finger.
    static func spot(_ frame: CGRect, _ patch: Patch) -> CGRect { rect(frame, patch.box).insetBy(dx: -8, dy: -8) }

    static func draw(_ context: inout GraphicsContext, frame: CGRect, patch: Patch, english: Bool) {
        let text = english && !patch.english.isEmpty ? patch.english : patch.turkish
        let area = rect(frame, patch.box)
        let letters = Color(argb: PatchLook.letters(patch, english: english))
        let buttons = Color(argb: PatchLook.buttons(patch, english: english))
        let widest = max(area.width * 1.15, frame.height * 0.12)
        // the game's letter size; smaller while the Turkish does not fit
        var size = max(CGFloat(PatchLook.letterShare(patch)) * frame.height, 6)
        func resolve() -> GraphicsContext.ResolvedText {
            context.resolve(ButtonText.of(text, letters: letters, buttons: buttons).font(.system(size: size, weight: .medium)))
        }
        var written = resolve()
        var measured = written.measure(in: CGSize(width: widest, height: .greatestFiniteMagnitude))
        while measured.height > area.height * 1.4 && size > max(frame.height * 0.018, 6) {
            size *= 0.93
            written = resolve()
            measured = written.measure(in: CGSize(width: widest, height: .greatestFiniteMagnitude))
        }
        let tall = max(area.height, measured.height)
        let box = CGRect(x: area.minX - 6, y: area.midY - tall / 2 - 2, width: max(area.width, measured.width) + 14, height: tall + 4)
        let light = PatchLook.luminance(PatchLook.letters(patch, english: english)) > 0.5
        var ink = context
        if !english, let blur = patch.blur, let picture = BlurPictures.picture(blur) {
            drawBlur(&context, picture, place: rect(frame, Blur.around(patch.box, lineHeight: patch.lineHeight)), box: box)
            // a veil under light letters, a light one under dark letters, and a soft edge round each letter
            context.fill(Path(roundedRect: box, cornerRadius: 6),
                         with: .color(light ? Color.black.opacity(70 / 255) : Color.white.opacity(80 / 255)))
            ink.addFilter(.shadow(color: light ? Color.black.opacity(0.8) : Color.white.opacity(0.8), radius: size * 0.12))
        } else if PatchLook.wipes(patch, english: english) {
            wipe(&context, box: box, area: area, patch: patch)
        } else {
            context.fill(Path(roundedRect: box, cornerRadius: 6), with: .color(Color(argb: patch.background | 0xFF00_0000)))
        }
        if english { context.stroke(Path(roundedRect: box, cornerRadius: 6), with: .color(gold), lineWidth: 3) }
        ink.draw(written, in: CGRect(x: area.minX, y: area.midY - measured.height / 2, width: widest, height: measured.height))
    }

    /// The blurred game where the English stood: `place` is the part of the game the blur was taken from.
    private static func drawBlur(_ context: inout GraphicsContext, _ picture: CGImage, place: CGRect, box: CGRect) {
        guard place.width > 0, place.height > 0 else { return }
        let sx = CGFloat(picture.width) / place.width
        let sy = CGFloat(picture.height) / place.height
        let left = min(max(((box.minX - place.minX) * sx).rounded(), 0), CGFloat(picture.width - 1))
        let top = min(max(((box.minY - place.minY) * sy).rounded(), 0), CGFloat(picture.height - 1))
        let right = min(max(((box.maxX - place.minX) * sx).rounded(), left + 1), CGFloat(picture.width))
        let bottom = min(max(((box.maxY - place.minY) * sy).rounded(), top + 1), CGFloat(picture.height))
        guard let piece = picture.cropping(to: CGRect(x: left, y: top, width: right - left, height: bottom - top)) else { return }
        context.drawLayer { layer in
            layer.clip(to: Path(roundedRect: box, cornerRadius: 6))
            layer.draw(Image(decorative: piece, scale: 1).interpolation(.high), in: box)
        }
    }

    /// The English goes under the game's own background: the colours over it, from left to right, fading into the
    /// colours under it. Colours past the ends of the English go on as the last ones.
    private static func wipe(_ context: inout GraphicsContext, box: CGRect, area: CGRect, patch: Patch) {
        let shape = Path(roundedRect: box, cornerRadius: 4)
        let start = CGPoint(x: area.minX, y: 0)
        let end = CGPoint(x: max(area.maxX, area.minX + 1), y: 0)
        func gradient(_ colors: [UInt32]) -> Gradient {
            Gradient(stops: colors.enumerated().map { n, color in
                Gradient.Stop(color: Color(argb: color | 0xFF00_0000), location: (CGFloat(n) + 0.5) / CGFloat(colors.count))
            })
        }
        context.fill(shape, with: .linearGradient(gradient(patch.top), startPoint: start, endPoint: end))
        context.drawLayer { layer in
            layer.fill(shape, with: .linearGradient(gradient(patch.bottom), startPoint: start, endPoint: end))
            layer.blendMode = .destinationIn
            layer.fill(shape, with: .linearGradient(Gradient(colors: [.clear, .black]), startPoint: CGPoint(x: 0, y: box.minY),
                                                    endPoint: CGPoint(x: 0, y: box.maxY)))
        }
    }
}

/// A Turkish text with the controller's buttons in it ("R3", "✕") in their own colour.
enum ButtonText {
    static func of(_ text: String, letters: Color, buttons: Color) -> Text {
        ButtonNames.pieces(text).reduce(Text(verbatim: "")) { whole, piece in
            whole + Text(verbatim: piece.text).foregroundColor(piece.button ? buttons : letters)
        }
    }
}

/// The soft pictures of the blurs, made once each.
enum BlurPictures {
    private static let SCALE = 4
    private static let RADIUS = 3
    private static let made = NSCache<NSString, CGImage>()

    static func picture(_ blur: Blur) -> CGImage? {
        let key = "\(blur.width):\(blur.encode())" as NSString
        if let kept = made.object(forKey: key) { return kept }
        let (width, pixels) = blur.soft(scale: SCALE, radius: RADIUS)
        let height = pixels.count / max(width, 1)
        // 0xAARRGGBB words in the iPhone's byte order
        let data = pixels.withUnsafeBufferPointer { Data(buffer: $0) }
        guard width > 0, height > 0, let provider = CGDataProvider(data: data as CFData),
              let picture = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: 4 * width,
                                    space: CGColorSpaceCreateDeviceRGB(),
                                    bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedFirst.rawValue |
                                        CGBitmapInfo.byteOrder32Little.rawValue),
                                    provider: provider, decode: nil, shouldInterpolate: true, intent: .defaultIntent) else { return nil }
        made.setObject(picture, forKey: key)
        return picture
    }
}

/// Her zaman on this iPhone: the texts on the PS5's screen now, Turkish over English.
struct LiveTexts: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Heading(text: "Ekrandaki yazılar")
            ForEach(Array(model.livePatches.prefix(12).enumerated()), id: \.offset) { _, patch in
                VStack(alignment: .leading, spacing: 1) {
                    ButtonText.of(patch.turkish, letters: Ink.blue, buttons: Ink.green).font(Hand.font(19, bold: true))
                    if !patch.english.isEmpty {
                        Text(patch.english).font(Hand.font(14)).foregroundStyle(Ink.pencil)
                    }
                }
            }
            if model.livePatches.count > 12 {
                Hint(text: "Ve \(model.livePatches.count - 12) yazı daha. Hepsini görmek için Ekranı çevir'e bas.")
            }
        }
    }
}
