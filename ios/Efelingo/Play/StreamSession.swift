// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// Swift port of tv/app/src/main/kotlin/com/efe/altyazitr/play/StreamSession.kt.
import CoreVideo
import EfelingoCore
import Foundation
import os

let logger = Logger(subsystem: "com.efe.efelingo", category: "AltyaziTR")

func uptimeMs() -> Int64 { Int64(ProcessInfo.processInfo.systemUptime * 1000) }

/// What libchiaki's threads need of one native session; it stays alive until the native session is stopped.
private final class NativeContext {
    weak var owner: StreamSession?
    let generation: Int
    let decoder: H264Decoder

    init(owner: StreamSession, generation: Int) {
        self.owner = owner
        self.generation = generation
        decoder = H264Decoder { [weak owner] picture in owner?.frame(picture) }
    }
}

private let eventCallback: efl_event_cb = { user, type, reason, text in
    guard let user else { return }
    let context = Unmanaged<NativeContext>.fromOpaque(user).takeUnretainedValue()
    context.owner?.nativeEvent(context.generation, type, reason, text.map { String(cString: $0) })
}

private let sampleCallback: efl_sample_cb = { user, buffer, size, _, _ in
    guard let user, let buffer else { return true }
    let context = Unmanaged<NativeContext>.fromOpaque(user).takeUnretainedValue()
    return context.decoder.decode(UnsafeBufferPointer(start: buffer, count: size))
}

/// The picture of the game straight from the PS5 over Remote Play (libchiaki): H.264, 30 frames a second, 1080p or 720p
/// after frequent drops. It wakes a resting PS5 before the first connection, follows a PS5 that moved to another address
/// and connects again after a drop. It never sends any input: the player's controller stays the only one.
/// Everything that touches the native session runs on one queue; a generation number makes events of an old session harmless.
final class StreamSession {
    private var console: RegisteredConsole
    private let accountId: [UInt8]
    private let onState: (SessionState) -> Void
    private let onMoved: (RegisteredConsole) -> Void
    private let queue = DispatchQueue(label: "ps5-session")
    private let policy = ReconnectPolicy()
    private let wakePolicy = WakePolicy()
    private let quality = QualityFallback()
    private let watchdog = PictureWatchdog()

    private let lock = NSLock()
    private var running = false
    private var generation = 0

    // on the queue only
    private var native: UnsafeMutableRawPointer?
    private var context: Unmanaged<NativeContext>?
    private var nativeGeneration = 0
    private var connectedAt: Int64 = 0
    private var noPictureSessions = 0
    private var size = (1920, 1080)

    // the newest picture: written by the decoder's thread, taken by the reader
    private let frames = NSLock()
    private var published: (picture: CVPixelBuffer, at: Double)?
    private var countFrom: Int64 = 0
    private var counted = 0
    private var fps: Float = 0
    private var lastFrameAt: Int64 = 0

    init(console: RegisteredConsole, accountId: [UInt8], onState: @escaping (SessionState) -> Void,
         onMoved: @escaping (RegisteredConsole) -> Void) {
        self.console = console
        self.accountId = accountId
        self.onState = onState
        self.onMoved = onMoved
    }

    /// Frames a second over the last second; 0 when none came for two seconds.
    var framesPerSecond: Float {
        frames.lock(); defer { frames.unlock() }
        return uptimeMs() - lastFrameAt > 2_000 ? 0 : fps
    }

    /// The newest picture and when it came (seconds of uptime), nil before the first.
    func latest() -> (picture: CVPixelBuffer, at: Double)? {
        frames.lock(); defer { frames.unlock() }
        return published
    }

    func start() {
        let current = bump(true)
        queue.async { [self] in
            policy.reset()
            wakePolicy.reset()
            noPictureSessions = 0
            connect(current)
        }
    }

    /// Closes the link for good and waits a moment for the native session to end.
    func stop() {
        bump(false)
        let done = DispatchSemaphore(value: 0)
        queue.async { [self] in
            closeNative()
            done.signal()
        }
        _ = done.wait(timeout: .now() + 3)
    }

