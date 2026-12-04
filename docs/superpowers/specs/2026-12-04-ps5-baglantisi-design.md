# Telefon PS5'e kendisi bağlanır – tasarım

Tarih: 4 Aralık 2026. Durum: Efe onayladı (4 Aralık 2026).

## Neden

Efe, CouchSubs'ı Watch Dogs'ta denedi. Watch Dogs'un hazır Türkçe yaması yok. CouchSubs altyazıyı
Efelingo'dan çok daha doğru ve hızlı verdi; Efelingo yetişemiyordu. Efe için her şeyin telefondan
başlaması çok önemli; CouchSubs bunu yapıyor ve kullanımı basit. Ama CouchSubs'ın görünüşünü
beğenmiyor; Efelingo'nun tasarımını beğeniyor.

**Hedef:** Efelingo telefon uygulaması CouchSubs gibi çalışsın. Laptop gerekmesin, telefon PS5'e
kendisi bağlansın, altyazı onun kalitesinde ve hızında gelsin. Efelingo'nun görünüşü ve kendi
özellikleri kalsın.

### Bugün nasıl çalışıyor

- Telefon (build type `phone`) oyunu ekran kaydıyla görmeye çalışıyor (`PlainEye`/`CodecEye`,
  `Capture.kt`). Resmî PS Remote Play görüntüsünü gizlediği için kare siyah geliyor; telefonla
  okuma bu yüzden kilitli.
- Okuma: ML Kit (`Reader.kt`), değişiklik bekçisi (`ChangeWatch`), konuşma takibi (`TalkTracker`).
- Çeviri sırası: laptop → Gemini → telefon (ML Kit) (`EyeService.chooseEngines`).
- TV'ye bugünkü bağlantıyla (8765) gönderiyor; TV oyunun üstüne yazıyor.

### CouchSubs neden daha iyi (kodundan)

1. **Görüntüyü PS5'ten doğrudan alıyor:** chiaki-ng ile Remote Play bağlantısı kuruyor. Görüntüyü
   MediaCodec ile ekransız çözüyor; kare net ve sürekli geliyor. Ekran kaydı yok.
2. **Satırı doğruluyor:** Bir satırı ancak art arda iki karede aynı okuyunca ya da cümle bitince
   gönderiyor (`SubtitleStabilizer`, `stableFrames = 2`). Bozuk okumayı tanıyor (`OcrNoise`),
   harf karışıklıklarını düzeltiyor (`LatinLookalikes`, `OcrLetters`), anlamsız okumayı eliyor
   (`ReadPlausibility`).
3. **Çeviriyi telefonda yapıyor:** ML Kit'in üstüne kendi metin katmanı var (`FreeTranslation`,
   `FreeLineTranslator`, `MlKitTranslator`): cümlelere bölme, kısa cümleye önceki satırı bağlam
   verme, terim sözlüğü, büyük harfli satırları düzeltme, kalıcı önbellek. Konuşan adını
   çevirmiyor (`SpeakerNameGuard`). Laptopa ya da internete gidip gelmiyor.

Kaynak: github.com/yorulmazsinan/couchsubs, `couchsubs-android/` (Android telefon uygulaması).

## Hedefler

1. Laptop gerekmez. Telefon PS5'e ikinci PSN hesabıyla Remote Play üzerinden kendisi bağlanır.
2. Her şey telefondan başlar. Tek düğme (Başla): PS5 uyuyorsa uyandırılır, bağlanılır, TV'deki
   Efelingo açılır, altyazı gelir.
3. Watch Dogs'ta CouchSubs'la yan yana denenince Efelingo en az onun kadar hızlı ve doğru olur.
   Ölçü: Efe'nin gözü, bir de günlükte her satır için "kare geldi → TV'ye gitti" süresi.
4. Efelingo'nun görünüşü ve özellikleri kalır: defter, iki dilli altyazı, gizli isim listesi,
   oyun yamaları, menü çevirisi, isteğe bağlı Gemini.
