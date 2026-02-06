import uuid
from datetime import datetime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import (
    String, DateTime, BigInteger, ForeignKey, UniqueConstraint, Integer, Index, Text, Float
)

def _uuid_str():
    return str(uuid.uuid4())

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {"id": self.id, "telegram_id": self.telegram_id, "username": self.username, "first_name": self.first_name, "photo_url": self.photo_url}

class FriendInvite(Base):
    __tablename__ = "friend_invites"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    owner_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    used_by_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @staticmethod
    def create_for_user(owner_user_id: str):
        import secrets
        from datetime import datetime, timezone
        code = secrets.token_urlsafe(8)[:12]
        return FriendInvite(code=code, owner_user_id=owner_user_id, created_at=datetime.now(timezone.utc))

class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (UniqueConstraint("user_id", "friend_id", name="uq_friendship"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    friend_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @staticmethod
    def ensure_mutual(db, a: str, b: str):
        from datetime import datetime, timezone
        def ensure_one(x, y):
            row = db.query(Friendship).filter(Friendship.user_id == x, Friendship.friend_id == y).one_or_none()
            if row is None:
                db.add(Friendship(user_id=x, friend_id=y, created_at=datetime.now(timezone.utc)))
        ensure_one(a, b)
        ensure_one(b, a)

    @staticmethod
    def get_friends(db, user_id: str):
        friend_ids = [r.friend_id for r in db.query(Friendship).filter(Friendship.user_id == user_id).all()]
        if not friend_ids:
            return []
        return db.query(User).filter(User.id.in_(friend_ids)).all()

class Exercise(Base):
    __tablename__ = "exercises"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    owner_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    muscles: Mapped[str | None] = mapped_column(String(200), nullable=True)
    equipment: Mapped[str | None] = mapped_column(String(120), nullable=True)
    youtube_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "muscles": self.muscles, "equipment": self.equipment, "youtube_url": self.youtube_url, "notes": self.notes}

class Program(Base):
    __tablename__ = "programs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    owner_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    is_public: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {"id": self.id, "title": self.title, "is_public": bool(self.is_public)}

class WorkoutTemplate(Base):
    __tablename__ = "workout_templates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    program_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("programs.id"), nullable=True)
    owner_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {"id": self.id, "program_id": self.program_id, "title": self.title}

class TemplateExercise(Base):
    __tablename__ = "template_exercises"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    template_id: Mapped[str] = mapped_column(String(36), ForeignKey("workout_templates.id"), nullable=False)
    exercise_id: Mapped[str] = mapped_column(String(36), ForeignKey("exercises.id"), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    planned_sets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    planned_reps: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rest_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    def to_dict(self):
        return {"id": self.id, "template_id": self.template_id, "exercise_id": self.exercise_id, "order_index": self.order_index, "planned_sets": self.planned_sets, "planned_reps": self.planned_reps, "rest_seconds": self.rest_seconds, "notes": self.notes}

class WorkoutSession(Base):
    __tablename__ = "workout_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    template_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("workout_templates.id"), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        def iso(dt): return dt.isoformat() if dt else None
        return {"id": self.id, "user_id": self.user_id, "template_id": self.template_id, "started_at": iso(self.started_at), "completed_at": iso(self.completed_at)}

class SetEntry(Base):
    __tablename__ = "set_entries"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("workout_sessions.id"), nullable=False)
    exercise_id: Mapped[str] = mapped_column(String(36), ForeignKey("exercises.id"), nullable=False)
    set_no: Mapped[int] = mapped_column(Integer, nullable=False)
    reps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    rpe: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_dict(self):
        return {"id": self.id, "session_id": self.session_id, "exercise_id": self.exercise_id, "set_no": self.set_no, "reps": self.reps, "weight": self.weight, "rpe": self.rpe, "note": self.note}

Index('ix_workout_user_completed', WorkoutSession.user_id, WorkoutSession.completed_at)
Index('ix_set_session_ex', SetEntry.session_id, SetEntry.exercise_id)
Index('ix_ex_owner_name', Exercise.owner_user_id, Exercise.name)
