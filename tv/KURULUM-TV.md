# Efelingo'yu televizyona kurma

Kurulacak dosya: **`Efelingo-TV.apk`** (bu klasörde). Telefon için ayrı dosya var: `KURULUM-TELEFON.md`.

Üç yol var. **En kolayı 1. yol**, çünkü izinleri de kendisi verir.

---

## 1. yol: Bilgisayardan (önerilen)

**Televizyonda bir kez yapılacaklar:**

1. **Ayarlar > Sistem > Hakkında**'ya gir.
2. En alttaki **Android TV OS derlemesi** (Build) yazısına **7 kez** bas. "Artık geliştiricisiniz" yazar.
3. Geri dön: **Ayarlar > Sistem > Geliştirici seçenekleri**.
4. **USB hata ayıklama**'yı aç. Yalnızca **Kablosuz hata ayıklama** varsa onu aç.
5. **Ayarlar > Ağ ve internet > Wi-Fi ağın** sayfasındaki **IP adresi**ni not al (örnek: 192.168.1.20).

**Bilgisayarda:**

1. Bilgisayar ve televizyon aynı Wi-Fi'da olsun.
2. Bu klasördeki **`TVye-Kur.bat`** dosyasına çift tıkla.
3. **W** yazıp Enter'a bas, sonra televizyonun adresini yaz.
4. Televizyonda "Hata ayıklamaya izin verilsin mi?" çıkınca **Her zaman izin ver** de.
5. Bitince Efelingo televizyonda kendiliğinden açılır.

Kurulum iki soru sorar, istersen ikisine de E de:

- *Her BAŞLAT'ta çıkan soru bir daha çıkmasın mı?*
- *Kumandadaki bir tuşla bütün ekranı çevirmek ister misin?*

İş bitince televizyonda **USB hata ayıklama**'yı yeniden kapat. Açık kalırsa aynı ağdaki biri televizyona bağlanmayı deneyebilir.

## 2. yol: Flaş bellekle

1. `Efelingo-TV.apk` dosyasını flaşa kopyala, flaşı televizyona tak.
2. Televizyonda bir dosya yöneticisi aç. Yoksa Play Store'dan "File Commander" gibi birini kur.
3. Flaştaki dosyayı aç. "Bilinmeyen uygulama" uyarısında dosya yöneticisine izin ver ve **Yükle** de.
4. Efelingo'yu aç: **Yardım > Üstte gösterme izni**. Ayar açılırsa Efelingo'yu aç konumuna getir.
5. Ayar televizyonunda gizliyse 1. yolu bir kez çalıştır; izni o verir.

## 3. yol: Telefondan

1. Hem telefona hem televizyona Play Store'dan **Send Files to TV** kur.
2. `Efelingo-TV.apk` dosyasını telefona at, oradan televizyona gönder.
3. Sonrası 2. yolun 3. adımından devam eder.

---

## Nasıl oynanır?

Efelingo'da **Görev** üç tane. Yukarıdan başla, olmazsa bir alttakine geç.

### A. Televizyon kendisi okusun: "Tek başına"

1. PS Remote Play **televizyonda** kurulu olmalı. Sony en az **Android TV 12** istiyor; daha eskiyse
   (bizim TCL Android 11) Play Store "uyumlu değil" der. O zaman B'ye geç.
2. Efelingo'yu aç, görev **Tek başına**, **BAŞLAT**. Sorulursa **Tüm ekran** deyip izin ver.
3. Ana ekran tuşuna bas, Remote Play'i aç, oyna. Türkçe oyunun üstünde çıkar.

İlk BAŞLAT'ta çeviri dili iner (yaklaşık 30 MB).

### B. Laptop okusun, Türkçesi televizyonda çıksın: "Yalnız ekran"

1. Televizyonda Efelingo'yu aç, görev **Yalnız ekran**. Ekranda adres ve 4 rakam yazar.
   (Televizyon kapanıp açıldıysa da bir kez aç; laptop ancak o zaman bulur.)
2. Laptopta Remote Play ve Efelingo açık olsun. Efelingo'da **TV** sayfası:
   **Televizyonu ara**, listeden seç, 4 rakamı yaz, **Bağlan**. Televizyonda açılış filmi oynar.
3. **Çeviriyi televizyona gönder**'i işaretle. Laptopta çevrilen her şey televizyonda da çıkar;
   yalnız konuşmaları istersen televizyondaki Efelingo'da **Her şeyi çevir**'i **Kapalı** yap.
4. Televizyonda **BAŞLAT**'a bas: PS5 görüntüsüne dönülür, Türkçe üstünde çıkar.
5. Altyazının yeri oyuna uymuyorsa laptopta **Altyazının televizyondaki yeri** çubuğunu oynat.
   Yazı televizyonda anında kayar. Her oyunun yeri ayrı saklanır.

### C. Telefon okusun: "Okuyucu"

Adım adım: **`KURULUM-TELEFON.md`**. Kısaca:

1. Televizyonda Efelingo'yu bir kez aç, görev **Yalnız ekran**.
2. Telefona kur (laptopta **`Telefona-Gonder.bat`**). Görev **Okuyucu**.
3. **Bağlantı** sayfasında televizyonu bul, kodunu yaz, sonra **BAŞLAT**. Televizyonda film oynar.
4. Televizyonda **BAŞLAT**'a bas, telefonda Remote Play'i aç.

> B ve C'de oyunu televizyondan görmek için PS5 televizyona kabloyla bağlı olmalı.
> Laptopun Remote Play'i bağlıyken televizyonda görüntünün sürdüğünü denedik. Telefonla henüz denemedik.

## Çeviri daha iyi olsun

Televizyonun kendi çevirisi kaba olur. Üç şekilde iyileşir:

| Ne yapılır | Ne kazanırsın |
| --- | --- |
| Laptopta **TV** sayfası: **Bu oyunun yazılarını gönder** | Oyunun yaması televizyona kopyalanır, laptop kapalıyken de çalışır |
| Laptopta **Televizyona çeviride yardım et**, sonra **Bağlan** | Cümleler laptoptaki yama, Gemini ya da Qwen ile çevrilir |
| Televizyonda **Okuma > Gemini anahtarı** | Laptop olmadan Gemini çevirir |

## Sorun çıkarsa

| Sorun | Çözüm |
| --- | --- |
| "Görüntü siyah geliyor" | **Okuma > Okuma yolu: Uyumluluk**. Yine siyahsa B ya da C |
| Türkçe hiç görünmüyor | **Yardım > Üstte gösterme izni** verilmiş mi bak |
| Laptop televizyonu bulamıyor | İkisi aynı Wi-Fi'da mı? Adresi elle de yazabilirsin |
| Windows "ağ izni" soruyor | Yalnız **Özel ağlar**'a izin ver |
| "Başka laptop kayıtlı" | Televizyonda **Bağlantı > Laptop** satırından eskisini sil |
| Önce oyunsuz denemek istiyorum | **BAŞLAT**, sonra **Deneme sahnesi** |
