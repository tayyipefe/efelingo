# Efelingo

Efelingo, PS5 oyunlarındaki İngilizce altyazıları ve ekrandaki yazıları Türkçeye çevirmek için geliştirilen bir uygulamadır. Oyunu PS Remote Play üzerinden oynarken çevirileri Windows bilgisayarında veya Android TV ekranında gösterir. Android telefon, oyunu okuyup çeviriyi televizyona gönderen bir okuyucu olarak da kullanılabilir.

Depoda Windows uygulamasının Python kaynak kodu ve Android TV/telefon uygulamasının Gradle kaynak kodu bulunur. Hazır APK dosyaları depoya eklenmez.

## Özellikler

- Ekrandaki İngilizce yazıları OCR ile okur ve Türkçe çeviriyi altyazının yanında, üzerinde veya ekran katmanı olarak gösterir.
- Oyun başına çeviri profilleri, yazı görünümü, çeviri geçmişi ve önbellek sunar.
- Windows sürümünde Gemini ve çevrimdışı Argos Translate motorları bulunur.
- Android sürümünde cihaz içi ML Kit çevirisi ve Gemini desteği vardır.
- Android TV'de tek başına çalışma, başka cihazdan çeviri alma ve telefon okuyucudan çeviri alma görevleri bulunur.

## Windows kurulumu

Hazır kurulum dosyası `pc/kurulum/Kurulum-Yap.ps1` ile yapılır (PyInstaller ve Inno Setup 6 gerekir); sonuç `Efelingo-PC-Kurulum-<sürüm>.exe` olur. Kaynak koddan çalıştırmak için:

### Gereksinimler

- Windows bilgisayar ve Python 3.12
- Windows için PS Remote Play
- Windows İngilizce OCR bileşeni
- Gemini ile çeviri kullanacaksan Google AI Studio'dan alınmış bir Gemini API anahtarı

İngilizce OCR bileşeni kurulu değilse PowerShell'i yönetici olarak açıp şu komutu çalıştır:

```powershell
Add-WindowsCapability -Online -Name "Language.OCR~~~en-US~0.0.1.0"
```

### Kurulum ve başlatma

PowerShell'de:

```powershell
git clone https://github.com/tayyipefe/efelingo.git
cd efelingo
py -3.12 -m venv pc/.venv
./pc/.venv/Scripts/python.exe -m pip install --upgrade pip
./pc/.venv/Scripts/python.exe -m pip install -r pc/requirements.txt
& "./Efelingo Baslat.bat"
```

İlk açılışta Gemini anahtarı istenir. Anahtar proje dosyalarına yazılmaz; Windows kullanıcı ayarlarında saklanır. Çeviri motoru ve oyun ayarları uygulamanın sistem tepsisi simgesinden açılan pencerede düzenlenebilir.

### Kullanım

1. PS Remote Play'i açıp PS5'e bağlan; oyunda İngilizce altyazıları etkinleştir.
2. Efelingo'yu `Efelingo Baslat.bat` ile başlat.
3. Efelingo penceresinden oyunu ve altyazı alanını seçip görünüm/çeviri ayarlarını yap.

## Android TV ve telefon

Android kaynak kodu `tv/` klasöründedir. TV'nin kendi PS Remote Play uygulamasıyla çalıştığı **Tek başına** görev için kurulum belgesinde Android TV 12 veya üzeri gereksinimi belirtilir. **Yalnız ekran** ve **Okuyucu** görevlerinde cihazlar aynı Wi-Fi ağı üzerinden haberleşir.

- [Android TV kurulumu ve kullanım adımları](tv/KURULUM-TV.md)
- [Telefonu okuyucu olarak kurma](tv/KURULUM-TELEFON.md)

APK dosyaları depoda bulunmadığı için kurulum betiğini çalıştırmadan önce oluşturmak gerekir. Android Studio, JDK 21 ve Android SDK 36 kurulduktan sonra PowerShell'de:

```powershell
cd tv
.\gradlew.bat assembleDebug
Copy-Item .\app\build\outputs\apk\debug\app-debug.apk .\Efelingo-TV.apk
.\TVye-Kur.bat
```

`TVye-Kur.bat`, Android SDK içindeki `adb` aracını kullanır ve televizyon için kurulum belgesindeki hata ayıklama/izin adımlarını gerektirir. Telefon kurulumu için ayrı yönergeleri izleyin; telefon APK'sı da depoya eklenmez.

## Depo yapısı

- `pc/` — Windows uygulaması ve Python bağımlılıkları
- `tv/` — Android TV/telefon uygulaması, Gradle yapılandırması ve kurulum belgeleri
- `settings.schema.json` — PC ve Android tarafının kullandığı ayar şeması
- `PLAN.md` — proje kapsamı ve geliştirme planı

## Notlar

- PS Remote Play'in çalışması ve oyun altyazılarının açık olması gerekir.
- Android'de ekran yakalama ve üstte gösterme izinleri istenebilir.
- Gemini çevrimiçi çeviri için API anahtarı ve internet bağlantısı gerektirir; Windows'ta Argos Translate çevrimdışı yedek olarak bulunur.
