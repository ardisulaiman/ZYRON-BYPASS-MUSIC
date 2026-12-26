@echo off
cd /d "%~dp0"
if exist "ZYRON.exe" (
  start "" "ZYRON.exe"
  exit /b
)
if not exist ".venv\Scripts\pythonw.exe" (
  echo Jalankan setup.bat terlebih dahulu.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "desktop_host.py"
