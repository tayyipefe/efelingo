# Efelingo 2.8: eksikler raporu

Başka bir yapay zekânın hazırladığı uzun istek listesi (gerçek zamanlı altyazı, kalite, önbellek, öğrenme, platformlar) koda göre tek tek kontrol edildi. Bu belgede yalnızca kodda kanıtı olan şeyler yazıyor. Her sayının yanında nasıl elde edildiği belirtildi.

## 1. Zaten var olanlar (kodda kanıtıyla)

| İstenen | Durum | Nerede |
|---|---|---|
| Değişmeyen karede OCR yapmama | Var | `pc/altyazitr/text_logic.py` `ChangeDetector`, `worker.py` (`detector.changed`) |
| Aynı yazının tekrar çevrilmemesi, kararlı okuma | Var | `text_logic.SubtitleTracker`, `captions.CaptionTracker`, `reading.reread` |
| Yazı kaybolunca çevirinin kalkması | Var (bilgisayar ve telefon) | `worker._clear`; TV'de eksik var, aşağıda 3. bölüm |
| Siyah ekran | Var | `capture.is_black`; pencere siyah gelirse bütün ekran yakalanıyor |
| Düğmelerin çevrilmemesi | Var | `buttons.py` (`[X]` biçimi), Android `steady/ButtonNames` |
| Konuşan adı, korunan adlar | Var | `text_logic.split_speaker`, oyun paketlerindeki `names`, `private.py` |
| Oyun paketi: tam eşleşme, benzer eşleşme, yama dosyası | Var | `packs.py` (`find`, `_near`), `patch_file.py` (.pak/.locres) |
| Çeviri sırası | Var | gizli ad → paket/ortak sözler → bellek → Gemini (dakikalık sınır, hata molası) → kendi ekran kartı (Ollama) → Argos (internetsiz) |
| Kalıcı çeviri belleği | Var | `cache.py` (SQLite), Android ve iPhone `TextCache` |
| Bozuk ayar dosyasında çökmeme | Var | `settings.py`, testi `test_broken_settings_file_is_kept_aside` |
| Öğrenme: kelime defteri, seri, puan, rozet, öğretmen | Var | `lessons.py`, `progress.py`, `learn_badges.py`, `teacher.py`; Android'de Anki dışa aktarımı (`AnkiFile.kt`) |
| Okuma ve cevap süresi | Kısmen vardı | `records.py`; yalnız bellekte tutuluyor, program kapanınca kayboluyordu |

## 2. Bulunan ve bu sürümde düzeltilen eksikler

1. **Bilgisayar, kötü çeviriyi kalıcı belleğe yazıyordu.** Gemini'nin ya da yerel modelin cevabı yalnızca "boş değil mi" diye bakılıp belleğe giriyordu. Telefon ve iPhone'da İngilizce kalan cevabı eleyen `differs` kontrolü vardı, bilgisayarda yoktu.
   - Düzeltme: yeni `pc/altyazitr/answer_check.py`. Bir cevap şu durumlarda ne gösteriliyor ne de belleğe yazılıyor:
     - İngilizcenin aynısı
     - çoğu İngilizce kalmış (yalnız 3 kelimeden uzun yazılarda)
     - modelin notu ("çeviremem", "Çeviri:", "As an AI…")
     - bozuk işaretler
     - takılıp aynı kelimeyi tekrarlamış
     - düğme kaybolmuş
     - korunan ad çevrilmiş
     - satır sayısı çok artmış
   - Reddedilen cevabın yerine sıradaki motor çalışıyor.
