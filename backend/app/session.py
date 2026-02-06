import os
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

COOKIE_NAME = "tgfit_session"
MAX_AGE_SECONDS = 60 * 60 * 24 * 30  # 30 days

def _serializer() -> URLSafeTimedSerializer:
    secret = os.getenv("SECRET_KEY")
    if not secret:
        raise RuntimeError("SECRET_KEY env var is required")
    return URLSafeTimedSerializer(secret_key=secret, salt="tgfit-session-v1")

def sign_user_id(user_id: str) -> str:
    s = _serializer()
    return s.dumps({"uid": user_id})

def verify_session(token: str) -> str | None:
    s = _serializer()
    try:
        data = s.loads(token, max_age=MAX_AGE_SECONDS)
        uid = data.get("uid")
        return uid
    except (BadSignature, SignatureExpired):
        return None
