$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    & py -3 -m venv .venv
} else {
    & python -m venv .venv
}
if ($LASTEXITCODE -ne 0) { throw "Python 3.10+ diperlukan." }
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Instalasi dependensi gagal." }
New-Item -ItemType Directory -Force tools | Out-Null
& $python -c "import imageio_ffmpeg, shutil; shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), 'tools/ffmpeg.exe')"
if ($LASTEXITCODE -ne 0) { throw "Persiapan FFmpeg gagal." }
Write-Host "Selesai. Buka start.bat."
Read-Host "Enter untuk menutup"
