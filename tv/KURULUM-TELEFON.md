# Telefonu okuyucu yapma

Telefon oyunu okur, Türkçesi televizyonda çıkar. Laptopun açık olması gerekmez.
Laptop yalnız kurulumda ve oyunun yazılarını kopyalarken gerekir.

## Başlamadan

- Telefon, televizyon ve laptop **aynı Wi-Fi**'da olsun.
- Telefonda **PS Remote Play** kurulu ve PlayStation hesabına girilmiş olsun.
- Laptoptaki Remote Play'i **kapat**. PS5 aynı anda tek Remote Play'e izin verir.
- Televizyonda Efelingo'yu bir kez aç, görev **Yalnız ekran**. Ekrandaki **4 rakamı** gör.

## 1. Kur

1. Laptopta `tv` klasöründeki **`Telefona-Gonder.bat`** dosyasına çift tıkla.
2. Pencerede yazan adresi telefonda **Chrome**'a yaz (örnek: `192.168.1.115:8768`).
3. **Efelingo'yu indir**'e bas, inen dosyayı aç.
4. "Bu kaynaktan yüklemeye izin ver" çıkarsa izin ver, **Yükle**'ye bas.
5. Play Protect uyarırsa **Diğer ayrıntılar**'ı (ya da küçük oku) aç, **Yine de yükle** de.
   Play Protect'i kapatma. Telefon dosyası bunun için az izin ister (`Efelingo-Telefon.apk`).
6. Laptoptaki pencereyi kapat. Chrome'a verdiğin yükleme iznini de geri alabilirsin.

## 2. Ayarla

1. Efelingo'yu aç. **Yardım > Arka planda çalışma**: açılan sayfada **Pil tasarrufu > Kısıtlama yok**.
   Xiaomi, oyun açıkken arkadaki uygulamayı kapatabiliyor. Bu onu engeller.
2. **Başla > Görev: Okuyucu**.
3. **Bağlantı > Televizyonu bul**, listeden televizyonu seç.
4. **Bağlantı > Televizyonun kodu**, televizyondaki 4 rakamı yaz.

## 3. Oyunsuz dene

1. Telefonda **BAŞLAT**. Ekran okuma iznini ver.
2. Televizyonda açılış filmi oynar. Kumandayla **BAŞLAT**'a bas.
3. İlk seferde çeviri dili iner (yaklaşık 30 MB). Yarım dakika bekle.
4. Telefonda **Deneme sahnesi**'ni aç. Türkçe televizyonda çıkmalı.

Çıkmıyorsa telefondaki sarı notta nedeni yazar (kod yanlış, televizyona ulaşılamadı gibi).

## 4. Oyunla dene

1. Telefonda ana ekrana çık, **Remote Play**'i aç, PS5'e bağlan.
2. Telefonu **yan tut**. Ekrana dokunma; dokununca tuşlar çıkıp yazıların üstüne gelir.
3. Konuşmalı bir yerde yarım dakika bekle.
4. Telefonda Efelingo'ya dön. **Başla** sayfasına bak:

| Yazan | Anlamı |
| --- | --- |
| **Görüntü geliyor** | Çalışıyor. Altında son okunan yazı da görünür |
| **Görüntü SİYAH** | **Okuma > Okuma yolu: Uyumluluk** yap, yeniden BAŞLAT, bir daha dene |
| Uyumluluk'ta da **SİYAH** | Remote Play bu telefonda okumaya izin vermiyor. Laptopla devam |

## 5. Çeviri güzel olsun (bir kez)

1. Telefonda Efelingo **Okuyucu** olarak çalışırken laptopta Efelingo'yu aç, oyunu seç.
2. **TV** sayfasında ara, listeden **telefonu** seç.
3. Telefondaki **Bağlantı** sayfasında yazan 4 rakamı yaz.
4. **Bu oyunun yazılarını gönder**'e bas. Yama telefona kopyalanır.
5. Bitince aynı sayfada yeniden **televizyonu** seç ve televizyonun kodunu yaz. Yoksa laptop televizyona yazamaz.

Bundan sonra laptop kapalıyken de yamadaki çeviri kullanılır. Yamada olmayan sözleri telefon kendisi çevirir, bu biraz kaba olur.

## Bilinenler

- Telefonla yalnız **konuşmalar** televizyona gider. Menüler için laptop gerekir.
- Telefon dosyası 64 bit telefonlar içindir: Android 9 ve üstü.
