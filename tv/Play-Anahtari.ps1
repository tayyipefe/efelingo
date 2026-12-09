# Makes Google Play's upload key once, outside the project: %USERPROFILE%\.efelingo\play-yukleme.jks.
# The password is typed here and reaches keytool through an environment variable of this window only;
# it is never written to a file or shown.
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Say($text, $color = "White") { Write-Host $text -ForegroundColor $color }
function Plain($secure) {
    [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}

$folder = Join-Path $env:USERPROFILE ".efelingo"
$key = Join-Path $folder "play-yukleme.jks"
$keytool = "C:\Program Files\Android\openjdk\jdk-21.0.8\bin\keytool.exe"
if (-not (Test-Path $keytool) -and $env:JAVA_HOME) { $keytool = Join-Path $env:JAVA_HOME "bin\keytool.exe" }
if (-not (Test-Path $keytool)) { Say "keytool bulunamadı (Java). Android Studio kurulu mu?" Red; exit 1 }
if (Test-Path $key) { Say "Anahtar zaten var: $key`nYenisini yapmıyorum; bu anahtarla devam et." Yellow; exit 0 }

Say "Google Play yükleme anahtarı yapılacak." Cyan
Say "Bir şifre seç (en az 8 harf). Bu şifreyi ve anahtar dosyasını kaybetme, kimseye verme."
$one = Plain (Read-Host "Şifre" -AsSecureString)
$two = Plain (Read-Host "Şifre (tekrar)" -AsSecureString)
if ($one -ne $two) { Say "İki şifre aynı değil. Baştan çalıştır." Red; exit 1 }
if ($one.Length -lt 8) { Say "Şifre en az 8 harf olmalı. Baştan çalıştır." Red; exit 1 }

New-Item -ItemType Directory -Force $folder | Out-Null
$env:EFELINGO_PLAY_PASS = $one
try {
    & $keytool -genkeypair -keystore $key -storetype PKCS12 -alias efelingo -keyalg RSA -keysize 4096 -validity 10000 `
        -dname "CN=Efelingo" -storepass:env EFELINGO_PLAY_PASS -keypass:env EFELINGO_PLAY_PASS
    $ok = $LASTEXITCODE -eq 0
} finally {
    Remove-Item Env:EFELINGO_PLAY_PASS -ErrorAction SilentlyContinue
}
if (-not $ok) { Say "Anahtar yapılamadı; yukarıdaki hataya bak." Red; exit 1 }

Say "`nTamam: $key" Green
Say "Bu dosyayı yedekle (USB bellek ya da kendi bulut hesabın) ve şifreyi güvenli bir yere yaz." Yellow
Say "Play dosyasını yapmak için: Play-Derle.ps1"
