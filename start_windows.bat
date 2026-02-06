@echo off
setlocal ENABLEDELAYEDEXPANSION

REM TG Fit Mini App - one-click start (Windows)
REM Requirements: Python 3.11 installed (py -3.11 available)

cd /d "%~dp0"

REM 1) Create venv if missing
if not exist ".venv\Scripts\python.exe" (
  echo [1/6] Creating virtualenv (.venv) with Python 3.11...
  py -3.11 -m venv .venv
  if errorlevel 1 (
    echo ERROR: Could not create venv. Make sure Python 3.11 is installed and "py -3.11" works.
    pause
    exit /b 1
  )
)

REM 2) Activate venv
call ".venv\Scripts\activate.bat"

REM 3) Ensure backend/.env exists and BOT_TOKEN is set
set ENV_FILE=backend\.env
if not exist "%ENV_FILE%" (
  echo [2/6] Creating backend\.env from .env.example...
  copy /y "backend\.env.example" "%ENV_FILE%" >nul
)

echo.
echo --- BOT TOKEN SETUP ---
echo If you already set BOT_TOKEN in backend\.env, just press Enter.
set /p BOT_TOKEN=Paste your Telegram BOT_TOKEN (or press Enter to keep current): 

if not "%BOT_TOKEN%"=="" (
  echo Updating BOT_TOKEN in backend\.env ...
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$p='%ENV_FILE%'; $t='%BOT_TOKEN%'; $c=Get-Content $p -Raw; " ^
    "$c = [regex]::Replace($c, '(?m)^BOT_TOKEN=.*$', 'BOT_TOKEN='+$t); " ^
    "if($c -notmatch '(?m)^BOT_TOKEN='){ $c = \"BOT_TOKEN=$t`r`n\" + $c }; " ^
    "Set-Content -Path $p -Value $c -Encoding UTF8"
)

REM 4) Install dependencies
echo [3/6] Installing dependencies...
pip install --upgrade pip >nul
pip install -r backend\requirements.txt
if errorlevel 1 (
  echo ERROR: pip install failed. See output above.
  pause
  exit /b 1
)

REM 5) Fix alembic.ini for local sqlite (if needed)
echo [4/6] Ensuring alembic.ini uses sqlite for local dev...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$p='backend\alembic.ini'; $c=Get-Content $p -Raw; " ^
  "$c = $c -replace 'sqlalchemy\.url\s*=\s*%\(DATABASE_URL\)s','sqlalchemy.url = sqlite:///./app.db'; " ^
  "Set-Content -Path $p -Value $c -Encoding UTF8"

REM 6) Run migrations and start server
echo [5/6] Running database migrations...
cd backend
python -m alembic -c alembic.ini upgrade head
if errorlevel 1 (
  echo ERROR: Alembic migration failed.
  pause
  exit /b 1
)

echo [6/6] Starting server...
echo Open: http://127.0.0.1:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
