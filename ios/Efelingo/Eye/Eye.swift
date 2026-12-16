// SPDX-License-Identifier: AGPL-3.0-only
// The reading of the PS5's picture on the iPhone, as EyeService.watch()/showing() on the Android phone: the band under
// the game is read when it changed, the PS5's lines are cleaned as CouchSubs does, they become talks, the talks are
// translated, and the Turkish goes to the television (and stands on the iPhone's own screen). Ekranı çevir and Her zaman
// read the whole picture, as gameScreen()/followLive() on Android: only the texts are translated; the picture never leaves
// the phone and is not saved.
import CoreGraphics
import CoreVideo
import EfelingoCore
import Foundation

final class Eye {
    struct Shown: Equatable {
        var english = ""
        var turkish = ""
    }

    private let store: PlayStore
    private let settings: Settings
    private let tell: (String) -> Void
    private let show: (Shown) -> Void
    /// Told once, when the PS5's first picture came (the screen may be darkened then).
    private let pictured: () -> Void
    /// Ekranı çevir: the picture asked for, with its Turkish.
    private let screened: (GameScreen) -> Void
    /// Her zaman: the texts of the screen now, and whether the phone keeps up.
    private let liveShown: ([Patch], Bool) -> Void
    private let reader = Reader()
    private let conversation = Conversation()
    private let tracker = TalkTracker()
    private let translator: Translator
    private let pool = DispatchQueue(label: "eye-translate", attributes: .concurrent)
    private let sender = DispatchQueue(label: "eye-tv")
    /// Her zaman's translations, one screen after another.
    private let liveWork = DispatchQueue(label: "eye-live")
    private let folder: URL
    private let tvTarget: (host: String, port: Int)?
    private let tvCode: String

    private let lock = NSLock()
    private var isRunning = false
    private var session: PictureSource?
    /// Deneme sahnesi: the made-up scene is read instead of the PS5's picture.
    private var demo = false
    private var playState: SessionState = .connecting
    private var tvLine: String?
    private var sentText: String?
    /// This iPhone as a sender to the television; a shown line is said again every LeaseStamp.renew (TvLease.kt).
    private let tvStamp = LeaseStamp.shared
    /// The last lines said in this game, for Gemini only (TalkContext.swift).
    private let talkContext = TalkContext()
    private var tvRenewal: [String: Any]?
    private var tvRenewals = 0
    private var status = ""
    private var seenPicture = false
    private var wholeAsked = false
    private var livePatches: [Patch] = []
    private var liveDone: (cells: [Float], patches: [Patch])?
    private var liveSlow = false
    /// The whole frame blurred, for the Bulanık box on the television.
    private var talkSheet: Blur?
    /// Screens were sent to the television: they are taken away at the end.
    private var patchesOnTv = false
    /// The screens of the game being played (reading thread only).
    private var screensOf: (game: String, memory: ScreenMemory)?
    /// Dublaj: the voice of the spoken lines (nil when off), and what Google's voice answered.
    private var dubber: Dubber?
    private let heard: (String) -> Void

    private static let PACE_SECONDS = 10.0

    init(store: PlayStore, settings: Settings, tell: @escaping (String) -> Void, show: @escaping (Shown) -> Void,
         pictured: @escaping () -> Void = {}, screened: @escaping (GameScreen) -> Void = { _ in },
         liveShown: @escaping ([Patch], Bool) -> Void = { _, _ in }, heard: @escaping (String) -> Void = { _ in }) {
        self.store = store
        self.settings = settings
        self.tell = tell
        self.show = show
        self.pictured = pictured
        self.screened = screened
        self.liveShown = liveShown
        self.heard = heard
        dubber = settings.dub == DubText.OFF ? nil : Dubber(settings: settings, heard: heard)
        tvTarget = TvLink.address(settings.tv)
        tvCode = settings.tvCode
        let order = engineOrder(settings.translator, laptopSet: false, geminiKeySet: !settings.geminiKey.isEmpty)
        // Apple's translation goes sentence by sentence and keeps the chosen game's names and terms, as ML Kit on Android
        let phone = PhoneEngine(machine: AppleMachine.translate, glossary: { Games.shared.currentGlossary })
        let engines: [Engine] = order.compactMap { kind in
            switch kind {
            case "gemini": return GeminiEngine(key: settings.geminiKey, pack: { Games.shared.current })
            case "phone": return AppleEngine.supported ? (order.count == 1 ? phone as Engine : Unkept(phone)) : nil
            default: return nil
            }
        }
        let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        self.folder = folder
        translator = Translator(cache: TextCache(file: folder.appendingPathComponent(cacheName(settings.translator))), engines: engines)
    }

