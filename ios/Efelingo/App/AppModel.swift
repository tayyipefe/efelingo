// SPDX-License-Identifier: AGPL-3.0-only
// What the screens of the iPhone app show and do: the start and stop of the reading, the PSN sign-in, the pairing with
// the PS5, the finding of the television and the choice of the translator. Slow work runs off the main thread; what the
// screens show changes on the main thread only.
import EfelingoCore
import SwiftUI
import UIKit

final class AppModel: ObservableObject {
    let store: PlayStore
    let settings: Settings

    // the reading
    @Published private(set) var running = false
    @Published private(set) var status = "Hazır."
    @Published private(set) var english = ""
    @Published private(set) var turkish = ""

    // the PS5 link
    @Published private(set) var signedIn = false
    @Published private(set) var paired: String?
    @Published private(set) var consoles: [ConsoleInfo] = []
    @Published private(set) var searching = false
    @Published private(set) var pairing = false
    @Published var chosenHost = ""
    @Published var pinText = ""
    @Published var signingIn = false

    // the television
    @Published private(set) var tvs: [Found] = []
    @Published private(set) var findingTv = false
    @Published var tvAddress: String { didSet { settings.tv = TvLink.address(tvAddress).map { "\($0.host):\($0.port)" } ?? "" } }
    @Published var tvCode: String { didSet { settings.tvCode = tvCode } }
    @Published private(set) var tvName: String

    // the translation
    @Published var translator: String { didSet { settings.translator = translator } }
    @Published private(set) var geminiKeySet: Bool
    @Published var area: String { didSet { settings.area = area } }

    /// The place, size and colours of the Turkish on the television.
    @Published var tvLook: TvLook { didSet { if tvLook != oldValue { settings.tvLook = tvLook } } }

    // Dublaj: the Turkish read aloud (off | device | gemini), its speed and one voice or one per character
    @Published var dub: String { didSet { if dub != oldValue { settings.dub = dub; dubChanged() } } }
    @Published var dubSpeed: String { didSet { if dubSpeed != oldValue { settings.dubSpeed = dubSpeed; dubChanged() } } }
    @Published var dubVoices: String { didSet { if dubVoices != oldValue { settings.dubVoices = dubVoices; dubChanged() } } }
    /// What Google's voice last answered (works | wrong | quota | credit | offline | other), nil before it was asked.
    @Published private(set) var googleVoiceSays: String?
    private var tester: Dubber?

    // the screen
    @Published private(set) var dark = false
    @Published var dimOnStart: Bool { didSet { settings.dimOnStart = dimOnStart } }
    /// The game chosen; the reading uses it from the next line on, also while it runs.
    @Published var game: String {
        didSet {
            settings.game = game
            Games.shared.choose(game)
        }
    }
    private var brightness: CGFloat = 0.5

    // the whole screen (Ekranı çevir, Her zaman)
    /// "Her zaman": the whole screen is translated by itself; otherwise only on Ekranı çevir.
    @Published var wholeAlways: Bool { didSet { settings.wholeAlways = wholeAlways } }
    /// The picture asked with Ekranı çevir and its Turkish; nil while it is awaited.
    @Published private(set) var screen: GameScreen?
    @Published private(set) var screenAsked = false
    @Published var screenOpen = false
    /// Her zaman: the texts on the screen now, and whether the phone keeps up.
    @Published private(set) var livePatches: [Patch] = []
    @Published private(set) var liveSlow = false
    /// The translations and screens kept on this iPhone; nil while counted.
    @Published private(set) var memory: MemoryFiles.Tally?

    /// One line for the person after an action (a pairing, a sign-in, a search), nil when there is nothing to say.
    @Published var message: String?

    private var eye: Eye?
    /// Deneme sahnesi: the made-up scene stands on this screen while it is read; false closes it.
    @Published var demo = false
    private var demoSource: DemoSource?

