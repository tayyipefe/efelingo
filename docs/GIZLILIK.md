# Efelingo Gizlilik Politikası

Son güncelleme: 17 Aralık 2026

Efelingo, PS5 oyunlarındaki İngilizce altyazıyı okuyup Türkçesini gösteren ve oyun oynarken İngilizce
öğrenmeye yardım eden ücretsiz, açık kaynaklı bir uygulamadır. Hesap açtırmaz, reklam göstermez,
kendisi kullanım istatistiği toplamaz ve kendine ait bir sunucusu yoktur.

## Kısaca

- PS5 görüntüsü telefonunda işlenir. Hiçbir yere gönderilmez ve kaydedilmez.
- Çeviri varsayılan olarak telefonun kendisinde yapılır.
- "Gemini" çeviricisini kendin seçersen, yalnızca altyazı yazıları senin Gemini anahtarınla Google'a gider.
- Dublajda "Google sesi"ni seçersen, yalnızca konuşmaların Türkçe yazısı senin Gemini anahtarınla Google'a gider.
- Öğren'de "Gemini öğretmen"i seçersen, defterdeki İngilizce cümleler kelime anlamları için senin Gemini anahtarınla Google'a gider.
- Bilgilerin yalnızca telefonunda durur. Uygulamayı silince hepsi silinir.

## Hangi bilgi, nereye gider

### PS5 görüntüsü

Uygulama PS5'e ev ağın üzerinden Remote Play ile bağlanır. Görüntü yalnızca üzerindeki yazıları okumak için
telefonda kullanılır; kaydedilmez ve internete gönderilmez.

"Okuyucu" görevinde şunlar yalnızca ev ağındaki kendi televizyonuna gönderilir: Türkçe yazılar, altyazının yeri ve
görünümü, ekran yazılarının altına konan küçük ve bulanık görüntü parçaları.

### PlayStation Network girişi

Giriş Sony'nin kendi sayfasında yapılır; Efelingo şifreni görmez. Sony'den yalnızca PS5 eşlemesi için gereken
hesap kimliği (Account ID) alınır. Bu kimlik ve PS5 eşleme anahtarları yalnızca telefonda saklanır ve yalnızca
PS5'e bağlanmak için kullanılır.

### Altyazı yazıları ve çeviri

- **Telefonda (varsayılan):** Çeviri Google ML Kit ile telefonun içinde yapılır; altyazılar telefondan çıkmaz.
  ML Kit, dil modellerini ilk kullanımda Google'dan indirir. Ayrıca Google'a teknik tanılama bilgileri gönderir:
  cihaz ve uygulama sürümü, seçilen diller, hata ve hız bilgileri ve rastgele bir kurulum kimliği. Google bunları
  başkalarıyla paylaşmadığını ve şifreli gönderdiğini söylüyor.
- **Gemini (isteğe bağlı):** Kendi Google AI Studio anahtarını girip bu çeviriciyi seçersen, çevrilecek altyazı
  yazıları Google'ın Gemini hizmetine gönderilir. Daha doğru çeviri için seçtiğin oyunun karakter adları ve
  terimleri de eklenir. Konuşmalarda "o, onu" gibi sözlerin doğru anlaşılması için aynı oyundaki son birkaç
  konuşma satırı (en çok 4 satır, toplam 500 harf) da yalnız bağlam olarak eklenir. Menü yazıları, tek kelimeler
  ve gizlediğin adları içeren satırlar bu bağlama girmez. Bağlam yalnız bellekte durur; oyun değişince ya da
  uygulama kapanınca silinir. Gemini seçili değilse hiçbir yere gitmez. Google, ücretsiz anahtarlarla gönderilen yazıları kendi kurallarına göre ürünlerini
  geliştirmek için kullanabilir. Gemini anahtarın yalnızca telefonunda saklanır.
- **Laptop (isteğe bağlı):** Yazılar ev ağındaki kendi bilgisayarındaki Efelingo'ya gider.

### Dublaj (Türkçe seslendirme)

Dublaj varsayılan olarak kapalıdır.

