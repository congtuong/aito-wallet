"""The Google OAuth routes.""

Starting the OAuth flow and handling its callback.
"""

from __future__ import annotations

import base64
import json
import secrets
import uuid
from typing import Annotated
from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from courtpay.config import settings
from courtpay.database import get_db
from courtpay.models.user import User
from courtpay.services.auth.oauth_client import (
    GoogleOAuthClient,
    OAuthExchangeError,
    OAuthNotConfiguredError,
)
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay.routers.auth_dependencies import (
    _finish_oauth_sign_in,
    _issue_token_pair,
)


router = APIRouter(tags=["auth"])


def _set_oauth_state_cookie(response: RedirectResponse, payload: dict) -> None:
    """Encode payload as URL-safe base64 JSON and set as Lax cookie."""
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    response.set_cookie(
        key="oauth_state",
        value=token,
        max_age=600,  # 10-minute TTL — covers the slowest consent click
        httponly=False,  # frontend reads back via the /oauth-callback page
        samesite="lax",
        path="/",
    )


def _read_oauth_state_cookie(value: str | None) -> dict | None:
    if not value:
        return None
    try:
        padded = value + "=" * (-len(value) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
        parsed = json.loads(decoded.decode("utf-8"))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _build_oauth_callback_redirect(
    *,
    user: User,
    member_id: uuid.UUID | None,
    tenant_id: uuid.UUID | None,
) -> RedirectResponse:
    """302 to the frontend ``/oauth-callback`` page with user context."""
    params = {
        "user_id": str(user.id),
        "name": user.name,
        "email": user.email,
    }
    if tenant_id is not None:
        params["tenant_id"] = str(tenant_id)
    if member_id is not None:
        params["member_id"] = str(member_id)
    target = f"{settings.FRONTEND_URL}/oauth-callback?{_urlencode(params)}"
    response = RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)
    response.delete_cookie("oauth_state", path="/")
    return response


def _urlencode(params: dict) -> str:
    """Tiny URL-encoder for ASCII-only keys/values (uuid, name, email)."""
    from urllib.parse import urlencode as _urlencode

    return _urlencode({k: v for k, v in params.items() if v is not None})


@router.get("/google/login")
async def google_login(
    share_token: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
    pin: str | None = Query(default=None),
):
    """Mint a CSRF state, persist the share context, redirect to Google."""
    client = GoogleOAuthClient()
    if not client.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="oauth_not_configured",
        )
    state = secrets.token_urlsafe(32)
    location = client.authorize_url(state=state)
    response = RedirectResponse(url=location, status_code=status.HTTP_302_FOUND)
    _set_oauth_state_cookie(
        response,
        {
            "state": state,
            "share_token": share_token,
            "tenant_id": tenant_id,
            "pin": pin,
        },
    )
    return response


@router.get("/google/callback")
async def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    oauth_state: Annotated[str | None, Cookie(alias="oauth_state")] = None,
    session: AsyncSession = Depends(get_db, scope="function"),
):
    """Validate state, mint JWT pair, redirect to ``/oauth-callback``."""
    payload = _validate_oauth_callback_state(
        code=code, state=state, oauth_state=oauth_state
    )

    share_token = payload.get("share_token") or None
    tenant_id_str = payload.get("tenant_id") or None
    pin = payload.get("pin") or None

    claims = await _exchange_oauth_code(code)

    user, join_result = await _finish_oauth_sign_in(
        session,
        claims=claims,
        share_token=share_token,
        tenant_id_str=tenant_id_str,
        pin=pin,
    )

    tokens = _issue_token_pair(user)
    response = _build_oauth_callback_redirect(
        user=user,
        member_id=join_result.member_id,
        tenant_id=join_result.tenant_id,
    )
    # These cookies exist only to hand the pair to /oauth-callback, which reads
    # them and clears them. They are not HttpOnly because that page needs them,
    # so they must be short-lived and TLS-only: a long-lived bearer token in
    # ``document.cookie`` is readable by any script on the origin.
    handoff_max_age = 120
    secure = settings.FRONTEND_URL.startswith("https://")
    for key, value in (
        ("token", tokens["access_token"]),
        ("refresh_token", tokens["refresh_token"]),
    ):
        response.set_cookie(
            key=key,
            value=value,
            max_age=handoff_max_age,
            httponly=False,
            secure=secure,
            samesite="lax",
            path="/",
        )
    return response


def _assert_oauth_state_matches(payload: dict, state: str | None) -> None:
    """Check the CSRF state claim against the callback's ``state`` query."""
    expected_state = payload.get("state")
    if not isinstance(expected_state, str) or expected_state != (state or ""):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="oauth_state_invalid"
        )


def _validate_oauth_callback_state(
    *, code: str | None, state: str | None, oauth_state: str | None
) -> dict:
    """Validate the callback code + CSRF state cookie; return the payload."""
    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="oauth_code_missing"
        )
    payload = _read_oauth_state_cookie(oauth_state)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="oauth_state_missing"
        )
    _assert_oauth_state_matches(payload, state)
    return payload


async def _exchange_oauth_code(code: str) -> dict:
    """Exchange the Google authorization code for provider claims."""
    client = GoogleOAuthClient()
    try:
        return await client.exchange_code(code=code)
    except OAuthNotConfiguredError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="oauth_not_configured",
        )
    except OAuthExchangeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="oauth_exchange_failed",
        ) from exc
