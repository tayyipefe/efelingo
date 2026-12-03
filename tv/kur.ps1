# Installs Efelingo on a television or a phone and gives the permissions that some menus hide.
param([string]$Device = "", [switch]$Quiet)

$package = "com.efe.altyazitr"
$apk = Join-Path $PSScriptRoot "Efelingo-TV.apk"
$adb = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
[Console]::OutputEncoding = [Text.Encoding]::UTF8

function Say($text, $color = "White") { Write-Host $text -ForegroundColor $color }
function Yes($question) {
    if ($Quiet) { return $false }
    return (Read-Host "$question (E/H)").Trim().ToLower().StartsWith("e")
}
function Devices {
    & $adb devices | Select-Object -Skip 1 | ForEach-Object {
        $part = $_ -split "\s+"
        if ($part.Count -ge 2 -and $part[0]) { [pscustomobject]@{ Name = $part[0]; State = $part[1] } }
    }
}
function Wait-Device($name) {
    for ($n = 0; $n -lt 30; $n++) {
        $found = Devices | Where-Object Name -eq $name
        if ($found.State -eq "device") { return $true }
        if ($found.State -eq "unauthorized" -and $n -eq 0) {
            Say "`nEkrana bak: 'USB hata ayıklamaya izin verilsin mi?' sorusuna 'Her zaman izin ver' deyip onayla." Yellow
        }
        Start-Sleep 2
    }
    return $false
}
function Connect-Screen {
    Say "`nTelevizyonun (telefonun) adresini yaz. Örnek: 192.168.1.20"
    Say "Adres nerede? Ayarlar > Ağ ve internet > bağlı olduğun Wi-Fi > IP adresi" DarkGray
    $address = (Read-Host "Adres").Trim()
    if ($address -notmatch '^\d{1,3}(\.\d{1,3}){3}(:\d{2,5})?$') { Say "Adres 192.168.1.20 gibi dört sayı olmalı." Red; return "" }
    if ($address -notmatch ":") { $address = "${address}:5555" }
    Say "Bağlanılıyor..."
    $answer = (& $adb connect $address) -join " "
    if ($answer -match "connected to") { return $address }
    Say "`nBöyle bağlanamadı. Televizyonda 'Kablosuz hata ayıklama' varsa eşleştirelim:" Yellow
    Say "Geliştirici seçenekleri > Kablosuz hata ayıklama > 'Cihazı eşleştirme koduyla eşle'"
    if (-not (Yes "Orada bir adres ve 6 rakam yazıyor mu?")) { return "" }
    $pair = (Read-Host "Eşleştirme adresi (iki noktadan sonrası dahil)").Trim()
    $code = (Read-Host "6 rakam").Trim()
    if ($pair -notmatch '^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$' -or $code -notmatch '^\d{6}$') { Say "Adres ya da kod yanlış yazıldı." Red; return "" }
    & $adb pair $pair $code
    Say "`nŞimdi 'Kablosuz hata ayıklama' ana sayfasındaki adresi yaz (sonundaki sayı öbüründen farklıdır)."
    $address = (Read-Host "Adres (iki noktadan sonrası dahil)").Trim()
    if ($address -notmatch '^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$') { return "" }
    $answer = (& $adb connect $address) -join " "
    if ($answer -match "connected to") { return $address }
    return ""
}
function On($arguments) { & $adb -s $Device @arguments 2>&1 }

Say "EFELINGO - televizyona / telefona kurulum" Cyan
if (-not (Test-Path $adb)) { Say "adb bulunamadı: $adb" Red; exit 1 }
if (-not (Test-Path $apk)) { Say "Efelingo-TV.apk bu klasörde yok." Red; exit 1 }

if (-not $Device) {
    & $adb start-server 2>&1 | Out-Null
    $list = @(Devices | Where-Object { $_.State -in "device", "unauthorized" })
    if ($list.Count) {
        Say "`nBağlı cihazlar:"
        for ($n = 0; $n -lt $list.Count; $n++) {
            $model = if ($list[$n].State -eq "device") { & $adb -s $list[$n].Name shell getprop ro.product.model } else { "ekranında izin bekliyor" }
            Say "  $($n + 1)) $model  ($($list[$n].Name))"
        }
    }
    Say "  W) Wi-Fi ile bağlan (televizyon için)"
    $pick = (Read-Host "Hangisi?").Trim().ToLower()
    if ($pick -match '^\d+$' -and [int]$pick -ge 1 -and [int]$pick -le $list.Count) { $Device = $list[[int]$pick - 1].Name }
    else { $Device = Connect-Screen }
}
if (-not $Device) {
    Say "`nBağlanılamadı. Bak: KURULUM-TV.md, '1. yol'. Flaş bellekle de kurabilirsin ('2. yol')." Red
    exit 1
}
if (-not (Wait-Device $Device)) { Say "Cihaz izin vermedi ya da bağlantı koptu." Red; exit 1 }

$version = On @("shell", "getprop", "ro.build.version.release")
$model = On @("shell", "getprop", "ro.product.model")
Say "`nCihaz: $model   Android $version" Green

Say "Kuruluyor (yarım dakika sürebilir)..."
$result = (On @("install", "-r", "-g", $apk)) -join " "
if ($result -notmatch "Success") { Say "Kurulamadı: $result" Red; exit 1 }
Say "Kuruldu." Green

On @("shell", "appops", "set", $package, "SYSTEM_ALERT_WINDOW", "allow") | Out-Null
$overlay = (On @("shell", "appops", "get", $package, "SYSTEM_ALERT_WINDOW")) -join " "
if ($overlay -match "allow") { Say "Üstte gösterme izni verildi." Green } else { Say "Üstte gösterme izni verilemedi: $overlay" Yellow }

if (Yes "`nHer BAŞLAT'ta çıkan 'ekran kaydedilsin mi' sorusu bir daha çıkmasın mı? (yalnız Efelingo için)") {
    On @("shell", "appops", "set", $package, "PROJECT_MEDIA", "allow") | Out-Null
    Say "Tamam." Green
}
if (Yes "Kumandadaki bir tuşla bütün ekranı çevirmek ister misin? (tuş izni verir)") {
    $service = "$package/$package.KeyService"
    $now = ((On @("shell", "settings", "get", "secure", "enabled_accessibility_services")) -join "").Trim()
    if ($now -eq "null") { $now = "" }
    if ($now -notlike "*$service*") {
        $all = if ($now) { "${now}:$service" } else { $service }     # others keep theirs
        On @("shell", "settings", "put", "secure", "enabled_accessibility_services", "'$all'") | Out-Null
        On @("shell", "settings", "put", "secure", "accessibility_enabled", "1") | Out-Null
    }
    Say "Tamam. Tuşu Efelingo'da seç: Okuma > Ekranı çevirme tuşu." Green
}
On @("shell", "am", "start", "-n", "$package/.MainActivity") | Out-Null
Say "`nBitti. Efelingo ekranda açıldı." Cyan