    private var running: Bool {
        lock.lock(); defer { lock.unlock() }
        return isRunning
    }

    /// Starts the PS5 link and the reading; false (with a line for the person) when something is missing.
    func start() -> Bool {
        guard let console = store.console, let account = store.accountId else {
            tell("Önce Bağlantı sayfasından PSN girişi ve PS5 eşleşmesi yap.")
            return false
        }
        let session = StreamSession(console: console, accountId: account, onState: { [weak self] state in self?.played(state) },
                                    onMoved: { [store] moved in store.console = moved })
        lock.lock()
        isRunning = true
        self.session = session
        lock.unlock()
        session.start()
        Thread { [self] in watch(session) }.start()
        Thread { [self] in showing() }.start()
        if tvTarget != nil { sender.async { [self] in greetTv() } }
        return true
    }

    /// Deneme sahnesi: the made-up scene is read instead of the PS5's picture; the rest is as in a game, only its lines
    /// do not go to the lesson book.
    func startDemo(_ source: DemoSource) {
        lock.lock()
        isRunning = true
        demo = true
        session = source
        playState = .streaming(width: Int(DemoScene.size.width), height: Int(DemoScene.size.height))
        lock.unlock()
        source.start()
        Thread { [self] in watch(source) }.start()
        Thread { [self] in showing() }.start()
        if tvTarget != nil { sender.async { [self] in greetTv() } }
    }

    /// The Dublaj page changed: the voice changes while reading goes on.
    func renewDub() {
        let next = settings.dub == DubText.OFF ? nil : Dubber(settings: settings, heard: heard)
        lock.lock()
        let old = dubber
        dubber = next
        lock.unlock()
        old?.stop()
    }

    func stop() {
        lock.lock()
        isRunning = false
        let session = self.session
        self.session = nil
        let voice = dubber
        lock.unlock()
        voice?.stop()
        DispatchQueue.global().async {
            session?.stop()
        }
        leaveTv()
    }

    /// Ekranı çevir: the next picture is read whole. False while no picture of the PS5 came yet.
    func askWhole() -> Bool {
        lock.lock()
        defer { lock.unlock() }
        guard isRunning, seenPicture else { return false }
        wholeAsked = true
        return true
    }

    /// The phone's Ekranı çevir picture was closed: the television takes the texts away too.
    func hideScreenOnTv() {
        guard let target = tvTarget else { return }
        let body = TvLink.patches([], seconds: Patches.WHOLE_SECONDS, live: false, code: tvCode)
        sender.async { _ = LocalLink.post(host: target.host, port: target.port, path: "/patches", json: body) }
    }

    private func locked<T>(_ work: () -> T) -> T {
        lock.lock()
        defer { lock.unlock() }
        return work()
    }

    private func played(_ state: SessionState) {
        lock.lock()
        playState = state
        lock.unlock()
        tellPlay()
    }

