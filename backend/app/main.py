from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime, timezone, timedelta
import os

from .db import get_db, init_db
from .models import User, FriendInvite, Friendship, WorkoutSession, Exercise, Program, WorkoutTemplate, TemplateExercise, SetEntry
from .telegram_auth import validate_init_data, parse_init_data, create_dev_user
from .session import COOKIE_NAME, sign_user_id, verify_session

app = FastAPI(title="TG Fit Mini App", version="0.2.0")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_env(name: str, default: str | None = None) -> str:
    val = os.getenv(name, default)
    if val is None:
        raise RuntimeError(f"Missing env var: {name}")
    return val


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


def current_user(request: Request, db: Session) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    uid = verify_session(token)
    if not uid:
        raise HTTPException(status_code=401, detail="Session expired/invalid")
    user = db.query(User).filter(User.id == uid).one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user


class TelegramAuthIn(BaseModel):
    initData: str


class DevLoginIn(BaseModel):
    username: str | None = "dev"
    first_name: str | None = "Dev"
    telegram_id: int | None = 999000
    photo_url: str | None = None



@app.post("/api/auth/telegram")
def auth_telegram(payload: TelegramAuthIn, request: Request, db: Session = Depends(get_db)):
    """
    Validates Telegram Mini App initData and creates/loads a user.
    Sets signed httpOnly cookie session.
    """
    if not payload.initData or not payload.initData.strip():
        # When opened in a regular browser there is no Telegram initData.
        raise HTTPException(
            status_code=400,
            detail="No Telegram initData. Open the app inside Telegram or use DEV login for local testing.",
        )

    bot_token = get_env("BOT_TOKEN")
    try:
        validate_init_data(payload.initData, bot_token, max_age_seconds=60 * 10)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Telegram initData invalid: {e}")

    data = parse_init_data(payload.initData)
    tg_user = data.get("user") or {}
    telegram_id = int(tg_user.get("id")) if tg_user.get("id") else None

    if telegram_id is None:
        raise HTTPException(status_code=400, detail="Telegram user payload missing id")

    username = tg_user.get("username")
    first_name = tg_user.get("first_name")
    photo_url = tg_user.get("photo_url")

    now = datetime.now(timezone.utc)
    user = db.query(User).filter(User.telegram_id == telegram_id).one_or_none()
    if user is None:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            photo_url=photo_url,
            created_at=now,
            last_login_at=now,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.username = username
        user.first_name = first_name
        user.photo_url = photo_url
        user.last_login_at = now
        db.add(user)
        db.commit()

    set_session_cookie(request, user.id)
    return {"ok": True, "user": user.to_dict()}

@app.post("/api/auth/dev")
def auth_dev(payload: DevLoginIn, request: Request, db: Session = Depends(get_db)):
    """
    DEV ONLY: creates a fake user locally without Telegram.
    Sets cookie session too.
    """
    user = create_dev_user(db, payload.name or "Dev User")
    session_token = sign_user_id(user.id)
    secure = request.url.scheme == "https"
    from fastapi.responses import JSONResponse
    r = JSONResponse({"ok": True, "user": user.to_dict()})
    r.set_cookie(
        key=COOKIE_NAME,
        value=session_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
        path="/",
    )
    return r



@app.get("/api/me")
def me(request: Request, db: Session = Depends(get_db)):
    u = current_user(request, db)
    return {"ok": True, "user": u.to_dict()}


@app.get("/api/streak")
def streak(request: Request, db: Session = Depends(get_db)):
    """
    Current streak in days (UTC date based): consecutive days with >=1 completed workout.
    """
    me = current_user(request, db)
    rows = (
        db.query(WorkoutSession.completed_at)
        .filter(WorkoutSession.user_id == me.id, WorkoutSession.completed_at.is_not(None))
        .order_by(WorkoutSession.completed_at.desc())
        .all()
    )
    days = [dt.date() for (dt,) in rows if dt]
    if not days:
        return {"ok": True, "streak_days": 0}
    uniq = sorted(set(days), reverse=True)
    streak_days = 1
    for i in range(len(uniq) - 1):
        if (uniq[i] - uniq[i+1]).days == 1:
            streak_days += 1
        else:
            break
    return {"ok": True, "streak_days": streak_days}


@app.post("/api/auth/logout")
def logout(request: Request):
    from fastapi.responses import JSONResponse
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE_NAME, path="/")
    return r


