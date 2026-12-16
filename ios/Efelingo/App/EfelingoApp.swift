// SPDX-License-Identifier: AGPL-3.0-only
// Efelingo on the iPhone: seven pages (Başla, Görünüm, Dublaj, Öğren, Bağlantı, Çeviri, Yardım) in the notebook look of
// the Android app. The iPhone links to the PS5 itself, reads the English under the game and shows the Turkish on its own
// screen and on the television's Efelingo; Dublaj reads that Turkish aloud.
import EfelingoCore
import SwiftUI
import UserNotifications

@main
struct EfelingoApp: App {
    @StateObject private var model = AppModel()

    init() {
        Bars.style()
        UNUserNotificationCenter.current().delegate = EveningReminder.opener
        EveningReminder.update()            // the evenings ahead, with today's streak
        HomeBox.update(Lessons.shared.progress)
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(model)
                .modifier(AppleTranslationHost())
        }
    }
}

struct RootView: View {
    @EnvironmentObject private var model: AppModel
    @ObservedObject private var lessons = Lessons.shared
    @Environment(\.scenePhase) private var phase
    @State private var tab = NotebookTab.start
    /// The opening film, at every start of the app.
    @State private var intro = true

    var body: some View {
        VStack(spacing: 0) {
            Group {
                switch tab {
                case .start: StartPage()
                case .look: NavigationStack { LookPage() }
                case .dub: DubPage()
                case .learn: LearnPage()
                case .link: LinkPage()
                case .translate: TranslatePage()
                case .help: HelpPage()
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            TabStrip(selected: $tab)
        }
        .preferredColorScheme(.light)
        .tint(Ink.blue)
        .overlay {
            if model.dark { DarkScreen { model.wake() } }
        }
        .overlay {
            if intro {
                IntroFilm {
                    withAnimation(.easeOut(duration: 0.35)) { intro = false }
                }
                .transition(.opacity)
            }
        }
        .statusBarHidden(model.dark || intro)
        .persistentSystemOverlays(model.dark ? .hidden : .automatic)
        .onChange(of: phase) { now in
            if now != .active { model.wake() }
        }
        .onReceive(lessons.$askQuiz) { ask in
            if ask { tab = .learn }          // a touched evening reminder opens the quiz
        }
        .onReceive(lessons.$askGame) { ask in
            if ask { lessons.askGame = false; tab = .start }     // Öğren's "Oyuna dön"
        }
        .onOpenURL { url in
            // efelingo://sina from the home screen box
            if url.scheme == "efelingo" && url.host == "sina" { lessons.askQuiz = true }
        }
    }
}

/// The darkened screen while Efelingo reads (less battery, no light in the room); a touch brings the screen back.
struct DarkScreen: View {
    let wake: () -> Void

    var body: some View {
        Color.black
            .ignoresSafeArea()
            .overlay(alignment: .bottom) {
                Text("Ekran karartıldı, okuma sürüyor. Açmak için dokun.")
                    .font(Hand.font(14))
                    .foregroundStyle(Color.white.opacity(0.22))
                    .padding(.bottom, 40)
            }
            .contentShape(Rectangle())
            .onTapGesture(perform: wake)
    }
}

extension View {
    /// A form or list written on the notebook's paper.
    func onPaper() -> some View {
        scrollContentBackground(.hidden)
            .background(Paper())
            .font(Hand.font(17))
    }
}

/// The last line about an action (a search, a pairing, a sign-in), on a yellow note at the top of a page.
struct MessageSection: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        if let message = model.message {
            Section {
                HStack(alignment: .top) {
                    Text(message).foregroundStyle(Ink.tabText)
                    Spacer()
                    Button {
                        model.message = nil
                    } label: {
                        Image(systemName: "xmark.circle.fill").foregroundStyle(Ink.faint)
                    }
                    .buttonStyle(.plain)
                }
                .listRowBackground(Ink.note)
            }
        }
    }
}

// MARK: Başla

struct StartPage: View {
    @EnvironmentObject private var model: AppModel
    @State private var pickingGame = false

    private struct Area {
        let tag: String
        let name: String
    }

