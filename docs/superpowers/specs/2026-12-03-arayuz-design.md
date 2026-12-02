# Yeni pencere ve iki dilli altyazı – tasarım

Tarih: 3 Aralık 2026. Durum: onaylandı ve yapıldı.

## Neden

Efe oyunu Türkçe anlamak ve aynı anda İngilizcesini geliştirmek istiyor. Bunun için iki dil
birlikte görünmeli. Oyun seçimi, altyazının yeri ve dil seçimi pencereden kolayca yapılmalı.

## Kararlar

1. **Altyazı dili** (pencereden seçilir):
   - **İkisi birden** – ana seçenek (Efe seçti).
   - **Yalnız Türkçe** – bugünkü görünüm: İngilizce bulanıkla silinir, yerine Türkçe gelir.
   - **Önce İngilizce** – Türkçe 2 saniye sonra gelir. Süre ayarlanır (1–5 sn).
2. **İki dilde İngilizceye dokunulmaz.** Oyunun kendi yazısı olduğu gibi kalır, Türkçe yanına
   yazılır. İngilizceyi biz yeniden yazsaydık okuma hataları yanlış İngilizce öğretirdi.
3. **Türkçenin yeri:** hemen üstünde (ana seçenek), hemen altında, kendi seçtiğim yer.
   Yer yoksa program öbür tarafa geçer; yazılar üst üste binmez. Uzun konuşmada yer sabit kalır.
4. **Konuşmalar iki dilli, menüler Türkçe.** Menüde yer dar olduğu için iki dil sığmaz. Menüler
   için üç seçenek var: Türkçe (ana seçenek), iki dilli, İngilizce kalsın.
   Konuşma sayılan yazı: ekranın alt bölümünde, ortada duran cümle veya konuşan adı olan satır.
5. **İkonlar ve konuşan adı** iki dilli görünümde de aynı kurallara uyar.

## Pencere

Solda menü, sağda sayfa, en altta her zaman görünen durum satırı.

| Sayfa | İçinde ne var |
|---|---|
| Oyunlar | Oyun listesi; seçince paketi, yazı ayarı ve yerleşimi birlikte gelir. Oyun ekle / sil, paket hazırla. Eski "Oyun paketi" ve "Profiller" buraya taşınır. |
| Altyazı | Dil seçimi, menülerin dili, yazı boyu, stil, renkler, önizleme. |
| Yer | Türkçenin yeri; "Oyunun üstünde yerleştir" düğmesi ile fareyle sürükleme. |
| Defter | Kaydedilen cümleler ve oyundaki son konuşmalar, iki dilde. |
| Çeviri | Gemini / bu bilgisayar, anahtar, özel adlar. |

Durum satırı: hangi oyun, hangi çevirici (Gemini / Qwen), bugün kalan soru sayısı.
Kalan sayı programın kendi saydığıdır; Google kalanı bildirmiyor.

## Önerilen eklentiler (Efe seçecek)

- **Defter:** Ctrl+Alt+K o anki cümleyi iki dilde kaydeder. Dosya yalnız bu bilgisayarda durur.
- **Geçmiş:** kaçan konuşmaları okumak için son 200 satır. Program kapanınca silinir.
- **Canlı yerleştirme:** Türkçe yazı oyunun üstünde sürüklenir, bırakınca yeri kaydedilir.
- **Durum satırı:** yukarıda.
- **Gönderilmeyecek yazılar:** listedeki ad ekranda okunursa (ör. PS hesabının adı) o yazı
  Google'a gönderilmez. 3 Aralık günlüğünde PS ana ekranındaki hesap adının yazı resmi olarak
  Gemini'ye gittiği görüldü.

## Düşünülen öbür yollar

- İngilizceyi de bizim yazmamız: düzgün görünür ama okuma hatası yanlış İngilizce gösterir. Elendi.
- Her yazıyı iki dilli yapmak: menüler dolar, yazılar üst üste biner. Seçenek olarak kaldı.
- Ayrı bir pencerede çeviri: oyundan göz ayırmak gerekir. Elendi.

## Bu işte olmayanlar

Yeni indirme yok, yeni model yok, TV uygulaması yok, çeviri hızı ve okuma değişmiyor.

## Yapım sırası (her adım bir kayıt, önce testler)

1. İki dilli çizim: konuşma mı menü mü kararı, Türkçenin yeri, çakışma kuralı.
2. "Önce İngilizce" gecikmesi.
3. Oyunlar sayfası; eski ayarlar kaybolmadan taşınır.
4. Altyazı ve Yer sayfaları, önizleme, canlı yerleştirme.
5. Seçilen eklentiler (Defter, Geçmiş, durum satırı, gönderilmeyecek yazılar).
6. Kayıtlı oyun görüntüsüyle deneme, sonra Efe ile gerçek oyunda deneme.

## Bitti sayılması için

- Kayıtlı Jedi görüntüsünde ve konuşma denemesinde iki dil birlikte okunuyor, üst üste binme yok.
- Dil değişince program yeniden açılmadan ekrana yansıyor.
- Eski profil ve paket ayarları yeni pencerede aynen duruyor.
- Bütün testler geçiyor.