5. Bugünkü yollar bozulmaz: PC okuyucu, TV uygulaması, ekran kaydıyla okuma (yedek olarak).
6. Efelingo hazır olunca CouchSubs'a gerek kalmaz; Efe onu silebilir.

## Hedef olmayanlar

Xbox; LG ve Samsung TV'ler; iPhone; evden uzakta, internet üzerinden oynama; ses; kumanda girdisi;
CouchSubs'ın hazır ve otomatik yamaları; ortak havuz; reklam, Meta ve Firebase; günlük yükleme.

## Kaçınılacaklar (çalışsa bile başarısızlık sayılır)

- Efe'nin kolunun düşmesi ya da oyunun kesilmesi. Bu yüzden ikinci hesap zorunlu; telefon PS5'e
  hiçbir kumanda girdisi göndermez.
- PSN şifresini uygulamanın görmesi ya da saklaması.
- Hesap kimliğinin ya da PS5 eşleme anahtarlarının git'e veya günlüğe girmesi. Günlükte yalnız
  "kayıtlı / yok" yazar.
- Görüntünün ya da İngilizce metnin Efe seçmeden dışarı gitmesi. Metin yalnız Gemini seçiliyse
  Google'a gider; görüntü hiçbir zaman gitmez.
- Gizli isim listesinin telefondan çıkması.
- Bir oyunun tüm metnini toplu almak.

## Kısıtlar