    init() {
        let settings = Settings()
        store = PlayStore()
        self.settings = settings
        tvAddress = settings.tv
        tvCode = settings.tvCode
        tvName = settings.tvName
        translator = settings.translator
        geminiKeySet = !settings.geminiKey.isEmpty
        area = settings.area
        dimOnStart = settings.dimOnStart
        tvLook = settings.tvLook
        wholeAlways = settings.wholeAlways
        dub = settings.dub
        dubSpeed = settings.dubSpeed
        dubVoices = settings.dubVoices
        game = settings.game
        Games.shared.choose(settings.game)
        refreshLink()
        // the teacher of Öğren waits longer between its questions while the game is being read
        Lessons.shared.reading = { [weak self] in self?.running ?? false }
    }

    var ready: Bool { signedIn && paired != nil }

    private func refreshLink() {
        signedIn = store.accountId != nil
        paired = store.console?.description
    }

    private func onMain(_ work: @escaping () -> Void) { DispatchQueue.main.async(execute: work) }

    // MARK: the reading

    func start() {
        guard !running else { return }
        if translator == "phone" { AppleEngine.open() }
        let eye = makeEye()
        guard eye.start() else { return }
        self.eye = eye
        running = true
        status = "PS5'e bağlanılıyor..."
        UIApplication.shared.isIdleTimerDisabled = true
    }

    /// Deneme sahnesi: no PS5 is needed; a made-up scene is read on this screen and its Turkish comes under it.
    func startDemo() {
        guard !running else { return }
        if translator == "phone" { AppleEngine.open() }
        let eye = makeEye()
        let source = DemoSource()
        eye.startDemo(source)
        self.eye = eye
        demoSource = source
        running = true
        demo = true
        status = "Deneme sahnesi okunuyor"
        UIApplication.shared.isIdleTimerDisabled = true
    }

    /// The scene of Deneme sahnesi as it is now.
    var demoImage: CGImage? { demoSource?.image }

    private func makeEye() -> Eye {
        Eye(store: store, settings: settings, tell: { [weak self] line in
            self?.onMain { self?.status = line }
        }, show: { [weak self] shown in
            self?.onMain {
                guard let self else { return }
                if self.english != shown.english { self.english = shown.english }
                if self.turkish != shown.turkish { self.turkish = shown.turkish }
            }
        }, pictured: { [weak self] in
            self?.onMain {
                // only with a television: without one the Turkish stands on this screen; the made-up scene stays lit
                guard let self, self.running, !self.demo, self.dimOnStart, !self.settings.tv.isEmpty else { return }
                self.dim()
            }
        }, screened: { [weak self] screen in
            self?.onMain {
                guard let self, self.running else { return }
                // a picture closed before its Turkish came is not kept
                if self.screenOpen { self.screen = screen }
                self.screenAsked = false
            }
        }, liveShown: { [weak self] patches, slow in
            self?.onMain {
                guard let self, self.running else { return }
                self.livePatches = patches
                self.liveSlow = slow
            }
        }, heard: { [weak self] verdict in
            self?.onMain { if self?.googleVoiceSays != verdict { self?.googleVoiceSays = verdict } }
        })
    }

    func stop() {
        wake()
        eye?.stop()
        eye = nil
        running = false
        demo = false
        demoSource = nil
        english = ""
        turkish = ""
        screenOpen = false
        screen = nil
        screenAsked = false
        livePatches = []
        liveSlow = false
        status = "Durdu."
        UIApplication.shared.isIdleTimerDisabled = false
    }

    // MARK: Ekranı çevir

    /// The PS5's picture now, with every English text on it in Turkish, here (and on the television).
    func translateScreen() {
        guard running, let eye else { return }
        if screenAsked { screenOpen = true; return }
        guard eye.askWhole() else {
            message = "PS5'in görüntüsü daha gelmedi. Biraz bekle, sonra yeniden bas."
            return
        }
        wake()
        screenAsked = true
        screenOpen = true
    }

    func closeScreen() {
        screenOpen = false
        screen = nil
        if !screenAsked { eye?.hideScreenOnTv() }
    }

