"""The auth dependencies and helpers the auth routes share.

The auth routes are split by concern (``registration``, ``password``,
``profile``, ``oauth``), and several of them need the same FastAPI
dependencies and the same token helper. Those live here so the concern
modules can import them without importing ``auth.py`` — which imports
them.

Leaf module: nothing here imports a route module.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import create_token
from courtpay.config import settings
from courtpay.database import get_db
from courtpay.models.user import User
from courtpay.services.auth.errors import PinRequiredError
from courtpay.services.auth.service import AuthService
from courtpay.services.auth.verification_service import VerificationService
from courtpay.shared.repository import SQLAlchemyRepository

security = HTTPBearer()


async def get_auth_repository(
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> SQLAlchemyRepository:
    return SQLAlchemyRepository(User, session)


async def get_auth_service(
    repository: Annotated[SQLAlchemyRepository, Depends(get_auth_repository)],
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> AuthService:
    return AuthService(repository, session)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    try:
        return await service.get_current_user(credentials.credentials)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )


def _issue_token_pair(user: User) -> dict[str, str]:
    """Mint a fresh access + refresh pair for the user row."""
    extra = {"password_version": user.password_version}
    return {
        "access_token": create_token(
            str(user.id), token_type="access", extra_payload=extra
        ),
        "refresh_token": create_token(
            str(user.id),
            minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
            token_type="refresh",
            extra_payload=extra,
        ),
    }


async def _complete_oauth_with_session(
    session: AsyncSession,
    *,
    claims: dict,
    share_token: str | None,
    tenant_id_str: str | None,
    pin: str | None,
):
    verification = VerificationService(session)
    tenant_uuid = uuid.UUID(tenant_id_str) if tenant_id_str else None
    return await verification.register_or_login_oauth(
        provider="google",
        subject=str(claims["sub"]),
        email=str(claims["email"]),
        name=str(claims.get("name") or claims["email"]),
        share_token=share_token,
        tenant_id=tenant_uuid,
        pin=pin,
    )


async def _finish_oauth_sign_in(
    session: AsyncSession,
    *,
    claims: dict,
    share_token: str | None,
    tenant_id_str: str | None,
    pin: str | None,
):
    """Complete the OAuth sign-in, mapping join errors to HTTP errors."""
    try:
        return await _complete_oauth_with_session(
            session,
            claims=claims,
            share_token=share_token,
            tenant_id_str=tenant_id_str,
            pin=pin,
        )
    except PinRequiredError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="pin_required"
        )
    except ValueError as exc:
        msg = str(exc)
        if msg == "Invalid share token":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
