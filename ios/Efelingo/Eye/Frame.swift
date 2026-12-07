// SPDX-License-Identifier: AGPL-3.0-only
// The colours of the PS5's picture as the decoder gives it (brightness and colour planes), as PlayEye.colourPicture() and
// Luma.kt on the Android phone. The picture stays in the iPhone's memory: it is never sent and never saved.
import CoreImage
import CoreVideo
import EfelingoCore
import Foundation

/// The ARGB colour of any pixel of one picture, read while this object lives (the picture is locked meanwhile).
final class FramePixels {
    let width: Int
    let height: Int
    private let picture: CVPixelBuffer
    private let luma: UnsafePointer<UInt8>
    private let lumaStride: Int
    private let chroma: UnsafePointer<UInt8>?
    private let chromaStride: Int
    private let videoRange: Bool
    private let bgra: Bool

    init?(_ picture: CVPixelBuffer) {
        CVPixelBufferLockBaseAddress(picture, .readOnly)
        let format = CVPixelBufferGetPixelFormatType(picture)
        let wide: Int, tall: Int, luma: UnsafeMutableRawPointer, lumaStride: Int
        var chroma: UnsafeMutableRawPointer?
        var chromaStride = 0
        if CVPixelBufferGetPlaneCount(picture) >= 2, let y = CVPixelBufferGetBaseAddressOfPlane(picture, 0),
           let c = CVPixelBufferGetBaseAddressOfPlane(picture, 1) {
            wide = CVPixelBufferGetWidthOfPlane(picture, 0)
            tall = CVPixelBufferGetHeightOfPlane(picture, 0)
            luma = y
            lumaStride = CVPixelBufferGetBytesPerRowOfPlane(picture, 0)
            chroma = c
            chromaStride = CVPixelBufferGetBytesPerRowOfPlane(picture, 1)
        } else if let base = CVPixelBufferGetBaseAddress(picture) {
            wide = CVPixelBufferGetWidth(picture)
            tall = CVPixelBufferGetHeight(picture)
            luma = base
            lumaStride = CVPixelBufferGetBytesPerRow(picture)
        } else {
            CVPixelBufferUnlockBaseAddress(picture, .readOnly)
            return nil
        }
        if wide <= 0 || tall <= 0 {
            CVPixelBufferUnlockBaseAddress(picture, .readOnly)
            return nil
        }
        // nothing is kept before here: a picture that could not be read is unlocked above, a kept one in deinit
        self.picture = picture
        width = wide
        height = tall
        self.luma = UnsafePointer(luma.assumingMemoryBound(to: UInt8.self))
        self.lumaStride = lumaStride
        self.chroma = chroma.map { UnsafePointer($0.assumingMemoryBound(to: UInt8.self)) }
        self.chromaStride = chromaStride
        videoRange = format == kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange
        bgra = format == kCVPixelFormatType_32BGRA
    }

    deinit { CVPixelBufferUnlockBaseAddress(picture, .readOnly) }

    func pixel(_ x: Int, _ y: Int) -> UInt32 {
        if bgra {
            let p = luma + y * lumaStride + 4 * x
            return 0xFF00_0000 | UInt32(p[2]) << 16 | UInt32(p[1]) << 8 | UInt32(p[0])
        }
        var l = Int(luma[y * lumaStride + x])
        guard let chroma else { return FrameColour.argb(l, 128, 128) }
        let c = chroma + (y / 2) * chromaStride + (x / 2) * 2
        var cb = Int(c[0])
        var cr = Int(c[1])
        if videoRange {
            l = (l - 16) * 255 / 219
            cb = (cb - 128) * 255 / 224 + 128
            cr = (cr - 128) * 255 / 224 + 128
        }
        return FrameColour.argb(l, cb, cr)
    }

    /// The whole picture as small blurred cells, for the Bulanık box on the television.
    func sheet() -> Blur {
        Blur.of(pixel, width: width, height: height, region: Box(0, 0, 1, 1), cols: Blur.SHEET_WIDE, rows: Blur.SHEET_TALL)
    }

    /// A text of the screen where its English stands: the game around it blurred (the English goes under the blur), the
    /// colours over and under it, and its letters' colour.
    func patch(_ block: Block, turkish: String = "") -> Patch {
        let (top, bottom) = Backdrop.edges(pixel, width: width, height: height, box: block.box)
        let ink = Backdrop.ink(pixel, width: width, height: height, box: block.box, top: top, bottom: bottom)
        let place = Blur.around(block.box, lineHeight: block.lineHeight)
        let (cols, rows) = Blur.cells(place, lineHeight: block.lineHeight, width: width, height: height)
        let blur = Blur.of(pixel, width: width, height: height, region: place, cols: cols, rows: rows)
        let background = Backdrop.around(pixel, width: width, height: height, box: block.box)
        return Patch(turkish, block.box, background, english: block.text, top: top, bottom: bottom, ink: ink,
                     lineHeight: block.lineHeight, blur: blur)
    }
}

/// A copy of the picture to show on this iPhone's screen (Ekranı çevir), in memory only.
enum FrameImage {
    private static let context = CIContext(options: [.cacheIntermediates: false])

    static func of(_ picture: CVPixelBuffer) -> CGImage? {
        let image = CIImage(cvPixelBuffer: picture)
        return context.createCGImage(image, from: image.extent)
    }
}
