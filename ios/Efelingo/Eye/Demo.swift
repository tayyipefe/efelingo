// SPDX-License-Identifier: AGPL-3.0-only
// "Deneme sahnesi", as DemoActivity.kt on the Android phone: a made-up game scene with English subtitles, read and
// translated as the PS5's picture would be, to try Efelingo without a PS5. The scene is drawn in memory only.
import CoreImage
import CoreVideo
import EfelingoCore
import UIKit

/// Where the pictures to read come from: the PS5, or the made-up scene.
protocol PictureSource: AnyObject {
    var framesPerSecond: Float { get }
    func latest() -> (picture: CVPixelBuffer, at: Double)?
    func start()
    func stop()
}

extension StreamSession: PictureSource {}

/// The scene of DemoActivity.kt: an evening sky, a sun, three hills and the subtitle at the bottom.
enum DemoScene {
    static let size = CGSize(width: 1280, height: 720)
    private static let pictures = CIContext(options: [.cacheIntermediates: false])

    /// The scene with this subtitle, in colour, for this iPhone's screen.
    static func image(_ text: String) -> CGImage? {
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        format.opaque = true
        let renderer = UIGraphicsImageRenderer(size: size, format: format)
        return renderer.image { context in draw(context.cgContext, text) }.cgImage
    }

    /// The scene as the PS5's decoder gives a picture: a brightness plane and a colour plane.
    static func picture(_ image: CGImage) -> CVPixelBuffer? {
        var made: CVPixelBuffer?
        let attributes = [kCVPixelBufferIOSurfacePropertiesKey: [String: Any]()] as CFDictionary
        let result = CVPixelBufferCreate(kCFAllocatorDefault, image.width, image.height,
                                         kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, attributes, &made)
        guard result == kCVReturnSuccess, let buffer = made else { return nil }
        pictures.render(CIImage(cgImage: image), to: buffer)
        return buffer
    }

    private static func colour(_ hex: Int) -> UIColor {
        UIColor(red: CGFloat((hex >> 16) & 0xff) / 255, green: CGFloat((hex >> 8) & 0xff) / 255,
                blue: CGFloat(hex & 0xff) / 255, alpha: 1)
    }

    private static func draw(_ c: CGContext, _ text: String) {
        let w = size.width
        let h = size.height
        let sky = [colour(0x22345c).cgColor, colour(0xc98a5a).cgColor] as CFArray
        if let gradient = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(), colors: sky, locations: [0, 1]) {
            c.drawLinearGradient(gradient, start: .zero, end: CGPoint(x: 0, y: h), options: [])
        }
        c.setFillColor(colour(0xf6d27a).cgColor)
        c.fillEllipse(in: CGRect(x: w * 0.72 - h * 0.09, y: h * 0.38 - h * 0.09, width: h * 0.18, height: h * 0.18))
        for (n, hex) in [0x3f4a63, 0x33404f, 0x1f2a33].enumerated() {
            let step = CGFloat(n)
            c.setFillColor(colour(hex).cgColor)
            c.move(to: CGPoint(x: 0, y: h))
            var x: CGFloat = 0
            while x <= w {
                let wave = sin(x / (w * 0.07) * (1 + 0.4 * step) + step)
                c.addLine(to: CGPoint(x: x, y: h * (0.55 + 0.12 * step) + h * 0.05 * wave))
                x += w / 80
            }
            c.addLine(to: CGPoint(x: w, y: h))
            c.closePath()
            c.fillPath()
        }
        let shadow = NSShadow()
        shadow.shadowColor = UIColor.black
        shadow.shadowOffset = CGSize(width: 1, height: 2)
        shadow.shadowBlurRadius = 5
        let lines = text.components(separatedBy: "\n")
        for (n, line) in lines.enumerated() where !line.isEmpty {
            let baseline = h * (0.90 - CGFloat(lines.count - 1 - n) * 0.05)
            write(line, size: h * 0.036, centre: w / 2, baseline: baseline, shadow: shadow)
        }
        write("Map", size: h * 0.024, left: w * 0.04, baseline: h * 0.95, shadow: shadow)
        write("HEALTH 80", size: h * 0.024, left: w * 0.04, baseline: h * 0.07, shadow: shadow)
    }

    /// White letters with a dark shadow, as games write their subtitles; `centre` or `left` places them.
    private static func write(_ text: String, size: CGFloat, centre: CGFloat? = nil, left: CGFloat = 0, baseline: CGFloat,
                              shadow: NSShadow) {
        let font = UIFont.systemFont(ofSize: size)
        let words = NSAttributedString(string: text, attributes: [.font: font, .foregroundColor: UIColor.white,
                                                                   .shadow: shadow])
        let wide = words.size().width
        let x = centre.map { $0 - wide / 2 } ?? left
        words.draw(at: CGPoint(x: x, y: baseline - font.ascender))
    }
}

/// The made-up scene as a source of pictures: a new picture ten times a second, drawn again only when its subtitle
/// changed.
final class DemoSource: PictureSource {
    private let lock = NSLock()
    private var began = 0.0
    private var running = false
    private var shown: (text: String, picture: CVPixelBuffer, image: CGImage)?

    var framesPerSecond: Float { 10 }

    func start() {
        lock.lock()
        began = now()
        running = true
        lock.unlock()
    }

    func stop() {
        lock.lock()
        running = false
        shown = nil
        lock.unlock()
    }

    func latest() -> (picture: CVPixelBuffer, at: Double)? {
        lock.lock()
        defer { lock.unlock() }
        guard running else { return nil }
        let at = (now() * 10).rounded(.down) / 10
        let text = DemoScript.text(at: at - began)
        if shown?.text != text {
            guard let image = DemoScene.image(text), let picture = DemoScene.picture(image) else { return nil }
            shown = (text, picture, image)
        }
        guard let shown else { return nil }
        return (shown.picture, at)
    }

    /// What the scene shows now, for this iPhone's screen.
    var image: CGImage? {
        lock.lock()
        defer { lock.unlock() }
        return shown?.image
    }

    private func now() -> Double { ProcessInfo.processInfo.systemUptime }
}
