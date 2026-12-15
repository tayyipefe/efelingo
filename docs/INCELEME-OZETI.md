# Efelingo 2.6: inceleme için özet

Bu belge, Efelingo'yu ilk kez görecek birinin (bir insanın ya da başka bir yapay zekânın) projeyi hızlıca anlaması ve eksikleri bulması için yazıldı. Kaynak kod: https://github.com/tayyipefe/efelingo (AGPL-3.0).

## Efelingo nedir?

PS5'te İngilizce oyun oynayan Türk oyuncular için bir yardımcı uygulama. İki işi var:

1. **Çeviri:** Oyundaki İngilizce altyazıları ve ekrandaki yazıları (menüler, görevler) okur, Türkçeye çevirir, telefonda, televizyonda ya da bilgisayarda gösterir.
2. **İngilizce öğretme:** Oyunda geçen her cümleyi bir deftere yazar. Oyuncu bu cümlelerden kelime kelime İngilizce öğrenir. Rakiplerden ayıran asıl özellik bu.

PS5'e hiçbir şey kurulmaz. Telefon, PS5'e ev ağından **Uzaktan Oynatma** (Remote Play) ile bağlanır; bunun için ücretsiz ikinci bir PSN hesabı gerekir, böylece oyuncunun kendi kolu oyundan düşmez. Giriş Sony'nin kendi sayfasında yapılır.

## Platformlar

