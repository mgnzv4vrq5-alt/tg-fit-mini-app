## Требования
- Python **3.11.x** (рекомендуется для Windows)

# TG Fit Mini App (FastAPI + SQLite) — MVP

This is a working starter project for a Telegram Mini App:
- Telegram Mini App auth (validates `initData` on server)
- Plan-less workout sessions (start/complete)
- Friends via invite links
- Monthly leaderboard: "who trained how many times this month"

## Quick start (local)

1) Install Python 3.10+.
2) Open the folder `backend/` in VS Code.
3) Create venv and install deps:

### Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### macOS/Linux
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

4) Create `.env`:
- Copy `.env.example` -> `.env`
- Set `BOT_TOKEN` and `SECRET_KEY` (any long random string).

5) Run:
```bash
uvicorn app.main:app --reload
```

6) Open: http://127.0.0.1:8000

> Local mode includes a **DEV login** button (no Telegram) so you can test without Telegram.
> In Telegram Mini App, auth uses `Telegram.WebApp.initData`.

## Files
- `backend/app/main.py` FastAPI app + routes
- `backend/app/telegram_auth.py` validation of Telegram WebApp initData
- `backend/app/db.py` SQLAlchemy engine + session
- `backend/app/models.py` DB models
- `backend/app/static/` Mini App frontend (HTML/JS)

## Deploy (Render)
- Create a Render Web Service from GitHub
- Build command: `pip install -r backend/requirements.txt`
- Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
- Add env vars: `BOT_TOKEN`, `SECRET_KEY`, `DATABASE_URL` (use Render Postgres or keep sqlite for testing)

Then set the Mini App URL in BotFather to your HTTPS domain.


## v2 changes
- Uses signed httpOnly cookie session (no X-Session-User header)
- `fetch` uses `credentials: 'include'`
- Friends stats supports `tz_offset_min` query param (client sends it)

## v3 changes
- Postgres-ready (docker-compose included)
- Alembic migrations included (`backend/alembic/`)
- Leaderboard UI shows cards with avatars
- `/api/me` and `/api/streak`
- Anti-cheat: must keep workout active at least `MIN_SESSION_SECONDS` before completing

### Run migrations
From `backend/`:
```bash
alembic -c alembic.ini upgrade head
```

### Use Postgres locally (optional)
```bash
docker compose up -d
```
Then set in `.env`:
`DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/tgfit`
and run migrations.

## v4 changes
- Exercise library with YouTube links
- Workout templates (plan) + planned sets/reps
- Start session from template + log sets
- Repeat last session
- PR endpoint per exercise

### Migrations
```bash
cd backend
alembic -c alembic.ini upgrade head
```

## v5 changes
- Современный интерфейс с нижним меню (разделы)
- Раздел **ТОП** (топ друзей за месяц)
- Исправлены 500 ошибки Telegram login в браузере (понятное сообщение)


## Windows one-click start
Run `start_windows.bat` from the project root. It will:
- create .venv (Python 3.11)
- ask for BOT_TOKEN and write backend/.env
- install deps
- run migrations
- start the server on http://127.0.0.1:8000