    @discardableResult
    private func bump(_ value: Bool) -> Int {
        lock.lock(); defer { lock.unlock() }
        running = value
        generation += 1
        return generation
    }

    private func isCurrent(_ value: Int) -> Bool {
        lock.lock(); defer { lock.unlock() }
        return running && generation == value
    }

    private func connect(_ current: Int) {
        if !isCurrent(current) || native != nil { return }
        if !Chiaki.available {
            emit(.stopped(kind: .other))
            return
        }
        emit(.connecting)
        let info = locate()
        switch wakePolicy.action(info?.awake) {
        case .connect:
            openSession(current)
        case .wake:
            logger.info("PS5 dinlenmede, uyandırılıyor")
            if !Chiaki.wake(console) { logger.warning("PS5 uyandırma paketi gönderilemedi") }
            waitForWake(current, deadline: uptimeMs() + Self.WAKE_MS)
        case .waitUntilOn:
            // the player turned the PS5 off after playing: it is not turned on again
            retry(current, .consoleClosed, 0)
        }
    }

    /// Our PS5 among the answers of the home network; a PS5 at a new address is followed there.
    private func locate() -> ConsoleInfo? {
        let saved = console
        let info = Consoles.find(saved, Chiaki.discover(also: saved.host))
        if let info, info.host != saved.host {
            logger.info("PS5 yeni adreste")
            console = saved.at(info.host)
            onMoved(console)
        }
        if info == nil { logger.info("PS5 aramaya cevap vermedi, yine de bağlanılıyor") }
        return info
    }

    private func waitForWake(_ current: Int, deadline: Int64) {
        schedule(Self.WAKE_POLL_MS) { [self] in
            if !isCurrent(current) { return }
            let info = locate()
            if info?.awake == true {
                openSession(current)
            } else if uptimeMs() < deadline {
                waitForWake(current, deadline: deadline)
            } else {
                retry(current, .notWoken, 0)
            }
        }
    }

    private func openSession(_ current: Int) {
        if !isCurrent(current) || native != nil { return }
        let c = console
        let height = quality.height
        size = (height >= 1080 ? 1920 : 1280, height)
        let made = Unmanaged.passRetained(NativeContext(owner: self, generation: current))
        var error: UnsafeMutablePointer<CChar>?
        let pointer = c.registKey.withUnsafeBufferPointer { key in
            c.morning.withUnsafeBufferPointer { morning in
                accountId.withUnsafeBufferPointer { account in
                    efl_session_start(c.host, key.baseAddress, key.count, morning.baseAddress, morning.count, account.baseAddress,
                                      Int32(size.0), Int32(size.1), c.ps5, sampleCallback, eventCallback, made.toOpaque(), &error)
                }
            }
        }
        guard let pointer else {
            let reason = error.map { String(cString: $0) } ?? "bilinmiyor"
            if let error { efl_free(error) }
            made.release()
            logger.warning("PS5 oturumu açılamadı: \(reason, privacy: .public)")
            retry(current, .other, 0)
            return
        }
        native = pointer
        context = made
        nativeGeneration = current
        logger.info("PS5 oturumu açılıyor: \(self.size.0)x\(self.size.1), 30 kare/sn")
    }

    /// On libchiaki's thread: carried to the queue (the session must never be stopped from its own callback).
    fileprivate func nativeEvent(_ current: Int, _ type: Int32, _ reason: Int32, _ text: String?) {
        switch type {
        case Native.EVENT_CONNECTED:
            queue.async { [self] in connected(current) }
        case Native.EVENT_LOGIN_PIN:
            queue.async { [self] in
                if nativeGeneration != current || native == nil { return }
                // a PS5 account with a sign-in passcode; Efelingo has no place for it
                logger.warning("PS5 giriş şifresi istedi; Efelingo şifre göndermez")
                bump(false)
                closeNative()
                emit(.stopped(kind: .other))
            }
        case Native.EVENT_QUIT:
            queue.async { [self] in quit(current, reason, text) }
        default:
            break
        }
    }

