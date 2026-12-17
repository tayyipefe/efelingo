# SPDX-License-Identifier: AGPL-3.0-only
# Efelingo for Windows: makes Efelingo-PC-Kurulum-<sürüm>.exe.
# Needs PyInstaller in pc\.venv and Inno Setup 6 (winget install JRSoftware.InnoSetup).
# The work folder and the result stay outside the repository: D:\Efelingo-Kurulum.
$ErrorActionPreference = "Stop"
$pc = Split-Path $PSScriptRoot -Parent
$python = Join-Path $pc ".venv\Scripts\python.exe"
$version = (Select-String -Path (Join-Path $pc "altyazitr\settings.py") -Pattern '^VERSION = "(.+)"').Matches[0].Groups[1].Value
$root = "D:\Efelingo-Kurulum"
$build = Join-Path $root "build"
$out = Join-Path $root "Efelingo-$version"
New-Item -ItemType Directory -Force $build, $out | Out-Null

Write-Host "Efelingo $version paketleniyor..."
$env:QT_QPA_PLATFORM = "offscreen"
& $python -c "import sys; from PySide6.QtGui import QGuiApplication; a = QGuiApplication(sys.argv); from pathlib import Path; from altyazitr import badge; badge.save(Path(sys.argv[1]))" (Join-Path $build "efelingo.ico")
Remove-Item Env:QT_QPA_PLATFORM
Set-Content -Encoding utf8 (Join-Path $build "Efelingo.pyw") "import sys`r`n`r`nfrom altyazitr.app import main`r`n`r`nif __name__ == `"__main__`":`r`n    sys.exit(main())`r`n"

Push-Location $build
try {
    & $python -m PyInstaller --noconfirm --clean --windowed --name Efelingo --icon efelingo.ico --paths $pc `
        --workpath work --distpath dist --specpath . `
        --add-data "$pc\packs;packs" --add-data "$pc\phrases;phrases" `
        --collect-all altyazitr --collect-all argostranslate --collect-all ctranslate2 --collect-all stanza `
        --collect-all wordfreq --collect-all sentencepiece --collect-all winocr --collect-all windows_capture `
        --collect-submodules winrt --collect-submodules google.genai `
        --exclude-module pytest --exclude-module tests Efelingo.pyw
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller durdu" }
} finally { Pop-Location }

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup bulunamadı" }
& $iscc "/DVersion=$version" "/DBuild=$build\dist" "/DOut=$out" (Join-Path $PSScriptRoot "Efelingo.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup durdu" }
Write-Host "Hazır: $out\Efelingo-PC-Kurulum-$version.exe"
