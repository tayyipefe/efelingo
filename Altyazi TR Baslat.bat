@echo off
rem The pythonw.exe of the venv opens a black window, so the real one is started directly.
cd /d "%~dp0pc"
for /f "tokens=1,* delims== " %%a in (.venv\pyvenv.cfg) do if "%%a"=="home" set "PYHOME=%%b"
set "__PYVENV_LAUNCHER__=%~dp0pc\.venv\Scripts\pythonw.exe"
start "" "%PYHOME%\pythonw.exe" -m altyazitr.app