    // MARK: Hafıza

    private var memoryFolder: URL { FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0] }

    func countMemory() {
        let folder = memoryFolder
        DispatchQueue.global(qos: .utility).async { [self] in
            let tally = MemoryFiles.tally(folder)
            onMain { [self] in memory = tally }
        }
    }

    /// Every translation and screen kept on this iPhone is forgotten; the Öğren notebook stays.
    func clearMemory() {
        guard !running else {
            message = "Hafızayı silmek için önce Başla'da Durdur'a bas."
            return
        }
        MemoryFiles.clear(memoryFolder)
        memory = MemoryFiles.Tally(translations: 0, screens: 0)
        message = "Hafıza silindi."
    }

    // MARK: the screen

    /// Black screen at the lowest light; Efelingo goes on reading.
    func dim() {
        guard !dark else { return }
        brightness = UIScreen.main.brightness
        UIScreen.main.brightness = 0
        dark = true
    }

    /// The screen's light as before.
    func wake() {
        guard dark else { return }
        UIScreen.main.brightness = brightness
        dark = false
    }

    // MARK: PSN

    /// The end of Sony's sign-in page: the code is changed into the account ID (kept on the iPhone only).
    func signInFinished(code: String?, problem: String?) {
        signingIn = false
        guard let code else {
            message = problem ?? Psn.problemText(nil)
            return
        }
        message = "PSN hesabı alınıyor..."
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let result = PsnSignIn.accountId(code: code)
            onMain { [self] in
                switch result {
                case let .success(id):
                    store.accountId = id
                    message = "PSN girişi tamam. Şimdi PS5'i eşleştir."
                case let .failure(failure):
                    message = Psn.problemText(failure)
                }
                refreshLink()
            }
        }
    }

    // MARK: PS5

    func searchConsoles() {
        guard !searching else { return }
        searching = true
        message = nil
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let found = Chiaki.discover(timeoutMs: 3_000)
            onMain { [self] in
                searching = false
                consoles = found
                if let first = found.first(where: { $0.ps5 }) ?? found.first, chosenHost.isEmpty { chosenHost = first.host }
                if found.isEmpty {
                    message = "PS5 bulunamadı. PS5 açık mı (ya da dinlenme modunda mı), iPhone aynı Wi-Fi'da mı? " +
                        "İstersen PS5'in IP adresini elle yaz."
                }
            }
        }
    }

    func pair() {
        guard let account = store.accountId else {
            message = "Önce PSN ile giriş yap."
            return
        }
        guard let pin = Consoles.pin(pinText) else {
            message = "PS5'teki 8 haneli kodu yaz."
            return
        }
        guard TvLink.address(chosenHost) != nil else {
            message = "PS5'i seç ya da IP adresini yaz (örnek 192.168.1.20)."
            return
        }
        let host = TvLink.address(chosenHost)!.host
        let ps5 = consoles.first(where: { $0.host == host })?.ps5 ?? true
        pairing = true
        message = "PS5 ile eşleşiliyor..."
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let result = Chiaki.register(host: host, accountId: account, pin: pin, ps5: ps5)
            onMain { [self] in
                pairing = false
                switch result {
                case let .success(console):
                    store.console = console
                    pinText = ""
                    message = "PS5 eşleşti: \(console.name). Artık Başla sekmesinden başlatabilirsin."
                case let .failure(error):
                    message = error.failure.turkish
                }
                refreshLink()
            }
        }
    }

    /// Drops the PSN account and the pairing (the television and the translator stay).
    func forget() {
        if running { stop() }
        store.forget()
        consoles = []
        chosenHost = ""
        message = "PSN ve PS5 bilgileri silindi."
        refreshLink()
    }

    // MARK: the television

    func findTv() {
        guard !findingTv else { return }
        findingTv = true
        message = nil
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let found = LocalLink.findOthers().filter { $0.kind == "tv" }
            onMain { [self] in
                findingTv = false
                tvs = found
                // never chosen by itself: any device in the home network can answer, and the TV's code goes to the
                // chosen one, so the person picks the name that their own TV shows
                message = found.isEmpty
                    ? "Televizyon bulunamadı. TV'de Efelingo açık mı, iPhone aynı Wi-Fi'da mı? İstersen TV'nin IP adresini elle yaz."
                    : "Listeden kendi televizyonunu seç (adı TV'deki Efelingo'da yazar)."
            }
        }
    }

    func chooseTv(_ tv: Found) {
        tvAddress = "\(tv.address):\(tv.port)"
        tvName = tv.name.isEmpty ? tv.address : tv.name
        settings.tvName = tvName
        message = "Televizyon seçildi: \(tvName). Şimdi TV'deki Efelingo'nun Bağlantı sayfasındaki 4 haneli kodu (\"Bu ekranın kodu\") yaz."
    }

    /// The sample line on the television for a few seconds, in the look just chosen.
    func sampleOnTv() {
        guard let target = TvLink.address(settings.tv) else {
            message = "Önce Bağlantı sayfasında televizyonu seç."
            return
        }
        let code = settings.tvCode
        let look = tvLook
        let body = TvLink.subtitle(english: Placing.SAMPLE_ENGLISH_TEXT, turkish: Placing.SAMPLE_TURKISH,
                                   box: Placing.SAMPLE_ENGLISH, code: code, place: look.place, look: look.sent)
        message = "Örnek altyazı televizyona gönderiliyor..."
        DispatchQueue.global(qos: .userInitiated).async { [self] in
            let answer = LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: body)
            var shown = false
            if case let .answered(reply) = answer, reply["solo"] as? Bool != true { shown = true }
            onMain { [self] in
                message = shown ? "Örnek altyazı televizyonda. 5 saniye sonra kalkar." : TvLink.state(answer)
            }
            guard shown else { return }
            Thread.sleep(forTimeInterval: 5)
            // while Efelingo reads, the game's own lines take the TV back
            if DispatchQueue.main.sync(execute: { running }) { return }
            _ = LocalLink.post(host: target.host, port: target.port, path: "/subtitle", json: TvLink.hide(code: code))
        }
    }

    func dropTv() {
        tvAddress = ""
        tvCode = ""
        tvName = ""
        settings.tvName = ""
    }

    // MARK: the translation

    func saveGeminiKey(_ key: String) {
        settings.geminiKey = key
        geminiKeySet = !settings.geminiKey.isEmpty
        message = geminiKeySet ? "Gemini anahtarı kaydedildi (yalnız bu iPhone'da)." : "Gemini anahtarı silindi."
        // Google's voice needs the key: without it the iPhone's own voice reads
        if !geminiKeySet && dub == DubText.GOOGLE { dub = DubText.DEVICE } else { dubChanged() }
    }

    // MARK: Dublaj

    /// The reading takes the new voice at once; the sample is made again.
    private func dubChanged() {
        googleVoiceSays = nil
        tester?.stop()
        tester = nil
        eye?.renewDub()
    }

    /// Sesi dene: the sample sentence in the voice chosen.
    func trySample() {
        guard dub != DubText.OFF else { return }
        if tester == nil {
            tester = Dubber(settings: settings, heard: { [weak self] verdict in
                self?.onMain { self?.googleVoiceSays = verdict }
            })
        }
        tester?.say(AppModel.SAMPLE_VOICE, speaker: nil)
    }

    static let SAMPLE_VOICE = "Merhaba! Ben Efelingo. Oyundaki konuşmaları Türkçe okuyacağım."

    /// Google's answer in words, for the Dublaj page.
    var googleVoiceLine: String? {
        guard dub == DubText.GOOGLE, let says = googleVoiceSays else { return nil }
        return "Google sesi: \(GeminiSpeech.label(says))" + (says == "works" ? "" : ". Bu arada iPhone'un sesi okuyor.")
    }
}
