# Efelingo: Google Play mağaza sayfası ve formlar

Play Console'a kopyala-yapıştır için hazır metinler. Formları sen doldurursun; buradaki cevaplar benim önerim.

## Dosyalar (bu klasörde)

| Play Console alanı | Dosya |
|---|---|
| Uygulama simgesi (512 x 512) | `simge-512.png` |
| Öne çıkan grafik (1024 x 500) | `kapak-1024x500.png` |
| Telefon ekran görüntüleri (1920 x 1080) | `ekran-1-altyazi.png` … `ekran-5-gorunum.png` |

Ekran görüntüleri test emülatöründe çekildi. Oyun sahnesi Efelingo'nun kendi çizimi; hiçbir oyundan ya da Sony'den görüntü yok.

## Ana mağaza girişi

**Uygulama adı** (en çok 30 karakter):

```
Efelingo: Oyunla İngilizce
```

**Kısa açıklama** (en çok 80 karakter):

```
PS5 altyazılarını Türkçe gör, oyunda geçen İngilizce kelimeleri öğren.
```

**Tam açıklama:**

```
Efelingo, PS5'te oynarken İngilizce altyazıları Türkçeye çevirir ve oyunda geçen kelimeleri sana öğretir.

NASIL ÇALIŞIR?
• Telefon, PS5'e ev ağından kendisi bağlanır (Uzaktan Oynatma) ve oyunun altyazısını okur.
• İngilizce altyazı Türkçeye çevrilir ve telefonun ekranında çıkar.
• "Ekranı çevir" ile menüler, görevler ve ekrandaki bütün yazılar da Türkçe olur.
• Android TV için Efelingo TV uygulaması yakında: Türkçe yazı doğrudan televizyonda, oyunun üstünde.

OYUNLA İNGİLİZCE
• Oyunda geçen her cümle telefonundaki deftere yazılır.
• Kelime kelime oku: her kelimenin altında Türkçesi, istersen sesli okuma.
• Gemini öğretmen: kelimenin o cümledeki anlamı (command: "emretmek" mi, "komuta" mı?), temel hâli (went → go) ve türü.
• Kelime sına: oyunda karşılaştığın kelimelerle küçük sınavlar.
• Anki'ye aktar: kelimeler, geçtikleri cümleyle birlikte.

GÖRÜNÜM SENİN ELİNDE
• Yazının yeri, boyu, rengi ve arka planı (Koyu, Bulanık, Defter kâğıdı…) ayarlanır.
• Kol düğmeleri (✕ ○ △ □, R1, L2…) çevrilmez, ayrı renkte görünür.

GİZLİLİK
• PS5'in görüntüsü telefondan çıkmaz ve kaydedilmez.
• Çeviri telefonun içinde yapılır. İstersen kendi Gemini anahtarınla daha doğal çeviri ve Gemini öğretmeni kullanırsın; o zaman yalnız altyazı yazısı Google'a gider.
• Reklam yok, Efelingo hesabı yok.

GEREKENLER
• PS5 ve telefonla aynı Wi-Fi ağı. PS5'te Uzaktan Oynatma açık olmalı.
• Ücretsiz ikinci bir PSN hesabı (kendi kolun oyundan düşmesin diye). Giriş Sony'nin kendi sayfasında yapılır; şifreni Efelingo görmez.
• 64 bit Android telefon, Android 8 veya üstü.

AÇIK KAYNAK
Efelingo özgür yazılımdır (GNU AGPL-3.0). Kaynak kodun tamamı: https://github.com/tayyipefe/efelingo
CouchSubs'tan (Sinan Yorulmaz) uyarlanan parçalar taşır, PS5 bağlantısı chiaki-ng ile kurulur.

Efelingo, Sony Interactive Entertainment ile bağlantılı değildir ve onun tarafından onaylanmamıştır. "PlayStation" ve "PS5", Sony Interactive Entertainment Inc.'in ticari markalarıdır.
```

## Mağaza ayarları

- **Uygulama mı, oyun mu:** Uygulama
- **Kategori:** Eğitim
- **İletişim e-postası:** zorunlu ve herkese görünür. Bunu sen yazarsın (istersen sadece bu iş için ayrı bir adres aç).
- **Web sitesi:** `https://github.com/tayyipefe/efelingo`

## Uygulama içeriği (Politika › Uygulama içeriği)

**Gizlilik politikası:** Play Console'a bu adres girilir:

```
https://github.com/tayyipefe/efelingo/blob/play/docs/GIZLILIK.md
```

Güncel gizlilik politikası `play` dalında (17 Aralık 2026). `play` main'e birleşince adres `.../blob/main/docs/GIZLILIK.md` olur; o gün Play Console'daki adres de değiştirilir, değişene kadar `play` dalı silinmez.

**Uygulama erişimi:** "Tüm işlevler veya bazıları kısıtlı" seç. Talimat olarak şunu yaz:

```
Efelingo bir PS5 konsolu ve kullanıcının kendi PSN hesabıyla çalışır. Giriş Sony'nin kendi sayfasında yapılır; test için PSN hesabı veremiyoruz.
Girişsiz incelenebilen sayfalar: Öğren (kelime defteri ve sınav), Görünüm (Görünüm › "Yeri ve boyu" çizilmiş bir televizyonda örnek Türkçe altyazıyı gösterir), Okuma, Bağlantı ve Yardım.
```

**Reklamlar:** Hayır, reklam yok.

