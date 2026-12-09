// SPDX-License-Identifier: AGPL-3.0-only
// The Dublaj page: the Turkish of the spoken lines read aloud, by the iPhone's own voice or by Google's voice with the
// player's own key. Same choices as the Dublaj page of the Android phone.
import EfelingoCore
import SwiftUI

struct DubPage: View {
    @EnvironmentObject private var model: AppModel
    @State private var key = ""

    private var noteText: String {
        switch model.dub {
        case DubText.DEVICE:
            return !DeviceVoice.hasTurkish
                ? "Bu iPhone'da Türkçe ses bulunamadı. Ayarlar › Erişilebilirlik › Seslendirilen İçerik › Sesler › Türkçe'den bir ses indir."
                : "Ücretsiz, internetsiz. Biraz robot gibi konuşur. Daha güzel ses için: Ayarlar › Erişilebilirlik › Seslendirilen İçerik › Sesler › Türkçe › \"Gelişmiş\" sesi indir."
        case DubText.GOOGLE:
            return "Doğal ses. Kendi Gemini anahtarınla çalışır; Google'a yalnız Türkçe yazı gider. Google cevap vermezse o satırı iPhone'un sesi okur."
        default:
            return "Dublaj kapalı. Açınca oyundaki konuşmaların Türkçesi sesli okunur."
        }
    }

    var body: some View {
        NavigationStack {
            Form {
                MessageSection()
                Section {
                    Picker("Dublaj", selection: $model.dub) {
                        Text("Kapalı").tag(DubText.OFF)
                        Text("Cihazın sesi (ücretsiz)").tag(DubText.DEVICE)
                        Text("Google sesi (Gemini anahtarı)").tag(DubText.GOOGLE)
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                } header: {
                    Heading(text: "Türkçe seslendirme")
                } footer: {
                    Hint(text: noteText)
                }

                if model.dub == DubText.GOOGLE {
                    Section {
                        if model.geminiKeySet {
                            Label("Anahtar kayıtlı", systemImage: "key.fill").foregroundStyle(Ink.green)
                        } else {
                            SecureField("Gemini API anahtarı", text: $key)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled()
                            Button("Kaydet") {
                                model.saveGeminiKey(key)
                                key = ""
                            }
                            .disabled(key.trimmingCharacters(in: .whitespaces).isEmpty)
                        }
                        if let line = model.googleVoiceLine {
                            Text(line).font(Hand.font(16))
                                .foregroundStyle(model.googleVoiceSays == "works" ? Ink.green : Ink.red)
                        }
                    } header: {
                        Heading(text: "Gemini anahtarı")
                    } footer: {
                        Hint(text: model.geminiKeySet
                             ? "Çeviri sekmesindeki anahtarın aynısı. Değiştirmek ya da silmek için Çeviri sekmesine git."
                             : "Anahtar yalnız bu iPhone'da saklanır. Anahtarı aistudio.google.com'dan ücretsiz alabilirsin.")
                    }
                }

                if model.dub != DubText.OFF {
                    Section {
                        Picker("Hız", selection: $model.dubSpeed) {
                            Text("Normal").tag("normal")
                            Text("Hızlı").tag("fast")
                            Text("Çok hızlı").tag("faster")
                        }
                        .pickerStyle(.segmented)
                    } header: {
                        Heading(text: "Hız")
                    } footer: {
                        Hint(text: "Konuşmalar hızlı akıyorsa Hızlı ya da Çok hızlı'yı seç. Cümle hep sonuna kadar okunur; arada gelenler sıraya girer ve biraz hızlı okunur.")
                    }

                    Section {
                        Picker("Karakterler", selection: $model.dubVoices) {
                            Text("Ayrı sesler").tag("many")
                            Text("Tek ses").tag("one")
                        }
                        .pickerStyle(.segmented)
                    } header: {
                        Heading(text: "Karakterler")
                    } footer: {
                        Hint(text: "Altyazıda konuşanın adı yazıyorsa her karakter kendi sesiyle konuşur.")
                    }

                    Section {
                        Button {
                            model.trySample()
                        } label: {
                            Label("Sesi dene", systemImage: "play.circle")
                        }
                        .disabled(model.dub == DubText.GOOGLE && !model.geminiKeySet)
                    } footer: {
                        Hint(text: "Oyunun sesini biraz kıs ya da kulaklık tak. Ses, oyunu okuyan bu iPhone'dan çıkar.")
                    }
                }
            }
            .onPaper()
            .navigationTitle("Dublaj")
        }
    }
}