    private static let areas = [Area(tag: "low", name: "Alt kısım"), Area(tag: "lower", name: "En alt"),
                                Area(tag: "wide", name: "Geniş")]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 0) {
                    Text("Efelingo")
                        .font(Hand.logo(48))
                        .foregroundStyle(Ink.blue)
                        .background(alignment: .bottom) {
                            Ink.marker.opacity(0.85).frame(height: 16).rotationEffect(.degrees(-1.5)).offset(y: -8)
                        }
                    Text("Efe'nin İngilizce defteri").font(Hand.font(16)).foregroundStyle(Ink.faint)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Heading(text: "Son konuşma", underline: true)
                    if model.turkish.isEmpty {
                        Text(model.running ? "Altyazı bekleniyor…" : "Oyunda biri konuşunca Türkçesi buraya yazılır.")
                            .font(Hand.font(18))
                            .foregroundStyle(Ink.faint)
                    } else {
                        ButtonText.of(model.turkish, letters: Ink.blue, buttons: Ink.green).font(Hand.font(26, bold: true))
                    }
                    if !model.english.isEmpty {
                        Text(model.english).font(Hand.font(16)).foregroundStyle(Ink.pencil)
                        WordCards(english: model.english).padding(.top, 4)
                    }
                }
                .padding(.top, 6)
                .frame(maxWidth: .infinity, minHeight: 130, alignment: .topLeading)

                if model.running && !model.livePatches.isEmpty { LiveTexts() }

                StickyNote {
                    HStack(alignment: .top, spacing: 10) {
                        Circle()
                            .stroke(model.running ? Ink.green : Ink.red, lineWidth: 3)
                            .frame(width: 16, height: 16)
                            .padding(.top, 4)
                        VStack(alignment: .leading, spacing: 6) {
                            Text(model.status).font(Hand.font(16)).foregroundStyle(Ink.tabText)
                            if !model.ready {
                                Text("Önce Bağlantı sekmesinden PSN ile giriş yap ve PS5'i eşleştir.")
                                    .font(Hand.font(16, bold: true))
                                    .foregroundStyle(Ink.red)
                            }
                        }
                    }
                }

                VStack(alignment: .leading, spacing: 6) {
                    Heading(text: "Oyun")
                    Button {
                        pickingGame = true
                    } label: {
                        HStack(spacing: 10) {
                            Image(systemName: "gamecontroller").foregroundStyle(Ink.blue)
                            Text(model.game.isEmpty ? "Her oyun" : model.game)
                                .font(Hand.font(20, bold: true))
                                .foregroundStyle(Ink.blue)
                                .multilineTextAlignment(.leading)
                            Spacer(minLength: 8)
                            Text("Seç").font(Hand.font(16)).foregroundStyle(Ink.pencil)
                            Image(systemName: "chevron.right").font(.system(size: 13, weight: .semibold)).foregroundStyle(Ink.faint)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("Oyun: \(model.game.isEmpty ? "Her oyun" : model.game). Değiştirmek için dokun.")
                    Hint(text: model.game.isEmpty
                         ? "Oyununu seçersen kişi ve yer adları çevrilmez, oyunun terimleri doğru çevrilir."
                         : "Bu oyunun kişi ve yer adları çevrilmez, terimleri doğru çevrilir.")
                }
                .sheet(isPresented: $pickingGame) { GamePicker() }

                VStack(alignment: .leading, spacing: 10) {
                    Heading(text: "Okunan yer")
                    HStack(spacing: 8) {
                        ForEach(Self.areas, id: \.tag) { area in
                            Chip(text: area.name, chosen: model.area == area.tag) { model.area = area.tag }
                        }
                    }
                    .disabled(model.running)
                }

                VStack(alignment: .leading, spacing: 10) {
                    Heading(text: "Her şeyi çevir")
                    HStack(spacing: 8) {
                        Chip(text: "Basınca", chosen: !model.wholeAlways) { model.wholeAlways = false }
                        Chip(text: "Her zaman", chosen: model.wholeAlways) { model.wholeAlways = true }
                    }
                    Hint(text: model.wholeAlways
                         ? "Menüler, görevler, ekrandaki bütün yazılar kendiliğinden çevrilir; altyazı da sürer. Telefon yetişemezse \"Basınca\"ya dön."
                         : "Ekranın tamamı yalnız \"Ekranı çevir\"e basınca çevrilir. Düğmesi Başlat'tan sonra çıkar.")
                }

                VStack(alignment: .leading, spacing: 4) {
                    Toggle(isOn: $model.dimOnStart) {
                        Text("Başlayınca ekranı karart").font(Hand.font(17)).foregroundStyle(Ink.pencil)
                    }
                    .tint(Ink.green)
                    Hint(text: "TV seçiliyse (Okuyucu) PS5'in görüntüsü gelince iPhone ekranı kararır, okuma sürer. Dokununca açılır.")
                }

                Button {
                    model.running ? model.stop() : model.start()
                } label: {
                    HStack(spacing: 12) {
                        Image(systemName: model.running ? "stop.fill" : "play.fill")
                            .font(.system(size: 22, weight: .bold))
                            .foregroundStyle(model.running ? Ink.red : Ink.green)
                        Text(model.running ? "Durdur" : "Başlat")
                            .font(Hand.font(30, bold: true))
                            .foregroundStyle(Ink.blue)
                    }
                }
                .buttonStyle(MarkerButtonStyle(on: model.running))
                .disabled(!model.running && !model.ready)

                if !model.running {
                    VStack(alignment: .leading, spacing: 4) {
                        Chip(text: "Deneme sahnesi", chosen: false) { model.startDemo() }
                        Hint(text: "PS5'siz dene: uydurma bir oyun sahnesinin altyazısı okunur, Türkçesi altında çıkar.")
                    }
                }

                if model.running {
                    Button {
                        model.translateScreen()
                    } label: {
                        HStack(spacing: 12) {
                            Image(systemName: "text.viewfinder")
                                .font(.system(size: 22, weight: .bold))
                                .foregroundStyle(Ink.blue)
                            Text("Ekranı çevir")
                                .font(Hand.font(26, bold: true))
                                .foregroundStyle(Ink.blue)
                        }
                    }
                    .buttonStyle(MarkerButtonStyle(on: false))
                    Hint(text: "PS5'in ekranındaki bütün İngilizce yazılar (menü, görev, harita) Türkçesiyle burada görünür" +
                         (model.settings.tv.isEmpty ? "." : ", televizyonda da."))
                    if model.liveSlow {
                        Text("Her şeyi çevir bu telefonu yoruyor. Yavaşsa \"Basınca\" seç.")
                            .font(Hand.font(16, bold: true))
                            .foregroundStyle(Ink.red)
                    }
                    Chip(text: "Ekranı karart", chosen: false) { model.dim() }
                    Hint(text: "Oynarken Efelingo açık ve önde kalsın; iPhone kilitlenince okuma durur.")
                }

                Text(Version.text)
                    .font(.system(size: 12))
                    .foregroundStyle(Ink.version)
                    .frame(maxWidth: .infinity, alignment: .trailing)
            }
            .fullScreenCover(isPresented: $model.demo) {
                DemoSheet().environmentObject(model)
            }
            .padding(.leading, 30)
            .padding(.trailing, 20)
            .padding(.top, 12)
            .padding(.bottom, 16)
        }
        .background(Paper())
        .fullScreenCover(isPresented: $model.screenOpen) {
            ScreenSheet().environmentObject(model)
        }
    }
}