**İçerik derecelendirmesi (anket):**
- Kategori: "Yardımcı program, verimlilik, iletişim veya diğer"
- Şiddet, cinsellik, kaba dil, uyuşturucu, kumar: hepsi **Hayır**
- Kullanıcılar birbiriyle iletişim kurabiliyor mu: **Hayır**
- Konum paylaşımı: **Hayır**
- Dijital ürün satın alma: **Hayır**
- Sınırsız internet erişimi (tarayıcı): **Hayır** (yalnız Sony'nin giriş sayfası açılıyor)
- Beklenen sonuç: 3+ (PEGI 3)

**Hedef kitle:** 13-15, 16-17 ve 18+. "Çocukların ilgisini çekebilir mi?" sorusuna **Hayır**.

**Haber uygulaması:** Hayır. **Finansal özellikler:** "Uygulamamda finansal özellik yok". **Sağlık:** yok. **Devlet uygulaması:** Hayır.

**Veri güvenliği:**
- Gerekli veri türlerinden herhangi birini topluyor veya paylaşıyor mu: **Evet**. Sebebi Google ML Kit (telefondaki yazı tanıma ve çeviri).
- Aktarım sırasında şifreleniyor mu: **Evet**
- Kullanıcı verilerinin silinmesini isteyebileceği bir yol var mı: **Hayır** (Efelingo'nun sunucusu yok)
- Veri türleri:

| Tür | Toplanıyor | Paylaşılıyor | Zorunlu mu | Amaç |
|---|---|---|---|---|
| Uygulama bilgileri ve performansı › Teşhis | Evet | Hayır | Zorunlu | Analiz |
| Cihaz veya diğer kimlikler | Evet | Hayır | Zorunlu | Analiz |

- Beyan edilmeyenler ve nedeni:
  - **Sony girişi:** Sony'nin kendi sayfasında yapılır. Account ID yalnız telefonda ve PS5'te kalır.
  - **Gemini:** Kullanıcının kendi anahtarıyla gider ve yalnız oyunun altyazı yazısını taşır. Bu kişisel veri değil.
  - **Öğren defteri ve hafıza:** Yalnız telefonda durur.

**Ön plan hizmeti izinleri** (Politika › Uygulama içeriği › Ön plan hizmeti izinleri)

Uygulama iki tür kullanır (`EyeService`): PS5'e doğrudan bağlanınca **Özel kullanım** (specialUse), telefonun kendi ekranını okurken **Medya projeksiyonu** (mediaProjection). Play Console şimdilik yalnız Özel kullanım için soruyor (görev: **Diğer**); medya projeksiyonu metni sorulursa diye duruyor. İnceleme ekibi için metinler İngilizce.

- Medya projeksiyonu:

```
When the user picks screen reading and presses BAŞLAT (Start), Android asks for screen capture permission. Efelingo then reads the English text on the phone's own screen (for example a game streamed with PS Remote Play), translates it into Turkish and shows it as a subtitle over the game. The picture is processed in memory and never saved. The service runs only while the user reads the screen and stops at once with "Durdur" (Stop) in the notification or in the app.
```

- Özel kullanım (Diğer):

```
When the user presses BAŞLAT (Start) in PS5 mode, Efelingo connects to the user's own PS5 over the home Wi-Fi, reads the English subtitles in the game picture, translates them into Turkish and shows them on the phone or on the TV. It must start at once because the subtitles appear while the game is running. It cannot be paused or restarted later: subtitles change every few seconds, so any break means lines the player never sees. The user switches to the game or to other apps while this runs, so the work continues as a foreground service with a visible notification. It stops at once with "Durdur" (Stop) in the notification or DURDUR in the app. The game picture is never saved; only subtitle text, or a small subtitle crop when the user adds their own Gemini key, is sent for translation.
```

- Video: 30-60 saniye. BAŞLAT'a basılır, bildirim çekilip "Efelingo PS5'ten okuyor" ve "Durdur" gösterilir, başka uygulamaya geçilince altyazının sürdüğü görülür, "Durdur" ile kapanır. Ekran okuma için Android'in ekran kaydı izni penceresi de görünür. Telefonun kendi ekran kaydı da ekran okumayı kullandığı için en kolayı ikinci bir telefonun kamerasıyla çekmektir. YouTube'a "Liste dışı" olarak yüklenir, bağlantısı forma yazılır.

## Kapalı test

- `tv\Play-Derle.ps1` ile `tv\Efelingo-Play.aab` yapılır (anahtar yoksa önce `tv\Play-Anahtari.ps1`).
- Test ve yayınla › Test › Kapalı test › Kanalı yönet › **Testçiler** sekmesi › "E-posta listesi oluştur": testçilerin Gmail adresleri her satıra bir tane yazılır (CSV yüklenirse eski liste silinir; dosya BOM'suz UTF-8 olmalı). Liste seçilip "Değişiklikleri kaydet".
- Aynı kanalda "Yeni sürüm oluştur" › `Efelingo-Play.aab` yüklenir › sürüm notu › incelemeye gönderilir.
- Katılma bağlantısı (opt-in) uygulama "Yayınlandı" olunca çıkar; ilk yayından sonra birkaç saat sürebilir. Bu bağlantı testçilere gönderilir.
- Kural: en az 12 kişi 14 gün **kesintisiz** katılı kalmalı. Çıkıp geri giren testçinin 14 günü baştan sayılır. Yedek olarak 14-15 kişi eklemek iyi olur.
- 14 gün dolunca Kontrol paneli › "Üretime erişim başvurusu". Sorular: testçi bulmak, geri bildirim, testten sonra yapılan değişiklikler. İnceleme genelde 7 gün veya daha kısa.