2. **Hiçbir platform modelin notunu ayırt etmiyordu.** Gemini "Üzgünüm, çeviremem" yazsa bu Türkçe göründüğü için ekrana çıkıyor ve belleğe giriyordu. Aynı kural Android'e (`Translator.kt`) ve iPhone'a (`Translation.swift`) da eklendi.
3. **Bozuk bellek dosyası bilgisayarda programı açtırmıyordu.** `cache.db` bozuksa açılışta hata veriyordu. Artık dosya `cache.db.bozuk-<tarih>` adıyla kenara alınıyor ve yeni bellek açılıyor.
4. **Bilgisayarın belleği sınırsız büyüyordu.** Telefonlar gibi en yeni 20.000 çeviriyle sınırlandı. Oyun paketlerinin öğrendiği satırlar bu sınıra dahil değil.
5. **Aşamaların süresi kaydedilmiyordu.**
   - Yeni `pc/altyazitr/measure.py` okuma, çeviri ve toplam süreyi, hangi motorun cevap verdiğini ve hazır cevap oranını tutuyor.
   - Bunlar "Kontrol" sayfasında "Genelde: …" satırında görünüyor ve program kapanınca `%APPDATA%\AltyaziTR\olcumler.json` dosyasına yazılıyor.
   - Dosyada yalnız sayılar var; yazı da resim de yok. Hiçbir yere gönderilmiyor.
6. **Ölçüm betiği yoktu.** `pc/tools/olcum.py` bu bilgisayarda gerçek ölçüm yapıyor; sonuçlar aşağıda.

## 3. Bulunan ama henüz düzeltilmeyen eksikler

İlk üç eksik 2.8'de kapatıldı (aşağıdaki "2.8'de eklenenler" bölümüne bak).

4. **Paketteki benzer satırı bulma sınırlı.** Tek harf OCR hatasıyla okunan 357 satırın 81'i (%23) pakette bulunamıyor ve Gemini'ye soruluyor. Yanlış satır seçilmiyor (0); kaçan satırlar yalnızca soru harcatıyor.
5. **Telefonda ve iPhone'da aşama ölçümü yok.** Ölçüm bu sürümde yalnız bilgisayara eklendi.
6. **Kendi ekran kartında model (Ollama) için bellek kuralı.** Oyun bitince `rest()` çağrılıyor. Ekran kartı belleğinin gerçekten boşaldığı ölçülmedi.

## 4. Ölçümler

Bu bilgisayarda `pc\.venv\Scripts\python.exe pc\tools\olcum.py` ile 16 Aralık 2026'da ölçüldü. Ölçülen paket Jedi Survivor (357 satır); resimler `pc/out/real` klasöründeki 4 gerçek oyun kesiti.

| Ölçüm | Sonuç |
|---|---|
| Paket, tam eşleşme | 357/357 bulundu, ortanca 0,002 ms |
| Paket, tek harf OCR hatalı okuma | 276 doğru, 0 yanlış, 81 bulunamadı; ortanca 0,09 ms |
| Kalıcı bellek (SQLite) | 357/357 bulundu, ortanca 0,06 ms |
| Yeni cevap kontrolü | ortanca 0,37 ms; paketlerdeki doğru satırlardan reddedilen: 0 |
| Windows OCR, oyun kesiti | ortanca 39 ms, en yavaş 65 ms |
| Argos (internetsiz) ilk yükleme | 5,8 sn (oyun başında bir kez) |
| Argos, kısa yazı (2–5 kelime) | ortanca 38 ms |
| Argos, uzun yazı (12+ kelime) | ortanca 94 ms |

**Ölçülmeyenler**

| Ne | Neden |
|---|---|
| Gemini cevap süresi | Anahtar kullanılmadı, ücretsiz günlük hak harcanmadı. |
| Gerçek PS5 ile uçtan uca süre | PS5 ile canlı deneme yapılmadı. Program artık her yazıda `toplam` süresini tutuyor; bir oyundan sonra `olcumler.json` dosyasına bakılabilir. |
| Android TV'de bellek kullanımı, telefonda pil | Cihazda ölçülmedi. |
| iPhone'da arka plana geçiş | Gerçek iPhone'da denenmedi. |
| OCR karakter doğruluğu | Elle doğru yazılmış resim seti yok. |