// MARK: Bağlantı

struct LinkPage: View {
    @EnvironmentObject private var model: AppModel
    @State private var confirmForget = false

    var body: some View {
        NavigationStack {
            Form {
                MessageSection()
                Section {
                    if model.signedIn {
                        Label("PSN girişi yapıldı", systemImage: "checkmark.circle.fill").foregroundStyle(Ink.green)
                    }
                    Button(model.signedIn ? "PSN ile yeniden giriş yap" : "PSN ile giriş yap") { model.signingIn = true }
                } header: {
                    Heading(text: "1. PSN hesabı")
                } footer: {
                    Hint(text: "Sony'nin kendi sayfası açılır. PS5'te oyun oynadığın PSN hesabıyla gir; başka bir hesapla girersen PS5 bağlanmaz (örneğin CE-110032-7 hatası). Şifreni Efelingo görmez; yalnız hesap numaran bu iPhone'da saklanır.")
                }

                Section {
                    if let paired = model.paired {
                        Label("Eşli: \(paired)", systemImage: "checkmark.circle.fill").foregroundStyle(Ink.green)
                    }
                    Button {
                        model.searchConsoles()
                    } label: {
                        HStack {
                            Text("PS5'i ara")
                            if model.searching { Spacer(); ProgressView() }
                        }
                    }
                    .disabled(model.searching)
                    ForEach(model.consoles, id: \.host) { console in
                        Button {
                            model.chosenHost = console.host
                        } label: {
                            HStack {
                                VStack(alignment: .leading) {
                                    Text(console.name.isEmpty ? (console.ps5 ? "PS5" : "PS4") : console.name)
                                    Text("\(console.host) · \(console.awake ? "açık" : "dinlenmede")")
                                        .font(Hand.font(13)).foregroundStyle(Ink.faint)
                                }
                                Spacer()
                                if model.chosenHost == console.host { Image(systemName: "checkmark").foregroundStyle(Ink.blue) }
                            }
                        }
                        .foregroundStyle(Ink.pencil)
                    }
                    TextField("PS5'in IP adresi (bulunamazsa)", text: $model.chosenHost)
                        .keyboardType(.decimalPad)
                    TextField("PS5'teki 8 haneli kod", text: $model.pinText)
                        .keyboardType(.numberPad)
                    Button {
                        model.pair()
                    } label: {
                        HStack {
                            Text("Eşleş")
                            if model.pairing { Spacer(); ProgressView() }
                        }
                    }
                    .disabled(model.pairing || !model.signedIn)
                } header: {
                    Heading(text: "2. PS5")
                } footer: {
                    VStack(alignment: .leading, spacing: 4) {
                        Hint(text: "1. PS5 açık olsun, iPhone ile aynı Wi-Fi'da.")
                        Hint(text: "2. PS5'te: Ayarlar > Sistem > Uzaktan Oynatma > \"Uzaktan Oynatmayı Etkinleştir\" açık olsun.")
                        Hint(text: "3. \"PS5'i ara\"ya bas, listeden PS5'ini seç.")
                        Hint(text: "4. PS5'te aynı yerde \"Cihazı Bağla\"ya bas. Ekranda 8 haneli bir kod çıkar (birkaç dakika geçerli).")
                        Hint(text: "5. O kodu yukarıya yaz, Eşleş'e bas. Bu bir kere yapılır.")
                    }
                }

                Section {
                    if !model.tvName.isEmpty || !model.tvAddress.isEmpty {
                        Label("Seçili: \(model.tvName.isEmpty ? model.tvAddress : model.tvName)", systemImage: "tv")
                    }
                    Button {
                        model.findTv()
                    } label: {
                        HStack {
                            Text("Televizyonu bul")
                            if model.findingTv { Spacer(); ProgressView() }
                        }
                    }
                    .disabled(model.findingTv)
                    ForEach(model.tvs, id: \.address) { tv in
                        Button(tv.name.isEmpty ? tv.address : "\(tv.name) (\(tv.address))") { model.chooseTv(tv) }
                    }
                    TextField("TV'nin IP adresi", text: $model.tvAddress)
                        .keyboardType(.decimalPad)
                    TextField("TV'deki 4 haneli kod (Bu ekranın kodu)", text: $model.tvCode)
                        .keyboardType(.numberPad)
                    if !model.tvAddress.isEmpty {
                        Button("Televizyonu kaldır", role: .destructive) { model.dropTv() }
                    }
                } header: {
                    Heading(text: "3. Televizyon (isteğe bağlı)")
                } footer: {
                    VStack(alignment: .leading, spacing: 4) {
                        Hint(text: "TV seçilince iPhone \"Okuyucu\" olur: PS5'i okur, Türkçesini televizyondaki Efelingo'ya gönderir. TV yoksa bu adımı geç: Türkçe iPhone'da görünür.")
                        Hint(text: "1. Android TV'de Efelingo uygulamasını aç. TV ile iPhone aynı Wi-Fi'da olsun.")
                        Hint(text: "2. Burada \"Televizyonu bul\"a bas, listeden TV'nin adını seç.")
                        Hint(text: "3. 4 haneli kod TV'nin ekranında yazar: TV'deki Efelingo'da Bağlantı sayfasında \"Bu ekranın kodu\" satırı. Onu buraya yaz.")
                        Hint(text: "4. Başla'ya basınca Türkçe TV'de de çıkar. Yazının yerini, boyunu ve rengini alttaki Görünüm sekmesinden seç.")
                    }
                }

                Section {
                    Button("PSN ve PS5 bilgilerini sil", role: .destructive) { confirmForget = true }
                }
            }
            .onPaper()
            .navigationTitle("Bağlantı")
            .sheet(isPresented: $model.signingIn) {
                NavigationStack {
                    PsnSignInView { code, problem in
                        DispatchQueue.main.async { model.signInFinished(code: code, problem: problem) }
                    }
                    .ignoresSafeArea(edges: .bottom)
                    .navigationTitle("PSN girişi")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button("Vazgeç") { model.signingIn = false }
                        }
                    }
                }
            }
            .confirmationDialog("PSN hesabı ve PS5 eşleşmesi bu iPhone'dan silinsin mi?", isPresented: $confirmForget,
                                titleVisibility: .visible) {
                Button("Sil", role: .destructive) { model.forget() }
                Button("Vazgeç", role: .cancel) {}
            }
        }
    }
}