- **Laptop:** Windows 11. WSL yok, `make` yok, Git'in Perl'ü var. NDK ve CMake kurulu değil.
  NDK (1 GB'tan büyük) ve CMake Google'ın SDK aracıyla indirilir. İndirmeden önce Efe'ye sorulur.
- **Gradle:** Şu an `--offline` derliyor. Yeni bir bağımlılık gerekirse indirmesi yine Efe'ye
  sorulur.
- **Yerel kod yalnız telefon yapısına girer:** build type `phone`, arm64-v8a. TV yapısı
  (32 bit, `armeabi-v7a`) yerel kod almaz, bugünkü gibi derlenir.
- **Telefon:** Redmi Note 10 Pro, 64 bit, Android 11 ve üstü (MIUI). PS5 ile aynı ev ağında.
- **Tek bağlantı:** PS5 aynı anda tek Remote Play bağlantısı kabul eder. Efelingo bağlıyken
  CouchSubs ve laptoptaki Remote Play kapalı olmalı. Uygulama bunu sebebiyle söyler.
- **Eşleme ayrı:** Efelingo PS5'e kendi eşlemesini yapar; CouchSubs'ın anahtarlarını kullanmaz.
  Aynı ikinci hesap kullanılır, PS5'te yeni bir 8 haneli kod alınır.
- **Oyun sırasında:** Ağır derleme ve tüm testler Efe oynarken çalıştırılmaz.
- **Lisans:** chiaki-ng ve CouchSubs AGPL-3.0.
  - CouchSubs'tan uyarlanan her dosyanın başında onların telif satırı ve şu not durur:
    "Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified
    on YYYY-MM-DD".
  - `tv/` altına AGPL-3.0 `LICENSE` ve bir `NOTICE` konur; Android uygulaması AGPL olur.
  - Depo yalnız laptopta, uzak depo yok. Uygulama başkasına verilirse kaynağı da verilmeli.
- **Proje kuralları:** Kod ve yorumlar İngilizce, ekran yazıları Türkçe. Günlük etiketi
  `AltyaziTR`, paket `com.efe.altyazitr`. Her adım bir commit. Önce test (JVM testleri).

## Yollar

1. **Parça parça taşıma – seçildi (Efe).** Efelingo'nun kodu ve tasarımı kalır. CouchSubs'tan
   bağlantı, doğrulama ve çeviri katmanı sırayla uyarlanır, her biri ayrı denenir. Gereksiz
   parçalar gelmez.
2. **CouchSubs'ı kopyalayıp üstüne Efelingo'nun tasarımını giydirmek – reddedildi.** 3 MB yabancı
   kod gelir. Reklam, Meta, Firebase ve Xbox sökülmeli, Efelingo'nun özellikleri baştan
   eklenmeli. Onlar güncelledikçe kopya geride kalır.
3. **Yalnız bağlantıyı almak, okumayı ve çeviriyi kendimiz yazmak – elendi.** Efe'nin asıl
   istediği onların kalitesi; bu yolla o kaliteye ulaşmanın garantisi yok.

**Uyarlama, kopyalama değil.** CouchSubs'ın kodu çok iç içe: `SubtitlePipeline`'dan ad
eşleşmesiyle 200'e yakın dosyaya bağ çıkıyor. Bu yüzden dosyalar olduğu gibi kopyalanmaz. Her parça
Efelingo'nun arayüzlerine bağlanacak kadar küçültülür. Davranışı, onların ilgili testlerinden
uyarlanan testlerle doğrulanır.

## Tasarım

### Genel akış

```
PS5 ──HDMI──▶ TV (Efelingo TV: oyunun üstünde altyazı)        [değişmez]
 │                              ▲  bugünkü bağlantı (8765)
 └─ Remote Play (ikinci hesap) ─▶ Telefon (Efelingo)
       chiaki-ng → MediaCodec → kare → okuma → doğrulama → çeviri → TV
```

TV'ye giden ileti bugünküyle aynı kalır (İngilizce + Türkçe, iki dilli görünüm için). TV
uygulaması bu iş için değişmez; yalnız Parça 4'ün seçilen yolu gerektirirse küçük bir değişiklik
alır.

### Parça 1: PS5 bağlantısı (görüntü kaynağı)

**chiaki-ng**
- CouchSubs'ın sabitlediği sürüm alınır: commit `0c4a45df0cae2af2ba2daef84e881850b07038a3`.
- Onların yamaları uygulanır (`third-party/patches`): `chiaki-regist-connect-retry`,
  `chiaki-regist-search-port`, `chiaki-stream-recovery`, `chiaki-takion-send-after-close`,
  `chiaki-takion-stats` ve `chiaki-nanopb-prefix.h`.
- Yer: `tv/third-party/chiaki-ng`.

**Yerel köprü**
- CouchSubs'ın `couchsubs-jni.c` ve `video-decoder.c` dosyalarından uyarlanır.
- Görüntü MediaCodec ile ekransız çözülür; parlaklık düzlemi okumaya verilir.

**Kotlin**
- CouchSubs'ın `remoteplay` paketinden uyarlanır:
  - `PsnAccount`: giriş.
  - `Consoles`, `ConsoleIdentity`: PS5'i ağda bulma, uyandırma.
  - `StreamSession`: bağlanma, kopunca yeniden bağlanma, sık kopmada 720p'ye düşme.
  - `FrameSource`, `NativeBridge`.
- Efelingo'ya bağlandığı yer, yeni `PlayEye : Eye` (`Capture.kt`'deki arayüz). `EyeService`
  kareyi ondan alır; ekran kaydı izni istenmez.
- `PlainEye`/`CodecEye`, "Ekrandan oku" adıyla yedek olarak kalır.

**Görüntü ayarı** (benim kararım)
- 1080p, 30 kare/sn, H.264. Okumaya yeter, ağı yormaz.
- Sık kopmada 720p'ye düşer (CouchSubs gibi).

**Giriş** (benim kararım, CouchSubs gibi)
- Sony'nin kendi giriş sayfası uygulamanın içindeki tarayıcı penceresinde açılır.
- Uygulama yalnız yönlendirme adresini izler. Sayfadaki alanlara dokunmaz, JavaScript eklemez.
- Sony'den yalnız sayısal hesap kimliği alınır; oturum anahtarı saklanmaz.

**Eşleme**
- PS5'te ikinci hesapla Ayarlar › Sistem › Uzaktan Oynatma › Cihaz Bağla açılır. Ekranda çıkan
  8 haneli kod telefona yazılır.
- Hesap kimliği ve PS5 anahtarları uygulamanın kendi ayar dosyasında durur.

