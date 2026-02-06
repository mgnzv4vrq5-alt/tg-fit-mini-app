"""
Telegram Mini App initData validation.

References:
- Telegram Web Apps: validate initData on server (HMAC-SHA256)
- Do NOT trust initDataUnsafe.
"""
from __future__ import annotations
import hmac
import hashlib
from urllib.parse import parse_qsl
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from .models import User


def _hmac_sha256(key: bytes, msg: bytes) -> bytes:
    return hmac.new(key, msg, hashlib.sha256).digest()


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int = 600) -> None:
    """
    Raises ValueError if invalid.
    """
    if not init_data:
        raise ValueError("Empty initData")

    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.get("hash")
    if not received_hash:
        raise ValueError("Missing hash")

    # Remove hash from data-check-string
    pairs_no_hash = {k: v for k, v in pairs.items() if k != "hash"}

    # data-check-string: key=value lines sorted by key
    data_check_string = "\n".join(f"{k}={pairs_no_hash[k]}" for k in sorted(pairs_no_hash.keys()))
    data_check_bytes = data_check_string.encode("utf-8")

    # secret key = HMAC_SHA256("WebAppData", bot_token)
    secret_key = _hmac_sha256(b"WebAppData", bot_token.encode("utf-8"))
    calculated_hash = hmac.new(secret_key, data_check_bytes, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Bad hash (initData signature invalid)")

    # Freshness check (auth_date is Unix time)
    auth_date = pairs_no_hash.get("auth_date")
    if auth_date:
        try:
            ts = int(auth_date)
            now = int(datetime.now(timezone.utc).timestamp())
            if abs(now - ts) > max_age_seconds:
                raise ValueError("initData too old")
        except ValueError:
            raise
        except Exception:
            raise ValueError("Bad auth_date")


def parse_init_data(init_data: str) -> dict:
    """
    Returns dict with parsed fields; `user` field is JSON string, so we decode it.
    """
    from urllib.parse import parse_qsl
    import json
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    out = dict(pairs)
    if "user" in out:
        try:
            out["user"] = json.loads(out["user"])
        except Exception:
            pass
    return out


def create_dev_user(db: Session, name: str) -> User:
    """
    Creates a local dev user (telegram_id is None).
    """
    from datetime import datetime, timezone
    u = User(
        telegram_id=None,
        username=None,
        first_name=name,
        photo_url=None,
        created_at=datetime.now(timezone.utc),
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u