// MARK: Çeviri

struct TranslatePage: View {
    @EnvironmentObject private var model: AppModel
    @State private var key = ""
    @State private var confirmClear = false

    private var memoryText: String {
        guard let count = model.memory else { return "Hafıza sayılıyor..." }
        if count.translations == 0 && count.screens == 0 {
            return "Hafıza boş. Çevrilen her yazı bu cihazda saklanır, bir daha anında gelir."
        }
        return "Hafızada yaklaşık \(count.translations) çeviri ve \(count.screens) ekran var. Hepsi bu cihazda; aynısı bir daha anında gelir."
    }

    var body: some View {
        NavigationStack {
            Form {
                MessageSection()
                Section {
                    Picker("Çeviren", selection: $model.translator) {
                        if AppleEngine.supported { Text("Telefon (Apple, internetsiz)").tag("phone") }
                        Text("Gemini (kendi anahtarın)").tag("gemini")
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                } header: {
                    Heading(text: "Çeviren")
                } footer: {
                    Hint(text: AppleEngine.supported
                         ? "Değişiklik bir sonraki Başlat'ta geçerli olur."
                         : "Telefonun kendi çevirisi iOS 18 ister. Bu iPhone'da Gemini kullanılır.")
                }

                if AppleEngine.supported {
                    Section {
                        Button("Türkçe dil paketini hazırla") { AppleEngine.open() }
                    } footer: {
                        Hint(text: "İlk seferde iPhone Türkçe paketini indirmek için izin ister.")
                    }
                }

                Section {
                    if model.geminiKeySet {
                        Label("Anahtar kayıtlı", systemImage: "key.fill").foregroundStyle(Ink.green)
                    }
                    SecureField(model.geminiKeySet ? "Yeni anahtar" : "Gemini API anahtarı", text: $key)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    Button("Kaydet") {
                        model.saveGeminiKey(key)
                        key = ""
                    }
                    .disabled(key.trimmingCharacters(in: .whitespaces).isEmpty)
                    if model.geminiKeySet {
                        Button("Anahtarı sil", role: .destructive) { model.saveGeminiKey("") }
                    }
                } header: {
                    Heading(text: "Gemini")
                } footer: {
                    Hint(text: "Anahtar yalnız bu iPhone'da saklanır. Google'a yalnız yazılar gider, ekran görüntüsü gitmez.")
                }

                Section {
                    Text(memoryText).font(Hand.font(16)).foregroundStyle(Ink.pencil)
                    if let count = model.memory, count.translations + count.screens > 0 {
                        Button("Hafızayı sil", role: .destructive) { confirmClear = true }
                            .disabled(model.running)
                    }
                } header: {
                    Heading(text: "Hafıza")
                } footer: {
                    Hint(text: model.running ? "Silmek için önce Başla'da Durdur'a bas." : "Öğren defteri silinmez.")
                }
            }
            .onPaper()
            .navigationTitle("Çeviri")
            .onAppear { model.countMemory() }
            .alert("Hafızadaki bütün çeviriler ve ekranlar silinsin mi? Öğren defteri kalır. Geri alınamaz.",
                   isPresented: $confirmClear) {
                Button("Sil", role: .destructive) { model.clearMemory() }
                Button("Vazgeç", role: .cancel) {}
            }
        }
    }
}

// MARK: Yardım

struct HelpPage: View {
    var body: some View {
        NavigationStack {
            List {
                Section {
                    Text("1. Bağlantı > PSN ile giriş yap. PS5'te oynadığın hesapla gir; başka hesap olursa PS5 bağlanmaz.")
                    Text("2. PS5'te Ayarlar > Sistem > Uzaktan Oynatma > Cihazı Bağla. Çıkan 8 haneli kodu Bağlantı sayfasına yaz, Eşleş'e bas.")
                    Text("3. İstersen iPhone'u \"Okuyucu\" yap, Türkçe televizyonda çıksın: TV'de Efelingo'yu aç, burada Bağlantı > Televizyonu bul'a bas. 4 haneli kod TV'deki Efelingo'nun Bağlantı sayfasında \"Bu ekranın kodu\" satırında yazar.")
                    Text("4. Başla > Başlat.")
                } header: {
                    Heading(text: "İlk kurulum")
                }
                Section {
                    Text("CE-110032-7 ya da \"bağlanamadı\": PSN girişi PS5'teki hesapla aynı mı? Değilse Bağlantı > PSN ile yeniden giriş yap.")
                    Text("PS5 bulunamıyor: PS5 açık ya da dinlenme modunda mı, iPhone aynı Wi-Fi'da mı? Olmazsa PS5'in IP adresini elle yaz (PS5'te Ayarlar > Ağ > Bağlantı Durumu).")
                    Text("\"Televizyonun kodu yanlış\": TV'deki Efelingo'da Bağlantı sayfasındaki kodu yeniden yaz.")
                } header: {
                    Heading(text: "Bağlanmıyorsa")
                }
                Section {
                    Text("Başla > Oyun'dan oynadığın oyunu seç: kişi ve yer adları İngilizce kalır, oyunun terimleri doğru çevrilir. Listede yoksa \"Her oyun\" ile de çalışır.")
                    Text("Efelingo açık ve önde kalsın. iPhone kilitlenirse ya da başka uygulamaya geçersen okuma durur.")
                    Text("PS5'i aynı anda başka bir Uzaktan Oynatma uygulaması kullanıyorsa Efelingo bağlanamaz; önce onu kapat.")
                    Text("Ekranı çevir: Başlat'tan sonra çıkar. Menü, görev, harita gibi ekrandaki bütün İngilizce yazılar Türkçesiyle bu telefonda (TV seçiliyse televizyonda da) görünür. Bir yazıya dokununca İngilizcesi çıkar.")
                    Text("Her şeyi çevir > Her zaman: ekrandaki yazılar sen basmadan çevrilir, altyazı da sürer. Daha önce çevrilen ekran (ana menü gibi) hafızadan anında gelir. Telefon yetişemezse \"Basınca\"ya dön.")
                    Text("Kol düğmeleri (R1, R2, R3, L1, L2, L3, ✕, ○, △, □) hiçbir oyunda çevrilmez; olduğu gibi kalır ve ayrı renkte görünür.")
                    Text("Altyazı okunmuyorsa Başla sayfasında okunan yeri değiştir.")
                    Text("PS5'siz denemek için Başla > Deneme sahnesi: uydurma bir sahnenin altyazısı okunur ve çevrilir.")
                    Text("Ekranı karart'a basınca iPhone ekranı kararır ama okuma sürer; dokununca açılır.")
                    Text("TV'deki Türkçenin yerini, boyunu ve rengini Görünüm sekmesinden seçersin. Çizilmiş TV'de yazıyı parmağınla kaydırırsın.")
                } header: {
                    Heading(text: "Oynarken")
                }
                Section {
                    Text("Oynarken duyulan her cümle Öğren sekmesine yazılır; kelimelerin Türkçesi altında durur.")
                    Text("Kelime sına'da bilemediğin kelime yakında yine sorulur, bildiğin seyrek sorulur. Üç kez bilinen kelime öğrenilmiş sayılır.")
                    Text("Anki'ye aktar ile anlamı bilinen kelimeleri Anki'ye kart olarak alabilirsin.")
                } header: {
                    Heading(text: "Öğren")
                }
                Section {
                    Text("Uygulama 7 günde bir yeniden yüklenmeli (Sideloadly ile bilgisayardan).")
                } header: {
                    Heading(text: "Ücretsiz Apple hesabı")
                }
                Section {
                    Text("PSN şifren Sony'nin sayfasında kalır. PS5 anahtarları, hesap numaran ve Gemini anahtarın yalnız bu iPhone'da saklanır.")
                    Text("Ekranı çevir'de yalnız yazılar çevrilir; PS5'in görüntüsü telefondan çıkmaz ve saklanmaz.")
                } header: {
                    Heading(text: "Gizlilik")
                }
                Section {
                    if let source = URL(string: Licenses.SOURCE) {
                        Link(destination: source) {
                            Text("Kaynak kod: GitHub'da aç").foregroundStyle(Ink.blue)
                        }
                    }
                    NavigationLink {
                        LicensePage()
                    } label: {
                        Text("Lisanslar (AGPL-3.0)").foregroundStyle(Ink.blue)
                    }
                    Text(Licenses.SONY).font(Hand.font(14)).foregroundStyle(Ink.faint)
                } header: {
                    Heading(text: "Lisans ve kaynak kod")
                }
            }
            .onPaper()
            .navigationTitle("Yardım")
        }
    }
}

/// The licence, the notices of every part and where the whole source is (AGPL-3.0 sections 4-6), as the Lisanslar
/// window of the Android app; ios/LICENSE and ios/NOTICE come with the app.
struct LicensePage: View {
    private static let text: String = {
        func read(_ name: String) -> String? {
            guard let url = Bundle.main.url(forResource: name, withExtension: nil) else { return nil }
            return try? String(contentsOf: url, encoding: .utf8)
        }
        return Licenses.page(notice: read("NOTICE"), license: read("LICENSE"))
    }()