    private func connected(_ current: Int) {
        if nativeGeneration != current || native == nil { return }
        connectedAt = uptimeMs()
        wakePolicy.streamed()
        watchdog.started(connectedAt)
        logger.info("PS5'e bağlandı")
        emit(.streaming(width: size.0, height: size.1))
        watch(current)
    }

    private func quit(_ current: Int, _ reason: Int32, _ text: String?) {
        if nativeGeneration != current || native == nil { return }
        var errors: String?
        if reason == Native.QUIT_OTHER, let raw = efl_session_errors(native) {
            errors = String(cString: raw)
            efl_free(raw)
        }
        let kind = DisconnectKind.of(reason, [text, errors].compactMap { $0 }.joined(separator: "\n"))
        let sessionMs = streamedMs()
        logger.info("PS5 oturumu kapandı: \(String(describing: kind), privacy: .public) (\(text ?? "", privacy: .public)), \(sessionMs / 1000) sn sürdü")
        closeNative()
        if sessionMs > 0 { quality.dropped(kind, uptimeMs()) }
        retry(current, kind, sessionMs)
    }

    /// Every second: a connected session that gives no picture is opened again (it counts as a network drop).
    private func watch(_ current: Int) {
        schedule(1_000) { [self] in
            if nativeGeneration != current || native == nil || !isCurrent(current) { return }
            let now = uptimeMs()
            if !watchdog.stalled(now) {
                watch(current)
                return
            }
            if !watchdog.hadPicture { noPictureSessions += 1 }
            let sessionMs = streamedMs()
            logger.warning("PS5'ten görüntü gelmiyor (art arda görüntüsüz oturum \(self.noPictureSessions)); oturum yeniden kuruluyor")
            closeNative()
            quality.dropped(.noPicture, now)
            if noPictureSessions >= Self.MAX_NO_PICTURE_SESSIONS {
                bump(false)
                emit(.stopped(kind: .noPicture))
                return
            }
            retry(current, .noPicture, sessionMs)
        }
    }

    private func retry(_ current: Int, _ kind: DisconnectKind, _ sessionMs: Int64) {
        if !isCurrent(current) { return }
        guard let wait = policy.next(kind, sessionMs, uptimeMs()) else {
            logger.warning("PS5'e yeniden bağlanma bırakıldı: \(String(describing: kind), privacy: .public)")
            bump(false)
            emit(.stopped(kind: kind))
            return
        }
        logger.info("PS5 bağlantısı: \(String(describing: kind), privacy: .public), \(wait / 1000) sn sonra yeniden denenecek")
        emit(.waiting(kind: kind, retryInMs: wait))
        schedule(wait) { [self] in connect(current) }
    }

    private func streamedMs() -> Int64 { connectedAt == 0 ? 0 : max(1, uptimeMs() - connectedAt) }

    private func closeNative() {
        connectedAt = 0
        if watchdog.hadPicture { noPictureSessions = 0 }
        watchdog.ended()
        guard let pointer = native else { return }
        native = nil
        efl_session_stop(pointer)
        // no callback comes after the stop: the context can go
        context?.takeUnretainedValue().decoder.close()
        context?.release()
        context = nil
    }

    private func schedule(_ delayMs: Int64, _ task: @escaping () -> Void) {
        queue.asyncAfter(deadline: .now() + .milliseconds(Int(delayMs)), execute: task)
    }

    private func emit(_ state: SessionState) { onState(state) }

    /// On the decoder's thread: the picture becomes the newest one.
    fileprivate func frame(_ picture: CVPixelBuffer) {
        let now = uptimeMs()
        watchdog.frame(now)
        frames.lock()
        if now - countFrom > 3_000 {
            countFrom = now
            counted = 0
        }
        counted += 1
        if now - countFrom >= 1_000 {
            fps = Float(counted) * 1000 / Float(now - countFrom)
            countFrom = now
            counted = 0
        }
        lastFrameAt = now
        published = (picture, ProcessInfo.processInfo.systemUptime)
        frames.unlock()
    }

    private static let WAKE_MS: Int64 = 30_000
    private static let WAKE_POLL_MS: Int64 = 2_000
    private static let MAX_NO_PICTURE_SESSIONS = 3
}
