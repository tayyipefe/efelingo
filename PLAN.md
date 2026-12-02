# Altyazı TR — PS5 Türkçe Altyazı Uygulaması (Claude Code Planı)

Nov 29, 2026 · @Efe gunes

## Bu doküman nasıl kullanılır

Bu dokümanın tamamı Claude Code'a verilecek plan: önce bilgisayar (Windows) sürümü yapılıp denenecek, sonra aynı özellikler TV'ye taşınacak. Yarın üç adımda başlarsın.

1. Dokümanı laptopta aç ve Markdown olarak dışa aktar.
2. `C:\altyazi-tr` gibi kısa yollu, boş bir klasör oluştur. Dosyayı içine `PLAN.md` adıyla koy.
3. Claude Code'u o klasörde başlat ve şunu yaz:

> PLAN.md dosyasını baştan sona oku. Önce "Başlamadan önce" listesini benimle kontrol et, sonra Bölüm A'nın (PC) Faz P0 adımından başla. Her fazın sonunda dur ve bana test ettir.

Dışa aktaramazsan dokümanın tamamını kopyalayıp Claude Code'a yapıştırman da yeter.

## Başlamadan önce (Efe için, yaklaşık 20 dakika)

İlk gün sadece PC hazırlığı yeter; TV hazırlığı PC sürümü çalıştıktan sonra yapılır.

### PC için (ilk gün)