    var body: some View {
        ScrollView {
            Text(Self.text)
                .font(.system(size: 13))
                .foregroundStyle(Ink.pencil)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.leading, 30)
                .padding(.trailing, 16)
                .padding(.vertical, 12)
        }
        .background(Paper())
        .navigationTitle("Lisanslar")
    }
}

/// Deneme sahnesi on this screen: the made-up scene as it is read, and its Turkish under it.
struct DemoSheet: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        VStack(spacing: 0) {
            TimelineView(.periodic(from: .now, by: 0.1)) { _ in
                ZStack {
                    Color.black
                    if let image = model.demoImage {
                        Image(decorative: image, scale: 1)
                            .resizable()
                            .aspectRatio(contentMode: .fit)
                    }
                }
            }
            VStack(alignment: .leading, spacing: 8) {
                Text(model.turkish.isEmpty ? "Türkçesi burada çıkar..." : model.turkish)
                    .font(Hand.font(22, bold: true))
                    .foregroundStyle(model.turkish.isEmpty ? Ink.faint : Ink.blue)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 10) {
                    Text(model.status)
                        .font(Hand.font(15))
                        .foregroundStyle(Ink.pencil)
                        .lineLimit(2)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Button("Kapat") { model.stop() }
                        .font(Hand.font(16, bold: true))
                        .foregroundStyle(Ink.blue)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 8)
                        .background(RoundedRectangle(cornerRadius: 9).fill(Ink.marker))
                }
                Hint(text: "Uydurma bir oyun sahnesi: altyazısı PS5'teki gibi okunur ve çevrilir" +
                     (model.settings.tv.isEmpty ? "." : ", Türkçesi televizyona da gider."))
            }
            .padding(16)
            .background(Ink.paper)
        }
        .background(Color.black.ignoresSafeArea())
    }
}