class InviteOut(BaseModel):
    invite_code: str
    invite_url: str


@app.post("/api/friends/invite", response_model=InviteOut)
def create_invite(request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    inv = FriendInvite.create_for_user(me.id)
    db.add(inv)
    db.commit()
    app_base_url = os.getenv("APP_BASE_URL", "").rstrip("/")
    invite_url = f"{app_base_url}/?invite={inv.code}" if app_base_url else f"/?invite={inv.code}"
    return InviteOut(invite_code=inv.code, invite_url=invite_url)


class AcceptInviteIn(BaseModel):
    invite_code: str


@app.post("/api/friends/accept")
def accept_invite(payload: AcceptInviteIn, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    inv = db.query(FriendInvite).filter(FriendInvite.code == payload.invite_code).one_or_none()
    if inv is None:
        raise HTTPException(status_code=404, detail="Invite not found")
    if inv.owner_user_id == me.id:
        raise HTTPException(status_code=400, detail="Can't accept your own invite")

    Friendship.ensure_mutual(db, me.id, inv.owner_user_id)
    inv.used_by_user_id = me.id
    inv.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}


@app.get("/api/friends/list")
def friends_list(request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    friends = Friendship.get_friends(db, me.id)
    return {"ok": True, "friends": [u.to_dict() for u in friends]}




# ---- Exercises / Templates (MVP) ----

class ExerciseIn(BaseModel):
    name: str
    muscles: str | None = None
    equipment: str | None = None
    youtube_url: str | None = None
    notes: str | None = None

@app.get("/api/exercises")
def list_exercises(request: Request, q: str | None = None, db: Session = Depends(get_db)):
    me = current_user(request, db)
    query = db.query(Exercise).filter(Exercise.owner_user_id == me.id)
    if q:
        query = query.filter(Exercise.name.ilike(f"%{q}%"))
    rows = query.order_by(Exercise.name.asc()).limit(200).all()
    return {"ok": True, "exercises": [e.to_dict() for e in rows]}

@app.post("/api/exercises")
def create_exercise(payload: ExerciseIn, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    now = datetime.now(timezone.utc)
    ex = Exercise(owner_user_id=me.id, name=payload.name.strip(), muscles=payload.muscles, equipment=payload.equipment,
                  youtube_url=payload.youtube_url, notes=payload.notes, created_at=now)
    db.add(ex); db.commit(); db.refresh(ex)
    return {"ok": True, "exercise": ex.to_dict()}

class TemplateCreateIn(BaseModel):
    title: str
    program_title: str | None = None
    is_public: bool | None = False

@app.post("/api/templates")
def create_template(payload: TemplateCreateIn, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    now = datetime.now(timezone.utc)
    program_id = None
    if payload.program_title:
        p = Program(owner_user_id=me.id, title=payload.program_title.strip(), is_public=1 if payload.is_public else 0, created_at=now)
        db.add(p); db.commit(); db.refresh(p)
        program_id = p.id
    t = WorkoutTemplate(owner_user_id=me.id, program_id=program_id, title=payload.title.strip(), created_at=now)
    db.add(t); db.commit(); db.refresh(t)
    return {"ok": True, "template": t.to_dict()}

@app.get("/api/templates")
def list_templates(request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    rows = db.query(WorkoutTemplate).filter(WorkoutTemplate.owner_user_id == me.id).order_by(WorkoutTemplate.created_at.desc()).all()
    return {"ok": True, "templates": [t.to_dict() for t in rows]}

class TemplateExerciseIn(BaseModel):
    exercise_id: str
    order_index: int | None = 0
    planned_sets: int | None = None
    planned_reps: str | None = None
    rest_seconds: int | None = None
    notes: str | None = None

@app.post("/api/templates/{template_id}/exercises")
def add_template_ex(payload: TemplateExerciseIn, template_id: str, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    t = db.query(WorkoutTemplate).filter(WorkoutTemplate.id == template_id, WorkoutTemplate.owner_user_id == me.id).one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Template not found")
    ex = db.query(Exercise).filter(Exercise.id == payload.exercise_id, Exercise.owner_user_id == me.id).one_or_none()
    if not ex:
        raise HTTPException(status_code=404, detail="Exercise not found")
    te = TemplateExercise(template_id=template_id, exercise_id=payload.exercise_id, order_index=payload.order_index or 0,
                          planned_sets=payload.planned_sets, planned_reps=payload.planned_reps,
                          rest_seconds=payload.rest_seconds, notes=payload.notes)
    db.add(te); db.commit(); db.refresh(te)
    return {"ok": True, "template_exercise": te.to_dict()}

@app.get("/api/templates/{template_id}")
def get_template(template_id: str, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    t = db.query(WorkoutTemplate).filter(WorkoutTemplate.id == template_id, WorkoutTemplate.owner_user_id == me.id).one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Template not found")
    items = (db.query(TemplateExercise, Exercise)
             .join(Exercise, Exercise.id == TemplateExercise.exercise_id)
             .filter(TemplateExercise.template_id == template_id)
             .order_by(TemplateExercise.order_index.asc())
             .all())
    out = []
    for te, ex in items:
        d = te.to_dict(); d["exercise"] = ex.to_dict(); out.append(d)
    return {"ok": True, "template": t.to_dict(), "items": out}

class StartFromTemplateIn(BaseModel):
    template_id: str

@app.post("/api/sessions/start_from_template")
def start_from_template(payload: StartFromTemplateIn, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    t = db.query(WorkoutTemplate).filter(WorkoutTemplate.id == payload.template_id, WorkoutTemplate.owner_user_id == me.id).one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Template not found")
    ws = WorkoutSession(user_id=me.id, template_id=t.id, started_at=datetime.now(timezone.utc), completed_at=None)
    db.add(ws); db.commit(); db.refresh(ws)
    return {"ok": True, "session": ws.to_dict()}

class SetEntryIn(BaseModel):
    session_id: str
    exercise_id: str
    set_no: int
    reps: int | None = None
    weight: float | None = None
    rpe: float | None = None
    note: str | None = None

@app.post("/api/sets")
def add_set(payload: SetEntryIn, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    ws = db.query(WorkoutSession).filter(WorkoutSession.id == payload.session_id, WorkoutSession.user_id == me.id).one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail="Session not found")
    ex = db.query(Exercise).filter(Exercise.id == payload.exercise_id, Exercise.owner_user_id == me.id).one_or_none()
    if not ex:
        raise HTTPException(status_code=404, detail="Exercise not found")
    row = SetEntry(session_id=ws.id, exercise_id=ex.id, set_no=int(payload.set_no),
                   reps=payload.reps, weight=payload.weight, rpe=payload.rpe, note=payload.note,
                   created_at=datetime.now(timezone.utc))
    db.add(row); db.commit(); db.refresh(row)
    return {"ok": True, "set": row.to_dict()}

@app.get("/api/exercises/{exercise_id}/pr")
def exercise_pr(exercise_id: str, request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    ex = db.query(Exercise).filter(Exercise.id == exercise_id, Exercise.owner_user_id == me.id).one_or_none()
    if not ex:
        raise HTTPException(status_code=404, detail="Exercise not found")
    from sqlalchemy import func
    q = (db.query(func.max(SetEntry.weight).label("max_weight"),
                  func.max(SetEntry.weight * SetEntry.reps).label("max_tonnage_set"))
         .join(WorkoutSession, WorkoutSession.id == SetEntry.session_id)
         .filter(SetEntry.exercise_id == exercise_id,
                 WorkoutSession.user_id == me.id,
                 WorkoutSession.completed_at.is_not(None),
                 SetEntry.weight.is_not(None),
                 SetEntry.reps.is_not(None))
         .one())
    return {"ok": True, "exercise": ex.to_dict(), "pr": {"max_weight": q.max_weight, "max_tonnage_set": q.max_tonnage_set}}

@app.post("/api/sessions/repeat_last")
def repeat_last(request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    last = (db.query(WorkoutSession)
            .filter(WorkoutSession.user_id == me.id, WorkoutSession.completed_at.is_not(None))
            .order_by(WorkoutSession.completed_at.desc())
            .first())
    ws = WorkoutSession(user_id=me.id, template_id=(last.template_id if last else None),
                        started_at=datetime.now(timezone.utc), completed_at=None)
    db.add(ws); db.commit(); db.refresh(ws)
    return {"ok": True, "session": ws.to_dict(), "repeated_from": (last.id if last else None)}

@app.post("/api/workouts/start")
def start_workout(request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    ws = WorkoutSession(user_id=me.id, started_at=datetime.now(timezone.utc), completed_at=None)
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return {"ok": True, "session": ws.to_dict()}


@app.post("/api/workouts/complete")
def complete_workout(request: Request, db: Session = Depends(get_db)):
    me = current_user(request, db)
    min_seconds = int(os.getenv('MIN_SESSION_SECONDS', '120'))
    ws = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == me.id, WorkoutSession.completed_at.is_(None))
        .order_by(WorkoutSession.started_at.desc())
        .first()
    )
    if ws is None:
        raise HTTPException(status_code=400, detail="No active session")
    now = datetime.now(timezone.utc)
    min_seconds = int(os.getenv('MIN_SESSION_SECONDS', '120'))
    if ws.started_at and (now - ws.started_at).total_seconds() < min_seconds:
        raise HTTPException(status_code=400, detail=f"Workout too short. Wait at least {min_seconds} seconds")
    ws.completed_at = now
    db.commit()
    db.refresh(ws)
    return {"ok": True, "session": ws.to_dict()}


@app.get("/api/friends/stats")
def friends_stats(
    request: Request,
    month: str | None = None,
    tz_offset_min: int | None = None,
    db: Session = Depends(get_db),
):
    """
    Monthly leaderboard for user + friends.
    Month boundaries are computed in a fixed offset timezone if tz_offset_min is provided
    (client can send its current offset, e.g. -60 for Europe/Amsterdam winter).
    """
    me = current_user(request, db)

    tz = timezone.utc
    if tz_offset_min is not None:
        # offset minutes from UTC, like JS Date().getTimezoneOffset() returns minutes *behind* UTC (positive in Europe)
        # We expect tz_offset_min in "minutes ahead of UTC" style? We'll accept JS style by converting:
        # JS offset = minutes to add to local to get UTC. So local tz = -offset.
        local_offset = -int(tz_offset_min)
        tz = timezone(timedelta(minutes=local_offset))

    # Determine month start in chosen tz
    if month:
        try:
            y, m = month.split("-")
            y = int(y); m = int(m)
            start_local = datetime(y, m, 1, 0, 0, 0, tzinfo=tz)
        except Exception:
            raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    else:
        now_local = datetime.now(tz)
        start_local = datetime(now_local.year, now_local.month, 1, 0, 0, 0, tzinfo=tz)

    # month end in same tz
    if start_local.month == 12:
        end_local = datetime(start_local.year + 1, 1, 1, 0, 0, 0, tzinfo=tz)
    else:
        end_local = datetime(start_local.year, start_local.month + 1, 1, 0, 0, 0, tzinfo=tz)

    # Convert to UTC for DB filtering (DB stores UTC timestamps)
    start_utc = start_local.astimezone(timezone.utc)
    end_utc = end_local.astimezone(timezone.utc)

    friend_users = Friendship.get_friends(db, me.id)
    user_ids = [me.id] + [u.id for u in friend_users]

    from sqlalchemy import func
    rows = (
        db.query(WorkoutSession.user_id, func.count(WorkoutSession.id))
        .filter(
            WorkoutSession.user_id.in_(user_ids),
            WorkoutSession.completed_at.is_not(None),
            WorkoutSession.completed_at >= start_utc,
            WorkoutSession.completed_at < end_utc,
        )
        .group_by(WorkoutSession.user_id)
        .all()
    )
    counts = {uid: int(cnt) for uid, cnt in rows}

    all_users = [me] + friend_users
    leaderboard = [{"user": u.to_dict(), "workouts": counts.get(u.id, 0)} for u in all_users]
    leaderboard.sort(key=lambda x: x["workouts"], reverse=True)

    return {
        "ok": True,
        "month": start_local.strftime("%Y-%m"),
        "tz_offset_min": tz_offset_min,
        "leaderboard": leaderboard,
    }

@app.get("/api/friends/top")
def friends_top(request: Request, month: str | None = None, tz_offset_min: int | None = None, limit: int = 10, db: Session = Depends(get_db)):
    """
    Convenience endpoint: returns top friends (and me) for the month.
    """
    res = friends_stats(request=request, month=month, tz_offset_min=tz_offset_min, db=db)
    lb = res.get("leaderboard") or []
    # add rank
    out = []
    for i, row in enumerate(lb[: max(1, int(limit))], start=1):
        out.append({"rank": i, **row})
    return {"ok": True, "month": res.get("month"), "leaderboard": out}