- [ ] Laptopa **PS Remote Play** uygulamasının Windows sürümünü kur ([Sony](https://www.playstation.com/support/games/playstation-remote-play-on-pc-and-mac/)). PS5'te **Ayarlar > Sistem > Uzaktan Oynatma** bölümünden Uzaktan Oynatma'yı aç.
- [ ] DualSense'i laptopa USB kablosuyla bağla, giriş yap ve bir oyunu açıp oynayabildiğini gör.
- [ ] Mümkünse PS5'i ve laptopu modeme kabloyla bağla.
- [ ] **Python 3.12** kur; kurulumda "Add python.exe to PATH" kutusunu işaretle. Kütüphaneleri Claude Code kuracak.
- [ ] Windows'un İngilizce OCR paketini kur: PowerShell'i yönetici olarak aç ve `Add-WindowsCapability -Online -Name "Language.OCR~~~en-US~0.0.1.0"` komutunu çalıştır ([winocr](https://pypi.org/project/winocr/)). Türkçe Windows'ta bu paket hazır gelmeyebilir.
- [ ] [Google AI Studio](https://aistudio.google.com/) sitesinden ücretsiz bir Gemini API anahtarı al. Anahtarı program ilk açılışta soracak; koda yazılmayacak.
- [ ] İstersen laptopu HDMI ile TV'ye bağla ve ekranı çoğalt; PC sürümünü TV'de de görürsün.
- [ ] Test için İngilizce altyazılı bir oyun seç ve oyunun altyazı ayarını aç.

### TV için (PC sürümü bittikten sonra)

En kritik kontrol TV'nin yazılım sürümü: PS Remote Play'in TV uygulaması Android TV OS 12 veya üstünü istiyor ([Sony](https://www.playstation.com/en-gb/support/games/remote-play-android-tv/)). TCL, Sony'nin doğruladığı cihazlar arasında yok ([APKMirror notu](https://apkmirror.com/apk/playstation-mobile-inc/ps-remote-play-android-tv/ps-remote-play-android-tv-tv-6-5-0-release)); bu yüzden önce kendimiz deniyoruz.

- [ ] TV'de **Ayarlar > Sistem > Hakkında** bölümünden modeli ve Android TV OS sürümünü not et. 12'den düşükse TV'ye bir Google TV Streamer veya Chromecast with Google TV takıp her şeyi onun üzerinde yaparız.
- [ ] PS5'te **Ayarlar > Sistem > Uzaktan Oynatma** bölümünden Uzaktan Oynatma'yı aç.
- [ ] TV'ye Google Play'den **PS Remote Play** uygulamasını kur. Telefonla QR okutarak giriş yap, DualSense'i TV'ye eşle ve bir oyunu açıp oynayabildiğini gör. DualSense dört cihaza kadar eşlenebiliyor.
- [ ] Mümkünse PS5'i modeme kabloyla bağla. Sony en az 5 Mbps, en iyi deneyim için 15 Mbps öneriyor.
- [ ] TV'de geliştirici modunu aç: **Ayarlar > Sistem > Hakkında > Android TV OS derlemesi** satırına 7 kez bas. Eski menülerde yol **Cihaz Tercihleri > Hakkında > Derleme** şeklindedir.
- [ ] **Geliştirici seçenekleri** içinden **USB hata ayıklama** ayarını, varsa **Ağ üzerinden hata ayıklama** ayarını da aç. Claude Code uygulamayı Wi-Fi üzerinden TV'ye bu sayede kuracak.
- [ ] TV'nin IP adresini not et (**Ayarlar > Ağ ve İnternet** > bağlı Wi-Fi ağı).
- [ ] Laptopa **Android Studio** uygulamasını varsayılan ayarlarla kur; Android SDK ve Java onunla geliyor.
- [ ] Laptop ile TV aynı Wi-Fi ağında olsun.
- [ ] Test için İngilizce altyazılı bir oyun seç ve oyunun altyazı ayarını aç.

## Claude Code için: görev ve bağlam

Görevin, aynı özelliklere sahip iki uygulama yazmak: önce Windows (PC) sürümü, sonra TCL Android TV sürümü. İkisi de PS Remote Play'deki İngilizce yazıları okuyup Türkçesini gösterecek.

- **Kullanıcı:** Efe. Web ve JavaScript geliştiricisi, Android'de yeni. Ona Türkçe cevap ver ve teknik terimleri kısaca açıkla.
- **Öncelik:** Bölüm A (PC) bitip Efe onaylamadan Bölüm B'ye (TV) geçme.
- **Ortam:** Windows laptop (Asus TUF A15), Python 3.12. TV sürümü için Android Studio; TV'ye ADB ile Wi-Fi üzerinden bağlanılacak.
- **Oyun akışı:** PC'de PS Remote Play'in Windows uygulaması, TV'de Android TV uygulaması açıktır. Bizim uygulama Remote Play'in üstünde çalışır.
- **TV cihazı:** TCL TV. Model ve Android sürümünü Efe'ye sor, `adb shell getprop ro.build.version.release` ile doğrula.
- **Ortak ayar dosyası:** iki sürüm aynı `settings.json` şemasını kullanır; PC'de hazırlanan oyun profilleri TV'ye aktarılabilir.
- **Uygulama:** adı "Altyazı TR", TV paket adı `com.efe.altyazitr`.

**Başarı ölçütleri**

1. Altyazı göründükten sonra Türkçesi en geç 1,5 saniyede çıkar. Bu bir başlangıç hedefi; ilk ölçümlerle güncellenir.
2. "Üstüne kapat" modunda ekranda tek altyazı görünür: Türkçe kutu İngilizceyi tamamen örter.
3. Kol girişi Remote Play'e gitmeye devam eder; Türkçe pencere oyunu engellemez.
4. Gemini kotası dolsa veya internet kesilse de çeviri çevrimdışı motorla sürer.
5. Ayarlar bir kez yapılır ve oyun profili olarak saklanır; her oyunda yeniden ayar gerekmez.

## Özellikler (tek seferde, tam liste)

Bütün özellikler ilk sürümde gelir; sonradan parça parça güncelleme yapılmaz. Hepsi ayarlardan açılıp kapatılabilir ve oyun profiline kaydedilir.

**Üç görüntü modu**

1. **Üstte:** Türkçe, İngilizce altyazının hemen üstünde; iki dil birden görünür.
2. **Üstüne kapat (tek altyazı):** Türkçe kutu İngilizceyi birebir örter, ekranda sadece Türkçe kalır. Kutunun rengi altyazının arka planından otomatik alınabilir, böylece yama gibi durmaz.
3. **Tam ekran çeviri:** menü, görev, eşya ve arayüz yazıları dahil ekrandaki bütün İngilizce kendi yerinde Türkçeye çevrilir. Kısayolla anlık çalışır ya da canlı modda ekran değiştikçe güncellenir.

| Özellik | Ne yapar | PC | TV |
| --- | --- | --- | --- |
| Arka plan rengi | Siyah, koyu gri, lacivert, özel renk ya da "Otomatik" (orijinal arka plandan örneklenir) | Var | Var |
| Saydamlık | Arka plan opaklığı %0-100; %0'da sadece yazı ve kontur kalır | Var | Var |
| Yazı | Boyut (kutuya otomatik sığdır ya da elle), renk, kalınlık, kontur ve gölge, yazı tipi | Var | Var |
| Konum | Otomatik (üstte ya da üstüne) veya elle, ince kaydırmayla | Fareyle sürükle | Ok tuşlarıyla |
| Altyazı alanı | Altyazının çıktığı bölgeyi seç; hazır alanlar | Fareyle çiz | Kare üzerinde oklarla |
| Oyun profilleri | Her oyunun alanı, modu ve görünümü ayrı saklanır | Var | Var, PC'den aktarılır |
| Çeviri motoru | Gemini (doğal dil) ve çevrimdışı motor; kota veya internet sorununda otomatik geçiş | Gemini + Argos | Gemini + ML Kit |
| Oyun bağlamı ve sözlük | Oyun adı, çevrilmeyecek adlar (karakter, yer), özel terimler, samimi ya da resmi ton | Var | Var |
| Filtreler | Sayılar, tek kelimelik HUD yazıları ve çok kısa parçalar çevrilmez; en az kelime ayarı | Var | Var |
| Geçmiş | Son 50 satırın İngilizce-Türkçe listesi; kaçan satırı tekrar okumak için | Yan panel | Liste ekranı |
| Kısayollar | Aç/kapat, gizle/göster, mod değiştir, tam ekranı şimdi çevir, son satırı tekrar göster | Klavye, isteğe bağlı kol kombinasyonu | Kumandada seçilen bir tuş |
| Önbellek | Çevrilen cümleler diske yazılır; tekrar gelen satır anında ve kota harcamadan gelir | Var | Var |
| Debug | Kırpılmış görüntü önizlemesi, ham OCR metni, OCR ve çeviri süreleri | Var | Var |

**"Üstüne kapat" neden PC'de kusursuz çalışır:** Türkçe pencere `SetWindowDisplayAffinity` ve `WDA_EXCLUDEFROMCAPTURE` ile ekran yakalamadan gizlenir. Monitörde görünür ama yakalanan karede hiç yer almaz ([Microsoft](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity)); program kutunun altındaki İngilizceyi okumaya devam eder. Android'de bu imkân yok; TV'de bu mod Faz T0'da test edilir (bkz. Bölüm B).

## Ortak çekirdek (iki sürümde aynı)

Uygulama her kareyi değil, sadece değişen altyazıyı okuyup çevirir; hem laptop hem TV ancak böyle yetişir. Aşağıdaki mantık iki sürümde aynıdır; sadece yakalama, OCR ve gösterme araçları platforma göre değişir.

&#91;embedded content: Altyazı TR veri akışı · 5 adım, 1 karar\]

Karar kutusu işin anahtarı: altyazı değişmedikçe OCR ve çeviri hiç çalışmaz.

### 1. Değişiklik tespiti

- Kırpılmış bölgeyi küçük gri tonlu bir görüntüye indir (ör. 64×16) ve önceki kareyle farkını ölç.
- Fark eşiğin altındaysa OCR çalıştırma.

### 2. OCR

- OCR motoru platforma göre değişir: PC'de Windows OCR, TV'de ML Kit (ayrıntılar Bölüm A ve B'de). İkisi de satır ve kelime kutularını verir; üstüne kapat ve tam ekran modları bu kutularla çalışır.
- Küçük yazıda doğruluk için kırpılmış görüntüyü gerekirse 1,5-2 kat büyüt.
- Satırları tek cümlede birleştir; 2 karakterden kısa ve harf oranı düşük sonuçları at.
- `ADI: metin` kalıbında konuşmacı adını çevirme, sadece metni çevir.
- Kararlılık: aynı (veya %90'dan fazla benzer) metin art arda 2 okumada gelirse çeviriye gönder. Böylece harf harf beliren altyazıda yarım cümle çevrilmez.

### 3. Çeviri

- `Translator` arayüzü ve iki motor:
  - `GeminiTranslator`: oyun bağlamı, sözlük ve tonla doğal Türkçe. Tam ekran modunda bütün bloklar tek istekte JSON listesi olarak gider. Güncel model adını AI Studio'dan kopyala, tahmin etme.
  - Çevrimdışı motor: PC'de Argos Translate (İngilizce → Türkçe paketi), TV'de ML Kit cihaz içi çeviri. Gemini hata verirse, kota dolarsa ya da internet yoksa kendiliğinden devreye girer ve köşede küçük bir "çevrimdışı" işareti çıkar.
- PC'de varsayılan motor Gemini; TV'deki varsayılan, dokümandaki açık soruya Efe'nin vereceği cevaba göre belirlenir.
- Gemini'nin ücretsiz kotası proje başına sayılır ve günlük kota Pasifik saatiyle gece yarısı sıfırlanır ([Google](https://ai.google.dev/gemini-api/docs/rate-limits)). Uzun oyunlarda kota dolabilir; bu yüzden önbellek ve otomatik geçiş zorunlu.
- Anahtar koda ve git'e girmez: PC'de ilk açılışta sorulur ve kullanıcı klasöründe saklanır; TV'de `local.properties` → `BuildConfig` yoluyla gelir.
- Zaman aşımı 3 sn. Önbellek kalıcıdır (SQLite); aynı cümle tekrar gelirse anında gösterilir.
- Gemini istem kuralları: sadece çeviriyi döndür, satır sayısını koru, sözlükteki adları çevirme, kısa ve doğal oyun Türkçesi kullan.

### 4. Tam ekran çeviri

- Bütün kareyi OCR'la. Kelimeleri satırlara, satırları yakınlık ve hizaya göre bloklara grupla (menü maddesi, paragraf, buton).
- Filtreleri uygula: sayılar, tek harfler, HUD değerleri ve sözlükteki adlar çevrilmez.
- Blokları tek istekte çevir. Her bloğu kendi kutusuna, orijinal arka plan rengiyle çiz; Türkçe genelde daha uzun olduğu için yazıyı kutuya sığdır.
- Ekranı 8×6'lık ızgaraya böl. Canlı modda sadece değişen hücrelerdeki blokları yeniden çevir; menüde imleç gezinince her şey baştan çevrilmez.
- Anlık modda kısayola basınca o anki ekran çevrilir. Ekran belirgin biçimde değişince ya da kısayola tekrar basılınca çeviri kalkar.

### 5. Görüntüleme kuralları

- "Otomatik" arka plan rengi: kutunun hemen dışındaki piksellerin medyanı. Yazı rengi bu renge göre en yüksek kontrastla seçilir.
- Üstüne kapat modunda kutu, İngilizce satır kutusundan her yönde birkaç piksel büyük olur; kenarda harf ucu kalmaz.
- Otomatik sığdırma: önce yazı boyutu küçülür (en fazla %70'e kadar), yetmezse kutu aşağı doğru büyür.
- Görünme ve kaybolmada 100 ms yumuşak geçiş olur, titreme olmaz.

### 6. Ayar dosyası ve profiller

- Tek bir `settings.json` şeması (`settings.schema.json` kök klasörde): genel ayarlar ve `profiles` listesi (oyun adı, alan, mod, renk, saydamlık, yazı, konum, sözlük, ton).
- PC'den dışa aktarılan profil dosyası TV'de içe aktarılabilir (flaş bellek ya da yerel ağ).
- Alanlar ve konumlar ekranın oranı olarak (0-1) saklanır; farklı çözünürlükte de doğru yere düşer.

## Bölüm A: PC sürümü (Windows)

PC sürümü Python ile yazılır ve PS Remote Play'in Windows penceresinin üstünde çalışır; önce bu sürüm bitirilip denenir.

**Teknoloji:** Python 3.12, PySide6 (ayar penceresi ve Türkçe katman), `venv` ve `requirements.txt`. Daha iyi bir gerekçe varsa (ör. C#) Efe'ye sorarak öner.

### A1. Ekran yakalama

- Remote Play penceresini Windows Graphics Capture ile yakala; `windows-capture` kütüphanesi pencereyi adıyla yakalayabiliyor ([PyPI](https://pypi.org/project/windows-capture/)). Pencere adı ayarlardan değiştirilebilsin.
- Pencere yakalaması siyah gelirse yedek yol: monitörün tamamını yakala ve pencerenin konumuna göre kırp.
- Saniyede 3-4 kare yeter. Sadece seçili alan işlenir; tam ekran modunda bütün kare.
- Remote Play penceresinin konumunu ve boyutunu takip et. Pencere taşınınca veya tam ekrana geçince Türkçe katman da onunla kayar.

### A2. OCR

- Windows'un kendi OCR motoru (`Windows.Media.Ocr`), `winocr` ya da `winrt` paketleriyle. Satır ve kelime kutularını verir ([winocr](https://pypi.org/project/winocr/)).
- İngilizce OCR paketi kurulu değilse ilk açılışta uyar ve kurulum komutunu göster.
- Küçük yazıda doğruluk için kırpılmış görüntüyü 2 kat büyütüp öyle oku.

### A3. Çeviri

- Gemini varsayılan, Argos Translate çevrimdışı yedek. Argos Türkçeyi destekliyor; dil paketleri ortalama 100 MB ([PyPI](https://pypi.org/project/argostranslate/)). Paket ilk açılışta bir kez indirilir.

### A4. Türkçe katman (overlay)

- Çerçevesiz, saydam, her zaman üstte ve tıklamayı geçiren bir pencere (`WS_EX_LAYERED`, `WS_EX_TRANSPARENT`, `WS_EX_NOACTIVATE`, `WS_EX_TOOLWINDOW`). Fare ve kol Remote Play'e gitmeye devam eder.
- Katmana `SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)` uygula; bu Windows 10 sürüm 2004 ve sonrasında çalışır ([Microsoft](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity)). "Üstüne kapat" modu buna dayanır; Faz P0'da doğrula.
- Monitör başına DPI farkındalığını aç ve koordinatları fiziksel pikselle hesapla. Yoksa %125 ölçekli ekranda kutular kayar.

### A5. Arayüz ve kısayollar

- Sistem tepsisinde simge: aç/kapat, mod, profil, ayarlar, çıkış.
- Ayar penceresi: Özellikler tablosundaki her ayar, canlı önizlemeyle.
- Alan seçimi: Remote Play'in son karesi dondurulur, alan fareyle çizilir.
- Konum: "Konumu düzenle" modunda katman tıklanabilir olur ve fareyle sürüklenir; Enter kaydeder.
- Genel kısayollar (değiştirilebilir): Ctrl+Alt+T aç/kapat, Ctrl+Alt+H gizle/göster, Ctrl+Alt+M mod değiştir, Ctrl+Alt+F tam ekranı şimdi çevir, Ctrl+Alt+R son satırı tekrar göster.
- İsteğe bağlı kol kombinasyonu: DualSense okunur ve Efe'nin seçtiği kombinasyon (ör. L3+R3'ü 1 saniye basılı tutmak) kısayol olur. Bu tuşlar oyuna da gider; oyunda zararsız bir kombinasyon seçilmeli.

### A6. Paketleme

- PyInstaller ile tek klasörlük `AltyaziTR.exe`.
- İlk açılış sihirbazı: OCR paketi kontrolü, Gemini anahtarı, Argos paketinin indirilmesi, Remote Play penceresinin bulunması.

## Bölüm B: TV sürümü (Android)

TV sürümü PC sürümü bittikten sonra Kotlin ile yazılır; aynı ayar şemasını ve aynı çekirdek mantığı kullanır.

**Teknoloji:** Kotlin, Gradle (Kotlin DSL), `minSdk 31`, `targetSdk` en güncel kararlı sürüm, tek modül. Arayüz sadece kumandayla (D-pad) kullanılabilmeli; Compose for TV veya klasik View, hangisi daha basitse. TV ana ekranında görünmesi için `LEANBACK_LAUNCHER` kategorisi ve bir banner ekle.

### B1. Ekran yakalama (`CaptureService`)

- Foreground service, `foregroundServiceType="mediaProjection"`. Android 14+ kurallarına uy: servisi `getMediaProjection()` çağrısından önce başlat, her oturumda kullanıcı onayı al, `createVirtualDisplay()` çağrısını token başına bir kez yap ([Android dokümanı](https://developer.android.com/media/grow/media-projection)).
- **Yöntem A (Standart):** VirtualDisplay → ImageReader (RGBA\_8888).
- **Yöntem B (Uyumluluk):** VirtualDisplay → H.264 encoder (MediaCodec) → decoder → ImageReader. TCL, Amlogic ve Hisense TV'lerde standart yol siyah kare verebiliyor, çünkü video ayrı bir donanım katmanında çiziliyor. Codec yolu bu sorunu çözüyor ([hyperion-android-reborn](https://github.com/evanwhitt/hyperion-android-reborn/wiki)). Remote Play görüntüsü de video olduğu için bu yöntem kritik.
- Art arda 10 kare tamamen siyahsa kullanıcıya "Uyumluluk moduna geç" öner. Ayarlardan elle de seçilebilsin.
- Bazı TCL yazılımlarında ekran kaydı onay penceresi hiç çıkmıyor. O durumda `adb shell appops` ile ekran yansıtma iznini ver (komut hyperion-android-reborn wiki'sinde).
- Android TV 14+ yakalama sırasında ekranda bir kayıt simgesi gösterebilir; bu normal.
- Saniyede 3-4 kare yeter. 1080p yakala ve sadece altyazı bölgesini kırp; TV zorlanırsa çözünürlüğü düşür.
- Alan ayarı için son 10 saniyeden saniyede 1 küçültülmüş tam kare sakla (bkz. Ekranlar ve kullanım akışı).

### B2. Türkçe altyazı penceresi (overlay)

- `TYPE_APPLICATION_OVERLAY` ile `FLAG_NOT_FOCUSABLE`, `FLAG_NOT_TOUCHABLE`, `FLAG_LAYOUT_IN_SCREEN`. Kol ve kumanda girdisi Remote Play'e gitmeye devam etmeli.
- Konum: altyazı bölgesinin hemen üstü, ayarlanabilir boşlukla.
- Görünüm: beyaz kalın yazı, yarı saydam siyah yuvarlatılmış arka plan, hafif gölge, en fazla 3 satır, ayarlanabilir yazı boyutu.
- İngilizce kaybolunca (art arda 2 boş okuma) Türkçeyi gizle.
- Kendi yazısını okuma sorunu: yakalama overlay'i de görür. Önlem 1: OCR sadece altyazı bölgesinde çalışır, Türkçe kutu bu bölgenin dışında durur. Önlem 2 (dene): overlay penceresine `FLAG_SECURE` ver ki yakalamada siyah görünsün; bu TV'de tüm ekranı karartırsa kaldır.

### B3. İzinler

- `SYSTEM_ALERT_WINDOW`: TV'de ayar ekranı yoksa uygulama içinde şu komutu göster: `adb shell appops set com.efe.altyazitr SYSTEM_ALERT_WINDOW allow`.
- `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_MEDIA_PROJECTION`, `POST_NOTIFICATIONS`, `INTERNET`.

### B4. Koordinatlar

- Altyazı bölgesini ekranın oranı olarak sakla (0-1 arası x, y, genişlik, yükseklik).
- Yakalama ve overlay aynı ekran ölçüsünü kullansın. Böylece 4K TV'de 1080p arayüzle kayma olmaz.

### B5. OCR ve çeviri motorları

- OCR: ML Kit Text Recognition v2 (Latin), modeli uygulamaya gömülü (bundled) sürüm.
- Çevrimdışı çeviri: ML Kit cihaz içi çeviri, İngilizce → Türkçe. Modeli ilk açılışta indir ve ilerlemeyi göster.

### B6. Üstüne kapat modu TV'de

Android'de bir pencereyi yakalamadan tamamen gizlemenin genel bir yolu yok; `FLAG_SECURE` pencereyi ancak siyah gösterir. Bu yüzden şu sırayla dene:

1. Tek uygulama yakalama: onay penceresi "tek uygulama" seçeneği sunuyorsa sadece Remote Play'i yakala; Türkçe katman karede görünmez.
2. Kısa gizleme: katmanı yaklaşık 700 ms'de bir, tek kare boyunca gizle ve o kareyi oku. Titreme fark ediliyorsa bırak.
3. İkisi de olmazsa TV'de bu mod kapalı kalır, "Üstte" modu kullanılır ve ayarlarda nedeni yazar.

### B7. Tam ekran çeviri ve kumanda tuşu

- Remote Play açıkken kumanda tuşunu yakalamak için tuş filtreleyen bir erişilebilirlik hizmeti (`AccessibilityService`) kullan. Efe kısayol tuşunu kendisi seçer (ör. renkli tuşlardan biri).
- Erişilebilirlik izni TV ayarlarından ya da adb ile verilir; `KURULUM.md` bunu anlatır.
- Tam ekran OCR TV işlemcisini zorlar: anlık mod varsayılan, canlı mod deneysel olsun.

## Ekranlar ve kullanım akışı

İki sürümde de akış aynı: Remote Play açılır, Altyazı TR başlatılır ve Türkçe kendiliğinden gelir. PC'de her şey fare ve kısayollarla, TV'de kumandayla yapılır.

**PC'de günlük kullanım**

1. PS Remote Play'i aç ve oyuna gir.
2. Altyazı TR'yi aç; Remote Play penceresini kendisi bulur ve tepside çalışmaya başlar.
3. Profil listesinden oyunu seç. İlk seferde yeni profil oluştur ve altyazı alanını fareyle çiz.
4. Oyna. Modu Ctrl+Alt+M ile değiştir, ekranın tamamını Ctrl+Alt+F ile çevir.

**PC ayar penceresi**

- Sol menü: Genel, Görünüm, Alan ve Konum, Çeviri, Profiller, Kısayollar, Geçmiş, Debug.
- Her değişiklik canlı önizlemede ve oyunun üstünde anında görünür.
- "Örnek altyazı göster" düğmesiyle oyun açmadan görünüm denenir.

**TV'de günlük kullanım**

1. TV'de Altyazı TR'yi aç ve BAŞLAT düğmesine bas.
2. Ekran yakalama onayını kabul et; sorarsa "Tüm ekran" seçeneğini seç.
3. Home tuşuyla çık, PS Remote Play'i aç ve oyuna gir.
4. Bitirince Altyazı TR'ye dönüp DURDUR düğmesine bas ya da bildirimden durdur.

**TV ana ekranı (tümü kumandayla)**

- Büyük BAŞLAT / DURDUR düğmesi ve durum yazısı: Çalışıyor, Model indiriliyor, İzin eksik.
- Hazır alanlar: "Alt orta (çoğu oyun)" varsayılan olsun (x %10-90, y %78-96). Ayrıca "Alt geniş" ve "Alt sol".
- Yazı boyutu: Küçük, Orta, Büyük, Çok büyük.
- Görüntü modu: Üstte, Üstüne kapat (B6 testine bağlı) veya Tam ekran. Renk, saydamlık, yazı ve profiller Özellikler tablosundaki gibi.
- Çeviri motoru: Cihaz içi (ML Kit) veya Gemini.
- Yakalama yöntemi: Standart veya Uyumluluk.
- "Örnek altyazı göster": oyun açmadan görünümü denemek için.
- Debug modu: köşede kırpılmış görüntünün küçük önizlemesi, ham OCR metni, OCR ve çeviri süresi (ms).

**TV'de altyazı alanını ayarlama**

Uygulama ön plana gelince Remote Play görünmez; bu yüzden ayar, yakalamanın sakladığı son karelerin üzerinde yapılır.

1. Efe BAŞLAT'a basıp oyuna geçer, ekranda bir altyazı görününce Altyazı TR'ye döner.
2. "Alanı ayarla" ekranı son 10 saniyenin karelerini gösterir; sol/sağ oklarla altyazılı kare seçilir.
3. Karenin üzerinde kırmızı çerçeve çıkar. Oklar taşır, OK tuşu taşı ve boyutlandır modları arasında geçer, Geri tuşu kaydeder.
4. Alan oyuna göre kaydedilmez, tek bir aktif alan vardır; Efe oyun değiştirince yeniden ayarlar.

## Fazlar ve test listeleri

Önce PC fazları (P0-P4) biter ve Efe onaylar; sonra TV fazları (T0-T5) başlar. Her fazın sonunda Efe test eder, onay verirse sonraki faza geçilir.

**Bölüm A — PC fazları**

### Faz P0: Yakalama ve katman testi (hedef bir saat)

1. Proje iskeletini kur: `pc/` klasörü, `venv`, `requirements.txt`, git.
2. Remote Play penceresini yakala ve 2 saniyede bir seçili alanı PNG olarak kaydet.
3. Tek bir kareyi Windows OCR ile oku ve metni konsola yaz.
4. Test katmanı aç: ekranın ortasına kırmızı bir kutu çiz, `WDA_EXCLUDEFROMCAPTURE` uygula ve kutunun yakalanan PNG'de görünmediğini doğrula.

- [ ] PNG'lerde oyun görüntüsü var
- [ ] OCR metni doğru
- [ ] Kırmızı kutu ekranda görünüyor ama PNG'de yok

### Faz P1: Altyazı hattı ("Üstte" modu)

Değişiklik tespiti, OCR, kararlılık, Gemini ve Argos çevirisi, önbellek ve "Üstte" modundaki Türkçe katman.

- [ ] Türkçe 1,5 saniye içinde İngilizcenin üstünde çıkıyor
- [ ] İnternet kesilince Argos'a geçiyor ve köşede "çevrimdışı" yazıyor
- [ ] Remote Play penceresi taşınınca katman da kayıyor

### Faz P2: "Üstüne kapat" ve görünüm ayarları

Üstüne kapat modu, otomatik arka plan rengi, saydamlık, yazı ayarları, sürükleyerek konum, fareyle alan çizme, hazır alanlar, oyun profilleri ve ayar penceresi.

- [ ] Üstüne kapat modunda ekranda sadece Türkçe görünüyor, İngilizce kenarlardan sızmıyor
- [ ] Saydamlık %0'dan %100'e kadar düzgün çalışıyor
- [ ] Profil değişince alan ve görünüm de değişiyor

### Faz P3: Tam ekran çeviri ve kalite

Tam ekran çeviri (anlık ve canlı), kısayollar, kol kombinasyonu, geçmiş paneli, oyun bağlamı, sözlük, filtreler, konuşmacı adı ve harf harf beliren altyazı.

- [ ] Bir menü ekranı Ctrl+Alt+F ile yerinde Türkçeye çevriliyor
- [ ] HUD sayıları ve sözlükteki adlar çevrilmiyor
- [ ] Geçmiş panelinde son satırlar görünüyor

### Faz P4: Paketleme

PyInstaller ile `AltyaziTR.exe`, ilk açılış sihirbazı, profil dışa aktarma ve Türkçe `KURULUM-PC.md`.

- [ ] Exe çift tıklayınca terminal açmadan çalışıyor
- [ ] 1 saatlik oyunda donma veya çökme yok
- [ ] Laptop HDMI ile TV'ye bağlıyken de doğru çalışıyor

**Bölüm B — TV fazları**

TV'de Faz T0 her şeyi belirler: Remote Play görüntüsü yakalanamıyorsa Plan B'ye geçilir.

### Faz T0: TV fizibilitesi (hedef yarım saat)

1. `adb connect <TV_IP>:5555` ile TV'ye bağlan; Efe TV'de çıkan onayı kumandayla kabul eder.
2. Kodsuz ön test: Efe Remote Play'de altyazılı bir sahne açıkken `adb exec-out screencap -p > test.png` çalıştır ve görüntüye bak. Oyun görünüyorsa iyi işaret; siyahsa yine de 3. adımı dene.
3. Minimal uygulama: BAŞLAT ile yakalamayı aç, her 2 saniyede altyazı bölgesini PNG olarak kaydet ve ortalama parlaklığı logla. Yöntem A ve B'nin ikisini de dene, PNG'leri `adb pull` ile laptopa çek.

Geçme şartı: kaydedilen PNG'de oyunun İngilizce altyazısı okunuyor. İki yöntem de siyah verirse Remote Play görüntüsü korunuyor demektir; dur, durumu Efe'ye anlat ve Plan B'ye geç.

- [ ] Remote Play açıkken uygulama çökmüyor
- [ ] PNG'lerde oyun görüntüsü var, siyah değil
- [ ] Hangi yöntemin (A veya B) çalıştığı not edildi
- [ ] Onay penceresinde "tek uygulama" seçeneği olup olmadığı not edildi (B6)

### Faz T1: OCR

ML Kit OCR, değişiklik tespiti ve kararlılık mantığını ekle. Ham İngilizce metni ekranın üstünde küçük bir debug kutusunda göster.

- [ ] Altyazı çıkınca İngilizce metin debug kutusunda doğru görünüyor
- [ ] Altyazı yokken kutu boş kalıyor
- [ ] OCR süresi ölçülüp not edildi

### Faz T2: Çeviri ve Türkçe altyazı

ML Kit İngilizce → Türkçe çeviriyi, model indirme ekranını, önbelleği, asıl overlay'i ve gizleme mantığını ekle. Kendi yazısını okumama önlemlerini uygula.

- [ ] Türkçe yazı İngilizcenin hemen üstünde ve okunaklı
- [ ] Altyazı değişince Türkçe de değişiyor, kaybolunca gidiyor
- [ ] Kolla oyun normal oynanıyor
- [ ] İnternet kapalıyken de çeviri çalışıyor

### Faz T3: Ayarlar ve profiller

Ana ekranı, alan ayarını (kare seçme ve çerçeve), hazır alanları, yazı boyutunu, kutu yerini, yakalama yöntemini izin yardım ekranını ve PC'den profil içe aktarmayı ekle. Tüm ayarlar kalıcı olsun.

- [ ] Her şey sadece kumandayla yapılabiliyor
- [ ] Alan ayarı TV kapanıp açılınca da hatırlanıyor
- [ ] İki farklı oyunda alan ayarlanıp çalıştırıldı

### Faz T4: Kalite, üstüne kapat ve tam ekran

Üstüne kapat modunu B6'daki sırayla, tam ekran çeviriyi kumanda tuşuyla (B7) ekle. Konuşmacı adını, harf harf beliren altyazıyı ve performansı (değişmeyen karede OCR yok, uyarlanabilir kare hızı) iyileştir.

- [ ] Üstüne kapat modu TV'de çalışıyor ya da neden kapalı olduğu ayarlarda yazıyor
- [ ] Seçilen kumanda tuşuyla bir menü ekranı Türkçeye çevriliyor
- [ ] 30 dakikalık oyunda uygulama kapanmıyor, TV yavaşlamıyor

### Faz T5: Paketleme ve kurulum rehberi

İmzalı release APK üret. Türkçe bir `KURULUM.md` yaz: flaş bellekle kurulum (dosya yöneticisi uygulaması ve bilinmeyen kaynak izni), overlay izni, günlük kullanım ve güncelleme.

- [ ] APK flaş bellekle sıfırdan kurulup çalıştırıldı

## Çalışma kuralları (Claude Code için)

En önemli kural: her fazın sonunda dur ve Efe'nin test edip onay vermesini bekle.

- Efe ile Türkçe konuş. Kısa ve net ol, teknik terimleri bir cümleyle açıkla.
- Komutları (pip, PyInstaller, Gradle, adb) sen çalıştır. Efe'den sadece kendisinin yapması gerekenleri iste (Remote Play'i açmak, TV'de onay vermek gibi).
- Faz sonunda çalıştır veya derle (TV'de `adb install -r`), test listesini ver ve onay bekle.
- Klasör yapısı: `pc/` (Python), `tv/` (Android); kökte `settings.schema.json` ve `PLAN.md`.
- Git kullan, her faz ayrı bir commit olsun. Çalışan son sürüme dönmek kolay olsun.
- Kütüphane sürümlerini ve API'leri tahmin etme. windows-capture, winocr, Argos, ML Kit, MediaProjection (Android 14 kuralları) ve Gemini için güncel resmi dokümana bak.
- Siyah ekran, izin reddi veya çökme gibi bir engelde dur. Nedenini ve seçenekleri anlat; kendi başına büyük yön değişikliği yapma.
- API anahtarlarını koda yazma: PC'de kullanıcı klasöründeki ayar dosyası, TV'de `local.properties`; ikisi de `.gitignore` içinde.
- Logları `AltyaziTR` etiketiyle yaz: PC'de `logs/` klasörüne, TV'de `adb logcat -s AltyaziTR` ile okunacak şekilde.
- Kod yorumları ve değişken adları İngilizce, kullanıcıya görünen tüm yazılar Türkçe olsun.

## Plan B: Faz T0 başarısız olursa

Remote Play görüntüsü yakalanamazsa okumayı laptop yapar, Türkçeyi göstermeyi yine Altyazı TR yapar.

- **Donanım:** passthrough özellikli bir USB HDMI yakalama kartı. PS5 → kart → TV bağlanır, oyun gecikmesiz ve tam kalite gider; kartın USB kablosu laptopa takılır.
- **PS5 ayarı:** yakalama için **Ayarlar > Sistem > HDMI** bölümünden HDCP'yi kapat.
- **Laptop programı (Python):** Bölüm A'daki PC sürümünü kullan; kaynak olarak yakalama kartını da seçebilsin. Metni Wi-Fi ile TV'ye gönder: `POST http://<TV_IP>:8765/subtitle`, gövde `{"text": "...", "hide": false}`.
- **TV uygulaması:** "Ağdan altyazı al" modu ekle. Uygulama küçük bir HTTP sunucusu açar ve gelen metni aynı overlay'de gösterir; bu modda ekran yakalama kapalıdır.
- **Neden çalışır:** PiPup gibi uygulamalar ağdan gelen yazıyı Android TV'de, hangi uygulama açık olursa olsun gösteriyor ([PiPup](https://github.com/rogro82/PiPup), [Home Assistant notu](https://www.home-assistant.io/components/nfandroidtv/)). TCL Google TV'de overlay izni verilebildiği de raporlanmış ([Home Assistant forumu](https://community.home-assistant.io/t/pipup-fork-home-assistant-integration-popups-tts-buttons-screen-control-on-android-tv-fire-tv/1022171)).
