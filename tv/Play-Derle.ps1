# Builds the Google Play bundle Efelingo-Play.aab, signed with the upload key that Play-Anahtari.ps1 made.
# The password is asked every time and given to Gradle only for this build; it is never written to a file.
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Say($text, $color = "White") { Write-Host $text -ForegroundColor $color }
function Plain($secure) {
    [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}

$key = Join-Path $env:USERPROFILE ".efelingo\play-yukleme.jks"
if (-not (Test-Path $key)) { Say "Önce Play-Anahtari.ps1 ile yükleme anahtarını yap." Red; exit 1 }

$env:EFELINGO_PLAY_PASS = Plain (Read-Host "Yükleme anahtarının şifresi" -AsSecureString)
$env:JAVA_HOME = "C:\Program Files\Android\openjdk\jdk-21.0.8"
Push-Location $PSScriptRoot
try {
    & .\gradlew.bat --console=plain :app:bundlePlay
    $ok = $LASTEXITCODE -eq 0
} finally {
    Pop-Location
    Remove-Item Env:EFELINGO_PLAY_PASS -ErrorAction SilentlyContinue
}
if (-not $ok) { Say "Derleme olmadı. Şifre yanlış olabilir; yukarıdaki hataya bak." Red; exit 1 }

Copy-Item (Join-Path $PSScriptRoot "app\build\outputs\bundle\play\app-play.aab") (Join-Path $PSScriptRoot "Efelingo-Play.aab") -Force
Say "Hazır: Efelingo-Play.aab" Green
Say "Play Console'da: Test > Kapalı test > Yeni sürüm oluştur > bu dosyayı yükle."