    /// The PS5's line, with the television's part after it.
    private func tellPlay() {
        lock.lock()
        let line = demo ? ["Deneme sahnesi okunuyor", tvLine ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
            : PlayStatus.line(playState, fps: session?.framesPerSecond ?? 0, tv: tvLine)
        let changed = line != status
        status = line
        lock.unlock()
        if changed { tell(line) }
    }

    private func tellTv(_ text: String) {
        lock.lock()
        tvLine = text
        lock.unlock()
        tellPlay()
    }

    private func now() -> Double { ProcessInfo.processInfo.systemUptime }

    private func watch(_ session: PictureSource) {
        let change = ChangeWatch()
        let live = LiveScreen()
        let whole = ChangeWatch()
        let (top, bottom) = settings.band
        var heard: [Line] = []
        var lastPicture = -1.0
        var paceFrom = now()
        var looks = 0
        var toldAt = 0.0
        while running {
            let began = now()
            if let latest = session.latest(), latest.at != lastPicture {
                let picture = latest.picture
                let at = latest.at
                if lastPicture < 0 {
                    locked { seenPicture = true }
                    pictured()
                }
                lastPicture = at
                looks += 1
                if locked({ () -> Bool in
                    defer { wholeAsked = false }
                    return wholeAsked
                }) {
                    gameScreen(picture)
                    // the talk under the screen was not followed meanwhile
                    tracker.clear(now())
                    conversation.clear()
                    change.forget()
                    continue
                }
                if change.changed(cells(picture, top: top, bottom: bottom)) {
                    let lines = reader.read(picture, top: top, bottom: bottom)
                    heard = LineCleaner.clean(lines)
                    if !lines.isEmpty {
                        logger.debug("okuma \(self.reader.lastMs) ms | \(lines.map(\.text).joined(separator: " / "), privacy: .public)")
                    }
                    // the Bulanık box on the television stands on the game of this very picture, blurred
                    if tvTarget != nil && blurTalk {
                        let sheet = FramePixels(picture)?.sheet()
                        locked { talkSheet = sheet }
                    }
                }
                // a talk of the PS5 is born when its picture came, not when it was read
                for talk in tracker.feed(heard, at, slow: true) {
                    conversation.add(talk)
                    ask(talk)
                }
                if settings.wholeAlways { followLive(picture, talks: heard, live: live, whole: whole, began: began) }
            }
            shareLive(live)
            if began - toldAt >= 1 {
                toldAt = began
                tellPlay()
            }
            if began - paceFrom >= Self.PACE_SECONDS {
                let perSecond = Double(looks) / (began - paceFrom)
                logger.info("PS5 \(Int(session.framesPerSecond)) kare/sn, \(String(format: "%.1f", perSecond), privacy: .public) bakış/sn")
                paceFrom = began
                looks = 0
            }
            let took = now() - began
            let pause = min(max(1000 * max(0.12 - took, 0.35 * took), 20), 600)
            Thread.sleep(forTimeInterval: pause / 1000)
        }
    }

    /// The Turkish does not wait for the next reading, which may be a second away.
    private func showing() {
        var studied = ""
        var dubbed: (talk: Talk, text: String)?
        while running {
            let at = now()
            let shown = conversation.show(at)
            if let shown, shown.shownAt == at {
                logger.info("GÖSTER \(String(format: "%.1f", at - shown.bornAt), privacy: .public) sn sonra")
            }
            let text = shown?.turkish ?? ""
            tracker.own = text
            show(Shown(english: shown?.english ?? "", turkish: text))
            if let shown, !text.isEmpty, !(dubbed.map { $0.talk === shown && $0.text == text } ?? false) {
                // Dublaj: the line being said ends first; a newer Turkish of a waiting line takes its place
                dubbed = (shown, text)
                let speaker = splitSpeaker(Games.shared.current.fixSpeaker(shown.english)).speaker
                locked({ dubber })?.say(text, speaker: speaker, key: ObjectIdentifier(shown))
            }
            if let shown, !text.isEmpty, text != studied, shown.answersItsEnglish, !locked({ demo }) {
                // the line goes to the lesson book with its words, as on the Android phone; only with the Turkish of
                // its English as it stands now, never the Turkish of its start while it grew
                studied = text
                Lessons.shared.record(english: shown.english, turkish: text, game: Games.shared.current.game)
            }
            sendToTv(shown, text)
            Thread.sleep(forTimeInterval: 0.08)
        }
    }

    private func ask(_ talk: Talk) {
        let version = talk.version
        // a speaker read badly ("CAI - Run") becomes the game's name ("Cal: Run"), as on Android
        let english = Games.shared.current.fixSpeaker(talk.english)
        let begun = now()
        let game = Games.shared.current.game
        pool.async { [self] in
            talkContext.follow(game: game)
            let answer = translator.translate(english, context: talkContext.lines(leaving: [english]))
            if answer?.text.isEmpty == false { talkContext.add(english) }
            conversation.answer(talk, answer?.text ?? "", version)
            // Google's voice is asked at once, so the sound is there when the line is shown
            if let turkish = answer?.text { locked({ dubber })?.prepare(turkish, speaker: splitSpeaker(english).speaker) }
            logger.info("KONUŞMA \(answer?.engine ?? "cevap yok", privacy: .public) | \(String(format: "%.2f", self.now() - begun), privacy: .public) sn | \(english, privacy: .public) => \(answer?.text ?? "-", privacy: .public)")
        }
    }

    private func sendToTv(_ talk: Talk?, _ turkish: String) {
        guard let target = tvTarget, turkish != sentText else { return }
        sentText = turkish
        // the look is read at every line, so a change on the Görünüm page shows at once
        let look = settings.tvLook
        let sheet = look.box == TalkColors.BLUR && !look.paper && !turkish.isEmpty ? locked({ talkSheet }) : nil
        let body = TvLink.subtitle(english: talk?.english ?? "", turkish: turkish, box: talk?.box, code: tvCode,
                                   place: look.place, look: look.sent, sheet: sheet)
        keepOnTv(turkish.isEmpty ? nil : body)
        sender.async { [self] in
            tellTv(TvLink.state(LocalLink.post(host: target.host, port: target.port, path: "/subtitle",
                                               json: tvStamp.stamp(body))))
        }
    }

    private func keepOnTv(_ body: [String: Any]?) {
        let round: Int = locked {
            tvRenewal = body
            tvRenewals += 1
            return tvRenewals
        }
        if body != nil { renewTv(round) }
    }

    private func renewTv(_ round: Int) {
        sender.asyncAfter(deadline: .now() + LeaseStamp.renew) { [weak self] in
            guard let self, let target = self.tvTarget else { return }
            let line: [String: Any]? = self.locked { self.tvRenewals == round && self.isRunning ? self.tvRenewal : nil }
            guard var line else { return }
            line["renew"] = true
            _ = LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: self.tvStamp.stamp(line))
            self.renewTv(round)
        }
    }

