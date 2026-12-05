// SPDX-License-Identifier: AGPL-3.0-only
// Reads the English on the PS5's picture inside the iPhone (Apple's Vision), as tv/app/.../Reader.kt does with ML Kit.
import CoreVideo
import EfelingoCore
import Foundation
import Vision

final class Reader {
    private(set) var lastMs = 0
    private var usual = 0.0          // milliseconds of one reading, smoothed
    private var readings = 0
    private static let SLOW_MS = 350.0

    /// One look takes so long that waiting for a second one would be felt.
    var slow: Bool { usual > Self.SLOW_MS }

    /// Lines between top and bottom (shares of the picture), as shares of the whole picture.
    func read(_ picture: CVPixelBuffer, top: Float, bottom: Float) -> [Line] {
        let started = DispatchTime.now().uptimeNanoseconds
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.recognitionLanguages = ["en-US"]
        // the cleaning after it expects the reading as it is, as from ML Kit
        request.usesLanguageCorrection = false
        // Vision counts from the bottom left; the results are shares of this region
        let region = CGRect(x: 0, y: CGFloat(1 - bottom), width: 1, height: CGFloat(bottom - top))
        request.regionOfInterest = region
        let handler = VNImageRequestHandler(cvPixelBuffer: picture, orientation: .up, options: [:])
        do {
            try handler.perform([request])
        } catch {
            logger.warning("okuma hatası: \(error.localizedDescription, privacy: .public)")
            return []
        }
        let lines: [Line] = (request.results ?? []).compactMap { observation in
            guard let text = observation.topCandidates(1).first?.string else { return nil }
            let b = observation.boundingBox
            let x = region.minX + b.minX * region.width
            let bottomEdge = region.minY + b.minY * region.height
            let w = b.width * region.width
            let h = b.height * region.height
            return Line(text, Box(Float(x), Float(1 - (bottomEdge + h)), Float(w), Float(h)))
        }
        lastMs = Int((DispatchTime.now().uptimeNanoseconds - started) / 1_000_000)
        // the first reading also loads the model
        readings += 1
        if readings == 2 {
            usual = Double(lastMs)
        } else if readings > 2 {
            usual = usual * 0.8 + Double(lastMs) * 0.2
        }
        return lines
    }
}

/// Average brightness of the band of a picture as 64x16 cells, from its luma plane.
func cells(_ picture: CVPixelBuffer, top: Float, bottom: Float) -> [Float] {
    CVPixelBufferLockBaseAddress(picture, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(picture, .readOnly) }
    let planar = CVPixelBufferIsPlanar(picture)
    guard let base = planar ? CVPixelBufferGetBaseAddressOfPlane(picture, 0) : CVPixelBufferGetBaseAddress(picture) else { return [] }
    let width = planar ? CVPixelBufferGetWidthOfPlane(picture, 0) : CVPixelBufferGetWidth(picture)
    let height = planar ? CVPixelBufferGetHeightOfPlane(picture, 0) : CVPixelBufferGetHeight(picture)
    let stride = planar ? CVPixelBufferGetBytesPerRowOfPlane(picture, 0) : CVPixelBufferGetBytesPerRow(picture)
    return EfelingoCore.cells(luma: base.assumingMemoryBound(to: UInt8.self), width: width, height: height, rowStride: stride,
                              top: top, bottom: bottom)
}