- **Cihazın sesi:** Türkçe yazı, cihazındaki metin okuma motoruyla sesli okunur. Türkçe ses cihaza indirilmişse
  hiçbir şey cihazdan çıkmaz. İndirilmemişse cihazın metin okuma motoru (çoğu telefonda Google'ınki) yazıyı
  okumak için kendi sunucusuna gönderebilir.
- **Google sesi (isteğe bağlı):** Seçersen, konuşma altyazılarının Türkçe yazısı senin Gemini anahtarınla Google'ın
  ses modeline gönderilir ve sesi geri gelir. Görüntü, karakter adları ya da başka bir şey gönderilmez. Google,
  ücretsiz anahtarlarla gönderilen yazıları kendi kurallarına göre kullanabilir.

### Öğrenme defteri ve çeviri hafızası

Öğrendiğin kelimeler, geçtikleri cümleler ve daha önce çevrilen ekranlar yalnızca telefonda saklanır.
"Anki'ye aktar" dersen bunlar senin seçtiğin yere bir dosya olarak yazılır.

Kelime anlamları varsayılan olarak telefonun içinde bulunur. Öğren sayfasında "Kelime anlamları"nda "Gemini
öğretmen"i seçersen, defterdeki İngilizce cümleler (birkaçı bir arada, oyunun adıyla) senin Gemini anahtarınla
Google'ın Gemini hizmetine gönderilir; kelimelerin o cümledeki anlamı ve cümlenin Türkçesi geri gelir ve defterde
saklanır. Görüntü gönderilmez. Google, ücretsiz anahtarlarla gönderilen yazıları kendi kurallarına göre
kullanabilir.

### Çeviri puanları (yalnız bilgisayar uygulaması)

Bilgisayardaki Efelingo'nun Kontrol sayfasında bir satırı seçip çevirisine "Daha iyi", "Aynı" ya da "Daha kötü"
diyebilirsin. Oyun sırasında bunu hiçbir şey sormaz. Puan verirsen şunlar yalnız bilgisayarındaki
`%APPDATA%\AltyaziTR\geri-bildirim.json` dosyasına yazılır: İngilizce satır, gösterilen Türkçe, çeviren motor,
oyunun adı, puan, tarih, okuma ve cevap süresi. Görüntü ya da anahtar yazılmaz. Bu dosya hiçbir yere gönderilmez.
Aynı satıra yeniden puan verirsen eskisi değişir. "Puanları sil" düğmesi hepsini siler.

### Ev ağı

Efelingo televizyonu, laptopu ve PS5'i ev ağında arar. Bu trafik ev ağından çıkmaz. Televizyondaki Efelingo'yu
açmak ve ona yazıyı oyunun üstünde gösterme iznini vermek için televizyonun ağ üzerinden hata ayıklama
bağlantısını kullanır; bunu yalnızca sen televizyonda izin verdikten sonra yapar.

## İzinler

- **İnternet ve ağ:** PS5'e, televizyona ve laptopa bağlanmak; dil modellerini indirmek; seçersen Gemini'ye sormak
  ve Google sesini almak.
- **Ekran kaydı:** Google Play sürümünde yoktur; orada oyun yalnızca PS5'ten okunur. Başka sürümlerde yalnızca
  "Ekrandan oku" seçildiğinde ve sen izin verdiğinde, ekrandaki altyazıyı okumak için kullanılır. Görüntü kaydedilmez.
- **Üstte gösterme:** Türkçe yazıyı oyunun üstünde göstermek için.
- **Bildirim:** Efelingo çalışırken bunu gösteren bildirim için.

## Paylaşım

Bilgilerini satmayız ve kimseyle paylaşmayız. Yukarıda yazılanlar dışında hiçbir yere gönderilmez.

## Silme

Uygulamanın içindeki şu düğmelerle silebilirsin: "Hafızayı sil", "Defteri sil", "PS5 eşlemesini sil" ve Gemini
anahtarı penceresindeki "Sil". Bilgisayar uygulamasında çeviri puanlarını Kontrol sayfasındaki "Puanları sil" siler.

Uygulamayı kaldırınca telefondaki bütün Efelingo bilgileri silinir.

## Çocuklar

Efelingo 13 yaşından küçük çocuklar için tasarlanmadı.

## Değişiklikler ve iletişim

Bu sayfa değişirse en üstteki tarih güncellenir. Sorular için:
https://github.com/tayyipefe/efelingo/issues

Kaynak kodun tamamı: https://github.com/tayyipefe/efelingo

---

# Efelingo Privacy Policy (English summary)

Last updated: 17 December 2026

Efelingo is a free, open-source app that reads the English subtitles of PS5 games, shows them in Turkish and helps
players learn English. It has no accounts, no ads, no analytics of its own and no server of its own.

- **PS5 picture:** received over the home network through Remote Play and used on the phone only to read text. It is
  never stored or sent to the internet. In "Okuyucu" mode, Turkish text, subtitle placement and small blurred image
  pieces are sent only to the user's own TV on the home network.
- **PlayStation Network:** sign-in happens on Sony's own page; the app never sees the password. Only the Account ID
  needed to pair with the PS5 is fetched. It and the PS5 pairing keys stay on the phone.
- **Translation:** by default on the device with Google ML Kit (subtitles do not leave the phone; ML Kit downloads
  language models and sends Google technical diagnostics: device and app version, chosen languages, errors and
  performance, and a random installation ID). If the user enters their own Gemini API key and picks
  Gemini, subtitle text plus the chosen game's names and terms is sent to Google's Gemini API, together with up to
  4 earlier spoken lines of the same game (500 characters at most, never menus or lines with hidden names) as
  context only; that context lives in memory and is cleared when the game changes or the app closes; Google may use text
  sent with free keys under its own terms. The key stays on the phone. A "Laptop" option sends text only to the
  user's own computer on the home network.
- **Dubbing (off by default):** "Cihazın sesi" reads the Turkish aloud with the device's own text-to-speech engine;
  if its Turkish voice is not downloaded, that engine may send the text to its own server. "Google sesi" sends only
  the Turkish text of spoken lines to Google's speech model with the user's own Gemini key, and gets the audio back.
- **Permissions:** network, notifications and drawing over other apps. The Google Play build never records the
  screen; other builds record it only when the user picks "Ekrandan oku". To open Efelingo on the user's TV and let
  it draw over the game, the phone uses the TV's network debugging only after the user allows it on the TV.
- **Learning notebook and translation memory:** stored on the phone only; exported to Anki only when the user asks.
  If the user picks "Gemini öğretmen" for word meanings, the notebook's English lines (with the game's name) are sent
  to Google's Gemini API with the user's own key, to get each word's meaning in its line; no picture is sent.
- **Translation scores (computer app only):** a "Daha iyi / Aynı / Daha kötü" score the user gives on the
  Kontrol page is stored only in `%APPDATA%\AltyaziTR\geri-bildirim.json` (English line, shown Turkish, engine,
  game, score, date, reading and answer time), never sent anywhere, and deleted with "Puanları sil".
- **Sharing:** no data is sold or shared beyond what is described above.
- **Deletion:** in-app delete options for memory, notebook, PS5 pairing and the Gemini key; uninstalling removes
  everything.
- **Children:** not designed for children under 13.
- **Contact:** https://github.com/tayyipefe/efelingo/issues
