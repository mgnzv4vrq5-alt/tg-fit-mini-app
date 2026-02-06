# start.ps1 (ASCII-only, PowerShell-friendly)
$ErrorActionPreference = "Stop"

Write-Host "=== TG FIT MINI APP START ===" -ForegroundColor Cyan

# Check Python 3.11
try {
    $pyVer = (py -3.11 --version) 2>$null
} catch {
    Write-Host "ERROR: Python 3.11 not found. Install Python 3.11 and try again." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}
Write-Host "OK: $pyVer" -ForegroundColor Green

# Go to project root (folder where this script is located)
$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ROOT

# Create venv if missing
if (!(Test-Path ".venv")) {
    Write-Host "Creating venv..." -ForegroundColor Yellow
    py -3.11 -m venv .venv
}

# Activate venv
Write-Host "Activating venv..." -ForegroundColor Yellow
& ".\.venv\Scripts\Activate.ps1"

# Backend folder
Set-Location "$ROOT\backend"

# Ensure .env exists
if (!(Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}

# Ask BOT_TOKEN if empty
$envText = Get-Content ".env" -Raw
if ($envText -notmatch "BOT_TOKEN=") {
    Add-Content ".env" "`nBOT_TOKEN="
    $envText = Get-Content ".env" -Raw
}

$tokenLine = (Select-String -Path ".env" -Pattern "^BOT_TOKEN=.*" | Select-Object -First 1).Line
if ($null -eq $tokenLine) { $tokenLine = "BOT_TOKEN=" }

if ($tokenLine -eq "BOT_TOKEN=") {
    $token = Read-Host "Paste BOT_TOKEN (press Enter to skip / DEV mode)"
    if ($token -ne "") {
        (Get-Content ".env") -replace "^BOT_TOKEN=.*", ("BOT_TOKEN=" + $token) | Set-Content ".env"
    }
}

# Install deps
Write-Host "Installing dependencies..." -ForegroundColor Yellow
python -m pip install --upgrade pip
pip install -r requirements.txt

# Fix alembic.ini to sqlite (local)
Write-Host "Configuring alembic.ini..." -ForegroundColor Yellow
(Get-Content "alembic.ini") -replace "^sqlalchemy\.url\s*=.*", "sqlalchemy.url = sqlite:///./app.db" | Set-Content "alembic.ini"

# Migrations
Write-Host "Running migrations..." -ForegroundColor Yellow
python -m alembic -c alembic.ini upgrade head

# Run server
Write-Host ""
Write-Host "SERVER: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "Stop: Ctrl + C" -ForegroundColor DarkGray
Write-Host ""

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
