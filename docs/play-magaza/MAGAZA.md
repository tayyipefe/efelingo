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

`play` dalı main'e birleşince adres `.../blob/main/docs/GIZLILIK.md` olur. O gün Play Console'daki adres de değiştirilir; değişene kadar `play` dalı silinmez.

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

**Ön plan hizmeti izinleri** (FOREGROUND_SERVICE_SPECIAL_USE):
- Açıklama:

```
Kullanıcı BAŞLAT'a bastığında Efelingo PS5'ten gelen oyun görüntüsündeki İngilizce altyazıyı okur, Türkçeye çevirir ve Türkçeyi telefonda ya da evdeki televizyonda gösterir. Kullanıcı oyuna veya başka bir uygulamaya geçtiğinde de altyazı sürmeli; bu yüzden ön plan hizmeti gerekir. Bildirimdeki "Durdur" ile ya da uygulamadaki DURDUR ile hemen kapanır.
```

- Video: Google kısa bir video bağlantısı istiyor (BAŞLAT'a basılınca bildirimin çıkması). Telefon testinde birlikte çekeriz.

## Kapalı test

- Test > Kapalı test > "Yeni sürüm oluştur" altına `tv\Efelingo-Play.aab` yüklenir (`tv\Play-Derle.ps1` yapar).
- Testçiler: bir Google Grubu aç, 12-20 kişiyi ekle, grubun adresini "Testçiler" kısmına yaz.
- En az 12 kişi 14 gün boyunca katılı kalmalı. Sonra üretim başvurusu açılır.
