// SPDX-License-Identifier: AGPL-3.0-only
// Efelingo on the iPhone: four pages (Başla, Bağlantı, Çeviri, Yardım). The iPhone links to the PS5 itself, reads the
// English under the game and shows the Turkish on its own screen and on the television's Efelingo.
import EfelingoCore
import SwiftUI

@main
struct EfelingoApp: App {
    @StateObject private var model = AppModel()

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

    var body: some View {
        TabView {
            StartPage().tabItem { Label("Başla", systemImage: "play.circle") }
            LinkPage().tabItem { Label("Bağlantı", systemImage: "link") }
            TranslatePage().tabItem { Label("Çeviri", systemImage: "character.bubble") }
            HelpPage().tabItem { Label("Yardım", systemImage: "questionmark.circle") }
        }
    }
}

/// The last line about an action (a search, a pairing, a sign-in), at the top of a page.
struct MessageSection: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        if let message = model.message {
            Section {
                HStack(alignment: .top) {
                    Text(message)
                    Spacer()
                    Button {
                        model.message = nil
                    } label: {
                        Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary)
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }
}

// MARK: Başla

struct StartPage: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        NavigationStack {
            VStack(spacing: 20) {
                VStack(spacing: 10) {
                    Text(model.turkish.isEmpty ? (model.running ? "…" : "Türkçe burada görünür") : model.turkish)
                        .font(.system(size: 26, weight: .semibold))
                        .multilineTextAlignment(.center)
                        .foregroundStyle(model.turkish.isEmpty ? .secondary : .primary)
                        .frame(maxWidth: .infinity, minHeight: 120)
                    if !model.english.isEmpty {
                        Text(model.english)
                            .font(.callout)
                            .multilineTextAlignment(.center)
                            .foregroundStyle(.secondary)
                    }
                }
                .padding()
                .background(RoundedRectangle(cornerRadius: 16).fill(Color(.secondarySystemBackground)))

                Text(model.status)
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)

                if !model.ready {
                    Text("Önce Bağlantı sekmesinden PSN ile giriş yap ve PS5'i eşleştir.")
                        .font(.callout)
                        .multilineTextAlignment(.center)
                }

                Picker("Okunan yer", selection: $model.area) {
                    Text("Alt kısım").tag("low")
                    Text("En alt").tag("lower")
                    Text("Geniş").tag("wide")
                }
                .pickerStyle(.segmented)
                .disabled(model.running)

                Button {
                    model.running ? model.stop() : model.start()
                } label: {
                    Text(model.running ? "Durdur" : "Başlat")
                        .font(.title3.weight(.semibold))
                        .frame(maxWidth: .infinity, minHeight: 50)
                }
                .buttonStyle(.borderedProminent)
                .tint(model.running ? .red : .accentColor)
                .disabled(!model.running && !model.ready)

                if model.running {
                    Text("Oynarken Efelingo açık ve önde kalsın; iPhone kilitlenince okuma durur.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                        .multilineTextAlignment(.center)
                }
                Spacer()
            }
            .padding()
            .navigationTitle("Efelingo")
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
                        Label("PSN girişi yapıldı", systemImage: "checkmark.circle.fill").foregroundStyle(.green)
                    }
                    Button(model.signedIn ? "PSN ile yeniden giriş yap" : "PSN ile giriş yap") { model.signingIn = true }
                } header: {
                    Text("1. PSN hesabı")
                } footer: {
                    Text("Sony'nin kendi sayfası açılır. Şifreni Efelingo görmez; yalnız hesap numaran bu iPhone'da saklanır.")
                }

                Section {
                    if let paired = model.paired {
                        Label("Eşli: \(paired)", systemImage: "checkmark.circle.fill").foregroundStyle(.green)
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
                                        .font(.caption).foregroundStyle(.secondary)
                                }
                                Spacer()
                                if model.chosenHost == console.host { Image(systemName: "checkmark") }
                            }
                        }
                        .foregroundStyle(.primary)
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
                    Text("2. PS5")
                } footer: {
                    Text("Kod için PS5'te: Ayarlar > Sistem > Uzaktan Oynatma > Cihazı Bağla.")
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
                    TextField("TV ekranındaki 4 haneli kod", text: $model.tvCode)
                        .keyboardType(.numberPad)
                    if !model.tvAddress.isEmpty {
                        Button("Televizyonu kaldır", role: .destructive) { model.dropTv() }
                    }
                } header: {
                    Text("3. Televizyon (isteğe bağlı)")
                } footer: {
                    Text("TV'de Efelingo açıksa Türkçe TV'de de görünür. TV yoksa Türkçe yalnız iPhone'da görünür.")
                }

                Section {
                    Button("PSN ve PS5 bilgilerini sil", role: .destructive) { confirmForget = true }
                }
            }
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
                    Text("Çeviren")
                } footer: {
                    Text(AppleEngine.supported
                         ? "Değişiklik bir sonraki Başlat'ta geçerli olur."
                         : "Telefonun kendi çevirisi iOS 18 ister. Bu iPhone'da Gemini kullanılır.")
                }

                if AppleEngine.supported {
                    Section {
                        Button("Türkçe dil paketini hazırla") { AppleEngine.open() }
                    } footer: {
                        Text("İlk seferde iPhone Türkçe paketini indirmek için izin ister.")
                    }
                }

                Section {
                    if model.geminiKeySet {
                        Label("Anahtar kayıtlı", systemImage: "key.fill")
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
                    Text("Gemini")
                } footer: {
                    Text("Anahtar yalnız bu iPhone'da saklanır. Google'a yalnız altyazı yazısı gider, ekran görüntüsü gitmez.")
                }
            }
            .navigationTitle("Çeviri")
        }
    }
}

// MARK: Yardım

struct HelpPage: View {
    var body: some View {
        NavigationStack {
            List {
                Section("İlk kurulum") {
                    Text("1. Bağlantı > PSN ile giriş yap.")
                    Text("2. PS5'te Ayarlar > Sistem > Uzaktan Oynatma > Cihazı Bağla. Çıkan 8 haneli kodu Bağlantı sayfasına yaz, Eşleş'e bas.")
                    Text("3. İstersen TV'de Efelingo'yu aç, Televizyonu bul'a bas ve TV'deki 4 haneli kodu yaz.")
                    Text("4. Başla > Başlat.")
                }
                Section("Oynarken") {
                    Text("Efelingo açık ve önde kalsın. iPhone kilitlenirse ya da başka uygulamaya geçersen okuma durur.")
                    Text("PS5'i aynı anda başka bir Uzaktan Oynatma uygulaması kullanıyorsa Efelingo bağlanamaz; önce onu kapat.")
                    Text("Altyazı okunmuyorsa Başla sayfasında okunan yeri değiştir.")
                }
                Section("Ücretsiz Apple hesabı") {
                    Text("Uygulama 7 günde bir yeniden yüklenmeli (Sideloadly ile bilgisayardan).")
                }
                Section("Gizlilik") {
                    Text("PSN şifren Sony'nin sayfasında kalır. PS5 anahtarları, hesap numaran ve Gemini anahtarın yalnız bu iPhone'da saklanır.")
                }
            }
            .navigationTitle("Yardım")
        }
    }
}
