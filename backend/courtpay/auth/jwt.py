import logging
import uuid
from datetime import timedelta

import jwt

from courtpay.config import settings
from courtpay.shared.time import now_utc

logger = logging.getLogger(__name__)

# Redis key prefix for revoked-token jti entries. The TTL on each entry is
# the remaining lifetime of the token at the moment of revocation, so the
# set self-cleans and never grows past the configured refresh window.
_REVOKED_KEY_PREFIX = "jwt:revoked:"


def _revoked_key(jti: str) -> str:
    return f"{_REVOKED_KEY_PREFIX}{jti}"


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
        "exp": now_utc() + timedelta(minutes=minutes),
        "iat": now_utc(),
        "jti": str(uuid.uuid4()),
        "type": token_type,
    }
    if extra_payload:
        payload.update(extra_payload)
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


async def _revoke_in_redis(jti: str, ttl_seconds: int) -> None:
    """Best-effort jti denylist write. Redis being down must not break
    authentication, so failures are logged but swallowed — the worst case
    is a revoked refresh-token replayable until its natural exp, which is
    bounded by REFRESH_TOKEN_EXPIRE_MINUTES (30 days)."""
    if ttl_seconds <= 0:
        return
    try:
        from courtpay.services.cache.service import RedisCacheService

        client = RedisCacheService()._get_client()  # noqa: SLF001 — internal but stable
        await client.set(_revoked_key(jti), "1", ex=ttl_seconds)
    except Exception as exc:
        logger.warning("Failed to revoke jti %s in Redis: %s", jti, exc)


async def _is_revoked(jti: str) -> bool:
    try:
        from courtpay.services.cache.service import RedisCacheService

        client = RedisCacheService()._get_client()  # noqa: SLF001
        return await client.exists(_revoked_key(jti)) > 0
    except Exception as exc:
        logger.warning("Redis revocation check failed for jti %s: %s", jti, exc)
        return False  # fail-open: don't lock everyone out on Redis outage


def _decode_refresh_payload(refresh_token: str) -> dict | None:
    """Decode a refresh token; ``None`` when it is malformed/undecodable."""
    try:
        return jwt.decode(
            refresh_token,
            settings.REFRESH_JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except Exception as exc:
        logger.debug("Cannot revoke malformed refresh token: %s", exc)
        return None


def _revocation_remaining_seconds(payload: dict) -> int | None:
    """Remaining lifetime of the token in seconds, or ``None`` when the
    token carries no ``jti`` / ``exp`` or has already expired."""
    jti = payload.get("jti")
    exp_ts = payload.get("exp")
    if not jti or not isinstance(exp_ts, (int, float)):
        return None

    remaining = int(exp_ts - now_utc().timestamp())
    if remaining <= 0:
        return None
    return remaining


def _schedule_revocation(jti: str, remaining: int) -> None:
    """Fire-and-forget the Redis denylist write on the running loop."""
    import asyncio

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_revoke_in_redis(jti, remaining))
    except RuntimeError:
        # No running loop (e.g. unit-test sync context). Skip silently —
        # the caller's test can drive the async path directly if needed.
        pass


def revoke_refresh_token(refresh_token: str) -> None:
    """Synchronous entry-point that schedules async revocation. Safe to call
    from sync code (e.g. inside a FastAPI handler) — uses asyncio.create_task
    on the running loop. Swallows RuntimeError if no loop is running (e.g.
    in tests)."""
    payload = _decode_refresh_payload(refresh_token)
    if payload is None:
        return

    remaining = _revocation_remaining_seconds(payload)
    if remaining is None:
        return

    _schedule_revocation(payload.get("jti"), remaining)


def password_version_from_payload(payload: dict) -> int:
    """Read the ``password_version`` claim from a decoded token payload.

    Tokens minted before the claim existed — or carrying a non-integer
    value — are treated as version ``0``.
    """
    version = payload.get("password_version")
    return version if isinstance(version, int) else 0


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


def ghost_member_id_from_token(token: str | None) -> uuid.UUID | None:
    """The member id a ghost's access token proves, when it is one.

    A ghost access token is minted only after the member's PIN was
    verified at the group's shared link, and it names that member. It is
    the proof a registration carries that the caller is the member the
    portal identified — the proof that lets the new account take over
    that member's row instead of leaving it orphaned.

    Returns ``None`` for anything that is not a ghost token: no token, a
    token that does not verify, a token for a real account, or a token
    without a member in it. A caller must treat ``None`` as "no claim",
    never as an error.
    """
    if not token:
        return None
    try:
        payload = verify_token(token, expected_type="access")
    except Exception:
        return None
    if not payload.get("ghost"):
        return None
    member_id = payload.get("member_id")
    if not member_id:
        return None
    try:
        return uuid.UUID(str(member_id))
    except (ValueError, AttributeError, TypeError):
        return None


async def assert_refresh_not_revoked(payload: dict) -> None:
    """Raises InvalidTokenError if the refresh-token's jti is in the Redis
    denylist. Call this after `verify_token(token, expected_type="refresh")`
    to enforce one-time-use rotation. Access tokens are 15-minute TTL + a
    password-version rotation on password change, so no denylist needed.
    """
    jti = payload.get("jti")
    if not jti:
        return
    if await _is_revoked(jti):
        raise jwt.InvalidTokenError("Refresh token has been revoked")
