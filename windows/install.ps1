$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Venv = Join-Path $Root ".venv"
Write-Host "Skydive Mobile Windows Host setup" -ForegroundColor Cyan
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python 3.11+ is required. Install from https://www.python.org/downloads/windows/ and enable Add Python to PATH."
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        $answer = Read-Host "Install FFmpeg using winget now? (y/N)"
        if ($answer -match '^(y|yes)$') {
            winget install --id Gyan.FFmpeg --exact --accept-package-agreements --accept-source-agreements
        } else { throw "Install FFmpeg, reopen PowerShell, then rerun install.ps1." }
    } else { throw "Install FFmpeg and add ffmpeg.exe to PATH, then rerun install.ps1." }
}
py -3.11 -m venv $Venv
& (Join-Path $Venv "Scripts\python.exe") -m pip install --upgrade pip
& (Join-Path $Venv "Scripts\python.exe") -m pip install -r (Join-Path $Root "requirements.txt")
Write-Host "Dependencies installed. Run .\run.ps1 -Ip <PC-LAN-IP>." -ForegroundColor Green
