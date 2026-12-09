# Efelingo'yu iPhone'a kurmak

Mac gerekmez. Uygulama GitHub'daki bir bulut Mac'te derlenir, sen de bilgisayardan Sideloadly ile iPhone'a yüklersin.
Ücretsiz Apple hesabıyla olur; tek fark, uygulamanın **7 günde bir yeniden yüklenmesi** gerekir.

## 1. Bir kere yapılacaklar (bilgisayarda)

1. **GitHub hesabı**: github.com'da hesap aç. Sağ üstten **New repository** → adı `efelingo`, **Private** seç,
   README ekleme, oluştur. GitHub kullanıcı adını Claude'a söyle.
2. **İlk gönderim**: Claude kodu bu depoya gönderir. İlk seferde tarayıcıda GitHub giriş penceresi açılır; girişi
   sen yaparsın (şifreni Claude'a yazma).
3. **Sideloadly**: sideloadly.io sitesinden Windows sürümünü indirip kur. İsterse Apple'ın sitesinden iTunes ve
   iCloud'u da kur (Microsoft Store sürümü değil, Apple'ın sitesindeki sürüm).

## 2. Uygulamayı almak

Kod GitHub'a gidince bulut Mac uygulamayı derler (yaklaşık 20–40 dakika, ilk sefer daha uzun).
Sonuç `iphone-cikti` dalına `Efelingo.ipa` olarak düşer; Claude onu bilgisayara indirir ve yerini söyler.

## 3. iPhone'a yüklemek (Sideloadly)

1. iPhone'u kabloyla bilgisayara tak, iPhone'da **Bu bilgisayara güven**'e bas.
2. Sideloadly'yi aç. `Efelingo.ipa` dosyasını pencereye sürükle.
3. **Apple ID** kutusuna kendi Apple hesabının e-postasını yaz, **Start**'a bas. Şifreyi Sideloadly sorar; sen yazarsın.
4. Bitince iPhone'da: **Ayarlar > Genel > VPN ve Cihaz Yönetimi** → kendi Apple hesabın → **Güven**.
5. iOS 16 ve sonrası: **Ayarlar > Gizlilik ve Güvenlik > Geliştirici Modu**'nu aç, iPhone yeniden başlar, **Aç** de.

## 4. İlk açılış

1. Efelingo'yu aç. **Yerel ağ** izni sorarsa **İzin Ver** (PS5'e ve TV'ye bağlanmak için şart).
   Yanlışlıkla reddettiysen: **Ayarlar > Gizlilik ve Güvenlik > Yerel Ağ > Efelingo**'yu aç.
2. **Bağlantı** sekmesi:
   - **PSN ile giriş yap**: Sony'nin kendi sayfası açılır, PSN e-posta ve şifrenle gir (Google ile giriş burada çalışmaz).
   - PS5'te **Ayarlar > Sistem > Uzaktan Oynatma > Cihazı Bağla**. Ekrandaki 8 haneli kodu yaz, **PS5'i ara**, **Eşleş**.
   - TV istersen: TV'de Efelingo açıkken **Televizyonu bul**, TV ekranındaki 4 haneli kodu yaz.
3. **Çeviri** sekmesi: iOS 18 ve sonrasında **Telefon** (internetsiz, Apple'ın çevirisi) seçili gelir. İlk seferde
   **Türkçe dil paketini hazırla**'ya bas, iPhone paketi indirmek için izin ister. Daha eski iOS'ta Gemini anahtarı gerekir.
4. **Başla** sekmesi → **Başlat**.

## Oynarken

- Efelingo **açık ve önde** kalsın. Ekran kendiliğinden kararmaz; iPhone'u kilitlersen ya da başka uygulamaya geçersen
  okuma durur. Şarjda tutman iyi olur.
- PS5'e aynı anda başka bir Uzaktan Oynatma (PC'de ya da telefonda) bağlıysa Efelingo bağlanamaz.
- Altyazı okunmuyorsa **Başla** sayfasında okunan yeri değiştir (Alt kısım / En alt / Geniş).

## 7 günde bir

Ücretsiz Apple hesabıyla imza 7 gün geçerli. Süre bitince uygulama açılmaz; 3. adımı tekrarla (aynı `.ipa` olur).
Bilgiler (PSN, PS5 eşleşmesi, ayarlar) iPhone'da kalır, yeniden eşleşmen gerekmez.

## Gizlilik

PSN şifren yalnız Sony'nin sayfasına yazılır. PS5 anahtarları, PSN hesap numaran ve Gemini anahtarın yalnız iPhone'da
saklanır. Google'a (Gemini seçiliyse) yalnız altyazı yazısı gider, ekran görüntüsü gitmez.
