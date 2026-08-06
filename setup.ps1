$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

Write-Host "Setting up ZYRON BYPASS MUSIC..." -ForegroundColor Cyan

$pythonCommand = Get-Command py -ErrorAction SilentlyContinue
if ($pythonCommand) {
    & py -3 -m venv .venv
} else {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw "Python 3.10 or newer is required. Download it from https://www.python.org/downloads/windows/"
    }
    & python -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt

$ffmpegExe = Get-ChildItem -LiteralPath ".\tools" -Recurse -Filter "ffmpeg.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $ffmpegExe) {
    Write-Host "Downloading FFmpeg Essentials..." -ForegroundColor Cyan
    $archive = Join-Path $PSScriptRoot "ffmpeg-essentials.zip"
    $toolsDirectory = Join-Path $PSScriptRoot "tools"
    New-Item -ItemType Directory -Path $toolsDirectory -Force | Out-Null
    Invoke-WebRequest -Uri "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $toolsDirectory -Force
    Remove-Item -LiteralPath $archive -Force
}

Write-Host "Setup complete. Double-click start.bat to launch the app." -ForegroundColor Green
Read-Host "Press Enter to close"
