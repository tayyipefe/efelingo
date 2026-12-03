@echo off
chcp 65001 >nul
cd /d "%~dp0..\pc"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -u -m altyazitr.give_apk
echo.
pause