**İzinler** (telefon manifesti)
- `INTERNET`, `ACCESS_NETWORK_STATE`, `ACCESS_WIFI_STATE`.
- `CHANGE_WIFI_MULTICAST_STATE`: PS5'i ağda bulmak için.
- `WAKE_LOCK`, ön plan servisi izni.

**Telefon ekranı**
- CouchSubs gibi Efelingo önde ya da küçük pencerede (resim içinde resim) kalır.
- Ekran kapalıyken çalışıp çalışmadığı denenir; çalışıyorsa bu da açılır.

### Parça 2: Okuma ve doğrulama

- ML Kit ile okuma (`Reader.kt`) kalır.
- CouchSubs'tan şunlar alınır, `TalkTracker`'ın önüne bir katman olarak girer:
  - **İki kare kuralı:** Satır iki karede aynı okununca ya da cümle bitince gönderilir
    (`SubtitleStabilizer`).
  - **Bozuk okuma tanıma** (`OcrNoise`).
  - **Harf karışıklığı düzeltme** (`LatinLookalikes`, `OcrLetters`).
  - **Anlamsız okumayı eleme** (`ReadPlausibility`).
- **Okuma sıklığı:** PS5'ten gelen karelerden saniyede 8–10 tanesi okunur. Okumadan önce yalnız
  altyazı bandı kırpılır. Kesin sayıyı yapan ölçerek ayarlar.
- **Menüler:** Bugünkü "tüm ekranı çevir" yolu kalır, artık PS5 karesinden okur.

### Parça 3: Telefonda çeviri

- **Sıra** (benim kararım):
  1. Efelingo'nun kendi oyun yaması.
  2. Seçilen çevirici. Ana seçenek "Telefonda (hızlı)": ML Kit ve CouchSubs'tan uyarlanan metin
     katmanı. Efe CouchSubs'ta bunu beğendi.
  3. Çevirici "Gemini" seçiliyse ve anahtar varsa önce Gemini denenir; yanıt gelmezse telefonda
     çevrilir.
  4. Laptop yalnız ayarlıysa kullanılır.
- **Uyarlanan metin katmanı** (`FreeTranslation`, `FreeLineTranslator`, `MlKitTranslator`):
  - Cümlelere bölme.
  - Kısa cümleye önceki satırı bağlam olarak verme.
  - Terim sözlüğü: Gizli isim listesi ve yama terimleri buraya girer, isimler çevrilmez.
  - Büyük harfli satırları düzeltme.
  - Kalıcı önbellek: Mevcut `TextCache` kullanılır.
- **Konuşan adı** çevrilmez (`SpeakerNameGuard`).

### Parça 4: Telefondan başlatma

