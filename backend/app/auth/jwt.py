import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings


def create_token(
    user_id: str,
    minutes: int = settings.JWT_EXPIRE_MINUTES,
    token_type: str = "access",
    extra_payload: dict | None = None,
) -> str:
    secret = (
        settings.REFRESH_JWT_SECRET if token_type == "refresh" else settings.JWT_SECRET
    )
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes),
        "iat": datetime.now(timezone.utc),
        "jti": str(uuid.uuid4()),
        "type": token_type,
    }
    if extra_payload:
        payload.update(extra_payload)
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


def verify_token(token: str, expected_type: str = "access") -> dict:
    secret = (
        settings.REFRESH_JWT_SECRET
        if expected_type == "refresh"
        else settings.JWT_SECRET
    )
    payload = jwt.decode(token, secret, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Invalid token type: expected {expected_type}")
    return payload