| Platform | Ne yapar | Nasıl kurulur |
|---|---|---|
| **Android telefon** (ana uygulama) | PS5'e kendisi bağlanır, altyazıyı okur ve çevirir, Türkçeyi telefonda gösterir, istenirse TV'ye gönderir. Öğren bölümü burada. | APK (Android 8+, 64 bit). Play Store'da kapalı test aşamasında. |
| **Android TV** | Türkçeyi oyunun üstünde, televizyonda gösterir. Çeviriyi telefondan ya da bilgisayardan alır. | APK. Play Store'da yok; kurulumu şimdilik zor (bkz. eksikler). |
| **iPhone** | Android telefonla aynı özellikler (Apple'ın kendi yazı tanıma ve çevirisiyle). | IPA, Sideloadly ile. Ücretsiz Apple hesabıyla 7 günde bir yeniden kurulmalı. App Store'da yok. |
| **Windows bilgisayar** | PS Remote Play penceresini okur, Türkçeyi ekranın üstünde gösterir, televizyona da gönderebilir. | Kurulum sihirbazı (`Efelingo-PC-Kurulum-2.6.exe`, yaklaşık 316 MB, kurulunca 1,1 GB). Yönetici izni istemez. |

Dört platformun sürüm numarası aynı: **2.6**.

## Özellikler

**Okuma ve çeviri**
- Yazı tanıma: Android'de ML Kit, iPhone'da Apple Vision, Windows'ta Windows OCR.
- Çeviri cihazın içinde yapılır (ML Kit, Apple Translation, Argos Translate). İsteyen kendi **Gemini** anahtarını ekleyip daha doğal çeviri alır; Windows'ta yerel Ollama modeli de kullanılabilir.
- Konuşma Türkçesi parça parça değil, bütün olarak gelir; İngilizcesi ekranda kaldığı sürece kalır. İngilizce ve Türkçe birlikte gösterilebilir.
- **Ekranı çevir:** Menüler ve görevler de Türkçe olur (basınca ya da her zaman). İngilizce bulanıklaştırılıp Türkçe aynı yere yazılır. **Ekran hafızası** daha önce görülen ekranı (ör. ana menü) anında aynı yerde Türkçe gösterir.
- Kol düğmeleri (✕ ○ △ □, R1, L2…) hiç çevrilmez ve ayrı renkte çizilir.
- **Oyun seç:** 78 oyunun karakter adları ve terimleri; gizli adlar listesi Google'a hiç gönderilmez.
- **Dublaj:** Türkçe çeviri sesli okunabilir.

**Görünüm**
- Yazının yeri, boyu, rengi ve arka planı (Koyu, Siyah, Lacivert, Bordo, Saydam, Bulanık, Defter kâğıdı). Çizilmiş bir TV üstünde sürükleyip boyutlandırılır.
- Uygulamanın tamamı elle çizilmiş bir İngilizce defteri görünümünde. Açılışta kısa bir film var.

**Öğren**
- Defter: oyunda geçen cümleler, kelime kelime okuma, sesli okuma.
- **Gemini öğretmen:** her kelimenin o cümledeki anlamı, temel hâli (went → go), türü ve kısa bir not. Altı satırlık paketlerle sorulur, sıra ve bekleme kuralları var.
- Kelime sınavı, eşleştirme oyunu, rozetler, günlük seri (Android'de ana ekran aracı), Anki'ye aktarma.

**Diğer**
- Ekranı karart: PS5 okunurken telefon ekranı kararır, pil korunur.
- Gizlilik: PS5 görüntüsü telefondan çıkmaz ve kaydedilmez. Google'a yalnız altyazı yazısı ya da küçük altyazı parçası gider (yalnız Gemini seçilirse). Reklam yok, Efelingo hesabı yok, sunucu yok.

## Teknik yapı

- `tv/`: Android telefon ve TV uygulaması (Kotlin, Gradle). PS5 bağlantısı chiaki-ng (C, NDK) ile kurulur; CouchSubs'tan uyarlanan parçalar taşır (teşekkür satırı NOTICE dosyasında).
- `ios/`: iPhone uygulaması (SwiftUI). Mantık `ios/Core` Swift paketinde. Mac olmadığı için GitHub Actions'ta derleniyor.
- `pc/`: Windows uygulaması (Python 3.12, PySide6).
- Otomatik testler: Android yaklaşık 525, iPhone 376, Windows 1510.

## Bilinen eksikler ve açık işler

1. **Play Store:** 14 günlük kapalı test için 12+ testçi gerekiyor; henüz bulunmadı. Ön plan hizmeti beyanı için kısa bir video çekilmedi. İlk Play sürümü yalnız telefon için.
2. **App Store yok:** iPhone'da kurulum Sideloadly ile ve 7 günde bir yenileniyor. App Store için yıllık Apple geliştirici üyeliği gerekiyor. Türk App Store'da 8 kadar benzer çeviri uygulaması olduğu için "benzer uygulama" (4.3) reddi riski var.
3. **İmza:** Doğrudan indirilen APK'lar geliştirici (debug) anahtarıyla imzalı. Play sürümü başka anahtarla imzalandığı için ikisi birbirinin üstüne güncellenmez.
4. **Güncelleme:** Otomatik güncelleme yok; yeni sürüm elle indirilip kuruluyor.
5. **Android TV kurulumu:** Play'de yok. TV'ye kurmak ve üstte gösterme izni vermek için şimdilik bilgisayar ve geliştirici ayarları (adb) gerekiyor. 32 bit eski TV'lerde (ör. TCL, Android TV 11) TV kendi başına PS5'i okuyamıyor, telefon ya da bilgisayar şart.
6. **Windows:** Kurulum dosyası büyük (PyTorch dahil) ve imzasız olduğu için Windows SmartScreen uyarı verir. Windows İngilizce OCR bileşeni ayrıca kurulmalı.
7. **Gerçek PS5 ile deneme:** Birçok özellik otomatik testlerle ve emülatörde denendi. Hepsi tek tek gerçek bir PS5 ve oyunla denenmedi.
8. **Hata bildirimi yok:** Gizlilik gereği çökme raporu ya da kullanım istatistiği toplanmıyor. Kullanıcıdaki hatalar ancak kullanıcı söylerse öğreniliyor.
9. **Dil:** Yalnız İngilizceden Türkçeye.
10. **PS5 içinde çalışmaz:** Efelingo PS5'in yanında çalışır. PS5 mağazası için Sony'nin geliştirici programı gerekir; zaten PS5 uygulamaları oyunun görüntüsünü okuyamaz.

## İnceleyen için sorular

- İlk kez açan biri hangi adımda takılır? Hangi yazılar anlaşılmaz?
- CouchSubs, Game Caption, Tercümen gibi rakiplere göre eksik bir özellik var mı?
- Öğren bölümüne Duolingo tarzı neler eklenebilir (tekrar planı, hedefler, bildirimler…)?
- Gizlilik ya da güvenlik açısından riskli bir şey var mı?
- Play Store ve App Store incelemesinde ret sebebi olabilecek bir şey var mı?
- Dört platformda özellikler gerçekten aynı mı; birinde eksik kalan var mı?