- Başla'ya basınca:
  1. PS5 uyuyorsa uyandırılır (chiaki'nin uyandırma paketi). PS5'te "Ağdan açmayı etkinleştir" ve
     "İnternete bağlı kal" açık olmalı; uygulama kapalıysa söyler.
  2. Bağlanılır.
  3. TV'deki Efelingo açılır.
- **TV'yi açma yolu – seçilen: ağ hata ayıklaması** (benim kararım; Efe seçimi bana bıraktı).
  - **Nasıl:** CouchSubs'ın Android TV yöntemi Efelingo'ya taşınır (onların `tv` paketinden
    yalnız düz adb bağlantısı uyarlanır). Telefon TV'ye ağ hata ayıklamasıyla (5555) bağlanır ve
    `com.efe.altyazitr` uygulamasını açar.
  - **Neden:** Çalıştığı kanıtlı, TV uygulamasında değişiklik gerekmez.
  - **Bedeli:** TV'de "USB hata ayıklama" sürekli açık kalır. TV her yeni cihaz için bir kez
    "izin verilsin mi?" diye sorar. Telefonun adb anahtarı uygulamanın kendi klasöründe durur.
  - **Elenen yol:** TV uygulaması TV açılınca arka planda kendiliğinden başlayıp telefonu
    beklesin. Hata ayıklama kapatılabilirdi, ama TCL'de denenmedi ve TV arka plandaki uygulamayı
    kapatabilir.

### Parça 5: Sade akış ve görünüş

- Efelingo'nun bugünkü tasarımı (`MainActivity` satırları, defter) kalır.
- **İlk açılışta üç adımlı kurulum:**
  1. İkinci PSN hesabıyla giriş.
  2. PS5 eşleme kodu.
  3. TV seçimi (bugünkü TV bulma, 8766).
- Sonra her seferinde tek düğme: Başla.
- **Telefonda canlı oyun görüntüsü gösterilmez** (benim kararım: pil ve ısı için). Yalnız son
  karelerin küçük resimleri görünür (bugünkü `album`).
- **Telefonun tutuluşu okumayı durdurmaz.** Telefon dik tutulunca ya da defter açılınca okumanın
  durması (`upright`, `notebook`) yalnız ekran kaydıyla okumada geçerli kalır. PS5'ten okurken
  telefonun ekranında ne olduğu önemsizdir.
- **Durum satırı:** Örneğin "PS5'e bağlı · 30 kare/sn · TV'de açık". Sorun varsa sebebi ve ne
  yapılacağı Türkçe yazar.
- **Hata durumları** sebebi ve yapılacağı söyler:
  - PS5 bulunamadı.
  - Kod yanlış.
  - Başka bir cihaz bağlı (tek bağlantı).
  - Görüntü yok.
  - Altyazı kapalı görünüyor (oyunda altyazıyı aç).

## Sıra ve ölçütler

Her adım ayrı denenir, ayrı commit olur.

0. **Derleme denemesi.**
   - NDK ve CMake indirilir (önce Efe'ye sorulur). chiaki-ng bu laptopta telefon için derlenmeye
     çalışılır.
   - OpenSSL için önce chiaki-ng'nin kendi tarifi denenir. Olmazsa Google'ın hazır Android OpenSSL
     paketi denenir; sürümü o an doğrulanır. O da olmazsa durulur ve Efe'ye WSL kurmak sorulur.
   - Ölçüt: `libchiaki` telefon için derlenir ve uygulamaya girer.
1. **PS5 bağlantısı.** Ölçüt: Telefonda "PS5'e bağlı, X kare/sn" ve son karelerin küçük resimleri
   (bugünkü `album`) görünür. Efe oynarken kolu düşmez, oyunu kesilmez.
2. **Okuma, doğrulama ve çeviri.** Ölçüt: Watch Dogs'ta TV'de Türkçe altyazı görünür. Günlükte her
   satırın okuma → TV süresi yazar.
3. **Telefondan başlatma.** Ölçüt: PS5 uykudayken ve TV'de Efelingo kapalıyken Başla'ya basmak
   yeter.
4. **Sade akış.** Ölçüt: Kurulumu bilmeyen biri telefonla üç adımda bitirir.

**Yan yana deneme:** Efe aynı sahneyi önce CouchSubs'la, sonra Efelingo'yla oynar ve karar verir.

## Bilinen riskler

- **Derleme:** Windows'ta chiaki-ng ve OpenSSL'i derlemek zor olabilir (bkz. adım 0).
- **PS5 güncellemesi:** Bağlantıyı bozabilir. CouchSubs da aynı riski taşır; onların yamaları
  izlenebilir.
- **Sony kuralları:** Resmî olmayan Remote Play istemcisi kullanılıyor. Ban haberi bulunamadı, ama
  risk sıfır değil.
- **Telefon:** Isınma, pil, MIUI'nin arka plandaki uygulamayı kapatması.

## Yapana kalanlar

- CouchSubs'tan alınacak tam dosya listesi ve nereden kırpılacağı. `TalkTracker`/`ChangeWatch` ile
  nasıl birleşeceği.
- Kare biçiminin dönüşümü (parlaklık düzlemi → ML Kit `InputImage`) ve okuma sıklığının ayarı.
- Ön plan servisinin türü ve bildirim yazısı.
- chiaki-ng derleme seçenekleri: gereksiz özellikler kapatılır, örneğin internet üzerinden bağlantı
  parçaları.
- Testler: JVM testleri. CouchSubs'ın ilgili testleri uyarlanabilir.