    /// Tells at once whether the television is there; one that waits for its button opens its notebook.
    private func greetTv() {
        guard let target = tvTarget else { return }
        let answer = LocalLink.post(host: target.host, port: target.port, path: "/subtitle",
                                    json: tvStamp.stamp(TvLink.hide(code: tvCode)))
        tellTv(TvLink.state(answer))
        if case let .answered(body) = answer, body["waiting"] as? Bool == true {
            _ = LocalLink.post(host: target.host, port: target.port, path: "/open", json: ["code": tvCode])
        }
    }

    /// Nobody would take the last words away from the television.
    private func leaveTv() {
        guard let target = tvTarget else { return }
        if locked({ patchesOnTv }) {
            let body = TvLink.patches([], seconds: Patches.WHOLE_SECONDS, live: false, code: tvCode)
            sender.async { _ = LocalLink.post(host: target.host, port: target.port, path: "/patches", json: body) }
        }
        keepOnTv(nil)
        guard sentText?.isEmpty == false else { return }
        sentText = ""
        let body = tvStamp.stamp(TvLink.hide(code: tvCode))
        sender.async { _ = LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: body) }
    }

    /// The Bulanık box (not on the Defter look) stands on the game blurred.
    private var blurTalk: Bool {
        let look = settings.tvLook
        return look.box == TalkColors.BLUR && !look.paper
    }

    private func sendPatches(_ patches: [Patch], seconds: Double, live: Bool) {
        guard let target = tvTarget else { return }
        locked { patchesOnTv = true }
        let body = TvLink.patches(patches, seconds: seconds, live: live, code: tvCode)
        sender.async { _ = LocalLink.post(host: target.host, port: target.port, path: "/patches", json: body) }
    }

    // MARK: the whole screen

    /// The texts of the whole picture worth a Turkish, the wrapped lines of one text joined.
    private func screenTexts(_ picture: CVPixelBuffer, talks: [Line] = []) -> [Block] {
        LiveScreen().texts(reader.read(picture, top: 0, bottom: 1), talks: talks)
    }

    /// The patches of `blocks` with their colours, taken now: the next picture writes over this one. Without colours, a
    /// plain dark box.
    private func shells(_ picture: CVPixelBuffer, _ blocks: [Block]) -> [Patch] {
        if blocks.isEmpty { return [] }
        if let frame = FramePixels(picture) { return blocks.map { frame.patch($0) } }
        return blocks.map { Patch("", $0.box, 0xFF00_0000, english: $0.text, lineHeight: $0.lineHeight) }
    }

    /// The English of `shells` translated; texts without a Turkish are left out.
    private func translated(_ shells: [Patch]) -> [Patch] {
        if shells.isEmpty { return [] }
        let answers = translator.translate(shells.map(\.english))
        return zip(shells, answers).compactMap { shell, answer in
            guard let text = answer?.text, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
            var patch = shell
            patch.turkish = text
            return patch
        }
    }

    /// Ekranı çevir: the PS5's picture, once. Every English text on it is translated and the picture is shown with the
    /// Turkish on it on this iPhone, and on the television too. A reading that fails still shows the picture.
    private func gameScreen(_ picture: CVPixelBuffer) {
        let began = now()
        let image = FrameImage.of(picture)
        let blocks = screenTexts(picture)
        let patches = translated(shells(picture, blocks))
        logger.info("EKRAN (PS5) \(patches.count)/\(blocks.count) yazı, \(String(format: "%.1f", self.now() - began), privacy: .public) sn")
        screened(GameScreen(picture: image, patches: patches, found: blocks.count))
        if tvTarget != nil { sendPatches(patches, seconds: Patches.WHOLE_SECONDS, live: false) }
    }

    /// Her zaman, once a picture: a translation that came back is remembered when its screen still stands there; a
    /// changed screen is read again, and one seen before gets its Turkish at once, before the reading.
    private func followLive(_ picture: CVPixelBuffer, talks: [Line], live: LiveScreen, whole: ChangeWatch, began: Double) {
        let all = cells(picture, top: 0, bottom: 1)
        let done = locked { () -> (cells: [Float], patches: [Patch])? in
            defer { liveDone = nil }
            return liveDone
        }
        if let done, ScreenMemory.alike(ScreenMemory.print(done.cells), ScreenMemory.print(all)) {
            // the file is written on another thread: the reading does not wait for it
            let memory = screens()
            pool.async { memory.keep(done.cells, done.patches) }
        }
        if !live.ready(began) || !whole.changed(all) { return }
        if let known = screens().find(all) {
            locked { livePatches = known }
            logger.debug("HER ŞEY bilinen ekran, \(known.count) yazı")
        }
        let start = now()
        let seen = shells(picture, screenTexts(picture, talks: talks))
        let ms = (now() - start) * 1000
        live.read(now(), ms: ms)
        locked { liveSlow = live.slow }
        logger.debug("HER ŞEY \(seen.count) yazı, \(Int(ms)) ms")
        liveWork.async { [self] in
            let patches = translated(seen)
            locked { () -> Void in
                livePatches = patches
                liveDone = (all, patches)
            }
        }
    }

    /// The screens of the game being played: one file a game, on this iPhone only.
    private func screens() -> ScreenMemory {
        let game = Games.shared.current.game
        if let kept = screensOf, kept.game == game { return kept.memory }
        let file = MemoryFiles.screens(folder).appendingPathComponent(ScreenMemory.fileName(game))
        let memory = ScreenMemory(file: file)
        screensOf = (game, memory)
        return memory
    }

    /// The texts of Her zaman go where the Turkish goes: to the television, and on this iPhone's screen.
    private func shareLive(_ live: LiveScreen) {
        let always = settings.wholeAlways
        let (patches, slow) = locked { () -> ([Patch], Bool) in
            if !always { livePatches = [] }
            return (livePatches, liveSlow && always)
        }
        if !live.send(now(), patches) { return }
        liveShown(patches, slow)
        if tvTarget != nil { sendPatches(patches, seconds: LiveScreen.HOLD, live: true) }
    }
}

/// A picture of the PS5 translated as a whole: `found` texts were read on it, `patches` are their Turkish.
struct GameScreen {
    let picture: CGImage?
    let patches: [Patch]
    let found: Int
}
