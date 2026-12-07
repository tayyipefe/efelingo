// SPDX-License-Identifier: AGPL-3.0-only
// The reading of the PS5's picture on the iPhone, as EyeService.watch()/showing() on the Android phone: the band under
// the game is read when it changed, the PS5's lines are cleaned as CouchSubs does, they become talks, the talks are
// translated, and the Turkish goes to the television (and stands on the iPhone's own screen).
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
    private let reader = Reader()
    private let conversation = Conversation()
    private let tracker = TalkTracker()
    private let translator: Translator
    private let pool = DispatchQueue(label: "eye-translate", attributes: .concurrent)
    private let sender = DispatchQueue(label: "eye-tv")
    private let tvTarget: (host: String, port: Int)?
    private let tvCode: String

    private let lock = NSLock()
    private var isRunning = false
    private var session: StreamSession?
    private var playState: SessionState = .connecting
    private var tvLine: String?
    private var sentText: String?
    private var status = ""

    private static let PACE_SECONDS = 10.0

    init(store: PlayStore, settings: Settings, tell: @escaping (String) -> Void, show: @escaping (Shown) -> Void,
         pictured: @escaping () -> Void = {}) {
        self.store = store
        self.settings = settings
        self.tell = tell
        self.show = show
        self.pictured = pictured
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

    func stop() {
        lock.lock()
        isRunning = false
        let session = self.session
        self.session = nil
        lock.unlock()
        DispatchQueue.global().async {
            session?.stop()
        }
        leaveTv()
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
        let line = PlayStatus.line(playState, fps: session?.framesPerSecond ?? 0, tv: tvLine)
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

    private func watch(_ session: StreamSession) {
        let change = ChangeWatch()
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
                if lastPicture < 0 { pictured() }
                lastPicture = at
                looks += 1
                if change.changed(cells(picture, top: top, bottom: bottom)) {
                    let lines = reader.read(picture, top: top, bottom: bottom)
                    heard = LineCleaner.clean(lines)
                    if !lines.isEmpty {
                        logger.debug("okuma \(self.reader.lastMs) ms | \(lines.map(\.text).joined(separator: " / "), privacy: .public)")
                    }
                }
                // a talk of the PS5 is born when its picture came, not when it was read
                for talk in tracker.feed(heard, at, slow: true) {
                    conversation.add(talk)
                    ask(talk)
                }
            }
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
        while running {
            let at = now()
            let shown = conversation.show(at)
            if let shown, shown.shownAt == at {
                logger.info("GÖSTER \(String(format: "%.1f", at - shown.bornAt), privacy: .public) sn sonra")
            }
            let text = shown?.turkish ?? ""
            tracker.own = text
            show(Shown(english: shown?.english ?? "", turkish: text))
            if let shown, !text.isEmpty, text != studied {
                // the line goes to the lesson book with its words, as on the Android phone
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
        pool.async { [self] in
            let answer = translator.translate(english)
            conversation.answer(talk, answer?.text ?? "", version)
            logger.info("KONUŞMA \(answer?.engine ?? "cevap yok", privacy: .public) | \(String(format: "%.2f", self.now() - begun), privacy: .public) sn | \(english, privacy: .public) => \(answer?.text ?? "-", privacy: .public)")
        }
    }

    private func sendToTv(_ talk: Talk?, _ turkish: String) {
        guard let target = tvTarget, turkish != sentText else { return }
        sentText = turkish
        // the look is read at every line, so a change on the Görünüm page shows at once
        let look = settings.tvLook
        let body = TvLink.subtitle(english: talk?.english ?? "", turkish: turkish, box: talk?.box, code: tvCode,
                                   place: look.place, look: look.sent)
        sender.async { [self] in
            tellTv(TvLink.state(LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: body)))
        }
    }

    /// Tells at once whether the television is there; one that waits for its button opens its notebook.
    private func greetTv() {
        guard let target = tvTarget else { return }
        let answer = LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: TvLink.hide(code: tvCode))
        tellTv(TvLink.state(answer))
        if case let .answered(body) = answer, body["waiting"] as? Bool == true {
            _ = LocalLink.post(host: target.host, port: target.port, path: "/open", json: ["code": tvCode])
        }
    }

    /// Nobody would take the last words away from the television.
    private func leaveTv() {
        guard let target = tvTarget, sentText?.isEmpty == false else { return }
        sentText = ""
        let body = TvLink.hide(code: tvCode)
        sender.async { _ = LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: body) }
    }
}