İstek listesindeki hedefler (örneğin "kısa metinde 500 ms altı") Gemini ve gerçek PS5 ölçülmeden "ulaşıldı" sayılmaz. Yukarıdaki sayılar yalnız bellek, paket, OCR ve internetsiz çeviri aşamaları içindir.

## 5. Testler

| Platform | Sonuç |
|---|---|
| Windows | `pytest`: 1546 test, hepsi geçti |
| Android | `gradlew testDebugUnitTest`: 527 test, 0 hata |
| iPhone | GitHub Actions'ta derleniyor; sonuç `iphone-cikti` dalındaki `result.txt` dosyasında |

Yeni testler:
- `test_answer_check.py`: kurallar, ayrıca paketlerdeki her doğru satırın geçtiği
- `test_measure.py`
- `test_memory.py`: bozuk dosya ve sınır
- `test_translation.py`: kötü cevap belleğe girmiyor
- `TranslatorTest.kt` ve `AnswerCheckTests.swift`: model notu

## 6. Örnek akış

Gemini, "We need to find the boat." için "Üzgünüm, bu metni çeviremem." diye cevap verirse:

1. `answer_check.problem` bu cevaba "model" der.
2. Cevap belleğe yazılmaz ve günlüğe "Gemini cevabı kullanılmadı (model)" düşer.
3. Sıradaki motor çalışır (yerel model ya da Argos). Ekrana Türkçe bir yazı gelir.
4. Aynı satır bir daha görüldüğünde Gemini'ye yeniden sorulur, çünkü kötü cevap saklanmadı.

## 7. 2.8'de eklenenler

1. **TV'de eski yazı kalmıyor.** Gönderen her satıra kimlik (`sid`, programın bir çalışması), sıra (`seq`) ve süre
   (`lease`, 1 sn) ekliyor; yazı ekrandayken 0,25 saniyede bir tekrar ediyor. Gönderen susarsa yazısı son sözünden
   en geç 1 saniye sonra kalkıyor; arka arkaya iki kayıp tekrar yazıyı kaldırmıyor. Ekranın tek sahibi var: o anki
   yazının göndereni. Başka bir gönderen ekranı yalnız kendi yeni satırıyla (hemen) ya da sahibin süresi bitince
   alıyor; sahip buradayken onun tekrarları ve "gizle" mesajı sahibin yazısına dokunmuyor. Süreli engel yok:
   telefon ile bilgisayar arasında hemen geçilebiliyor. Aynı programın yeni bağlantısı aynı kimlik ve sırayla
   sürdüğü için eski bağlantının geç gelen mesajı düşüyor. Kimliksiz (2.8'den eski) gönderen eskisi gibi çalışır.
   Bilgisayar ve Android'de test edildi; iPhone'da derleme ve testler yalnız iOS CI'da çalışır.
2. **Gemini'ye konuşma bağlamı.** Aynı oyundaki son en çok 4 konuşma satırı (toplam 500 harf) "yalnız bağlam"
   diye ayrı veriliyor. Menüler, tek kelimeler ve gizli adlı satırlar girmiyor; oyun değişince ve program kapanınca
   siliniyor. Yalnız Gemini seçiliyken gidiyor.
3. **Çeviri puanı.** Bilgisayarın Kontrol sayfasında seçilen satıra "Daha iyi / Aynı / Daha kötü". Yalnız
   `geri-bildirim.json` dosyasında (sürümlü; bozuksa kenara alınır), "Puanları sil" ile silinir. Telefonlarda son
   satırlar listesi olmadığı için orada yok.

## 8. Sıradaki en önemli işler

1. Paketteki benzer satırı bulmayı iyileştirmek (tek harf OCR hatası).
2. Telefonda ve iPhone'da aşama ölçümü.
3. Bağlantı kopunca TV'de yazının gerçekten 1 saniye içinde kalktığının gerçek cihazda ölçülmesi.
