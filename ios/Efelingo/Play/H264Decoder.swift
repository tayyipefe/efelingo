// SPDX-License-Identifier: AGPL-3.0-only
// Decodes the PS5's H.264 pictures with VideoToolbox (the iPhone's own decoder) into full-range NV12; the reading needs
// only the brightness (luma) plane, as on the Android phone (tv/app/src/main/cpp/video-decoder.c).
import CoreMedia
import CoreVideo
import Foundation
import VideoToolbox

final class H264Decoder {
    private var session: VTDecompressionSession?
    private var format: CMVideoFormatDescription?
    private var sps: [UInt8]?
    private var pps: [UInt8]?
    private let output: (CVPixelBuffer) -> Void

    /// output is called on the decoding thread with each picture.
    init(output: @escaping (CVPixelBuffer) -> Void) {
        self.output = output
    }

    deinit { close() }

    func close() {
        if let session {
            VTDecompressionSessionWaitForAsynchronousFrames(session)
            VTDecompressionSessionInvalidate(session)
        }
        session = nil
        format = nil
    }

    /// One access unit in Annex B; false when it could not be decoded (libchiaki then asks the PS5 for a key frame).
    func decode(_ data: UnsafeBufferPointer<UInt8>) -> Bool {
        var frame: [UnsafeBufferPointer<UInt8>] = []
        var newSps: [UInt8]?
        var newPps: [UInt8]?
        for unit in Self.units(data) {
            switch unit[0] & 0x1F {
            case 7: newSps = Array(unit)
            case 8: newPps = Array(unit)
            case 9: continue            // access unit delimiter
            default: frame.append(unit)
            }
        }
        if let s = newSps, let p = newPps, s != sps || p != pps || session == nil {
            close()
            sps = s
            pps = p
        }
        if session == nil, let s = sps, let p = pps, !open(s, p) { return false }
        if frame.isEmpty { return true }
        guard let session, let format else { return false }
        guard let sample = Self.sample(frame, format) else { return false }
        var info = VTDecodeInfoFlags()
        let status = VTDecompressionSessionDecodeFrame(session, sampleBuffer: sample, flags: [], infoFlagsOut: &info) {
            [output] status, _, image, _, _ in
            if status == noErr, let image { output(image) }
        }
        if status == kVTInvalidSessionErr {
            // the system took the decoder away (the app was in the background): a new one at the next key frame
            close()
            return false
        }
        return status == noErr
    }

    private func open(_ sps: [UInt8], _ pps: [UInt8]) -> Bool {
        var made: CMFormatDescription?
        let status = sps.withUnsafeBufferPointer { s in
            pps.withUnsafeBufferPointer { p -> OSStatus in
                let pointers: [UnsafePointer<UInt8>] = [s.baseAddress!, p.baseAddress!]
                let sizes = [s.count, p.count]
                return CMVideoFormatDescriptionCreateFromH264ParameterSets(allocator: kCFAllocatorDefault, parameterSetCount: 2,
                    parameterSetPointers: pointers, parameterSetSizes: sizes, nalUnitHeaderLength: 4, formatDescriptionOut: &made)
            }
        }
        guard status == noErr, let made else { return false }
        let attributes: [CFString: Any] = [
            kCVPixelBufferPixelFormatTypeKey: kCVPixelFormatType_420YpCbCr8BiPlanarFullRange,
            kCVPixelBufferIOSurfacePropertiesKey: [CFString: Any](),
        ]
        var created: VTDecompressionSession?
        let result = VTDecompressionSessionCreate(allocator: kCFAllocatorDefault, formatDescription: made, decoderSpecification: nil,
            imageBufferAttributes: attributes as CFDictionary, outputCallback: nil, decompressionSessionOut: &created)
        guard result == noErr, let created else { return false }
        VTSessionSetProperty(created, key: kVTDecompressionPropertyKey_RealTime, value: kCFBooleanTrue)
        format = made
        session = created
        return true
    }

    /// The units of the frame with 4-byte lengths in front (AVCC), as a sample for VideoToolbox.
    private static func sample(_ units: [UnsafeBufferPointer<UInt8>], _ format: CMVideoFormatDescription) -> CMSampleBuffer? {
        let total = units.reduce(0) { $0 + 4 + $1.count }
        var block: CMBlockBuffer?
        guard CMBlockBufferCreateWithMemoryBlock(allocator: kCFAllocatorDefault, memoryBlock: nil, blockLength: total,
                blockAllocator: kCFAllocatorDefault, customBlockSource: nil, offsetToData: 0, dataLength: total,
                flags: kCMBlockBufferAssureMemoryNowFlag, blockBufferOut: &block) == noErr, let block else { return nil }
        var offset = 0
        for unit in units {
            var length = UInt32(unit.count).bigEndian
            guard CMBlockBufferReplaceDataBytes(with: &length, blockBuffer: block, offsetIntoDestination: offset, dataLength: 4) == noErr,
                  CMBlockBufferReplaceDataBytes(with: unit.baseAddress!, blockBuffer: block, offsetIntoDestination: offset + 4,
                                                dataLength: unit.count) == noErr else { return nil }
            offset += 4 + unit.count
        }
        var sample: CMSampleBuffer?
        var size = total
        guard CMSampleBufferCreateReady(allocator: kCFAllocatorDefault, dataBuffer: block, formatDescription: format, sampleCount: 1,
                sampleTimingEntryCount: 0, sampleTimingArray: nil, sampleSizeEntryCount: 1, sampleSizeArray: &size,
                sampleBufferOut: &sample) == noErr else { return nil }
        return sample
    }

    /// The NAL units between the start codes (00 00 01 or 00 00 00 01).
    static func units(_ data: UnsafeBufferPointer<UInt8>) -> [UnsafeBufferPointer<UInt8>] {
        var starts: [Int] = []
        var i = 0
        let n = data.count
        while i + 2 < n {
            if data[i] == 0 && data[i + 1] == 0 && data[i + 2] == 1 {
                starts.append(i + 3)
                i += 3
            } else {
                i += 1
            }
        }
        var units: [UnsafeBufferPointer<UInt8>] = []
        for (k, begin) in starts.enumerated() {
            var end = k + 1 < starts.count ? starts[k + 1] - 3 : n
            while end > begin && data[end - 1] == 0 { end -= 1 }
            if end > begin { units.append(UnsafeBufferPointer(rebasing: data[begin..<end])) }
        }
        return units
    }
}
