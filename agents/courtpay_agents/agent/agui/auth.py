"""Authentication helpers for AGUI requests."""

import uuid
from typing import Optional

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dataclasses import dataclass

from courtpay_agents.config import settings

logger = __import__('logging').getLogger(__name__)

# Security scheme for Bearer tokens
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthUser:
    """Authenticated user information for AGUI requests."""

    user_id: str
    phone: str
    full_name: str = ""
    role: str = "user"
    is_authenticated: bool = True
    access_token: Optional[str] = None  # JWT access token for API calls

    @property
    def dict(self):
        return {
            "user_id": self.user_id,
            "phone": self.phone,
            "full_name": self.full_name,
            "role": self.role,
            "is_authenticated": self.is_authenticated,
        }


async def get_token_from_request(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[str]:
    """
    Extract JWT token from request.
    Checks Authorization header and various cookies.
    """
    # First check Authorization header
    if credentials and credentials.credentials:
        logger.debug("Found token in Authorization header")
        return credentials.credentials

    # Check for various token cookies
    token_cookies = [
        "session-token",
        "access_token"
    ]

    for cookie_name in token_cookies:
        token = request.cookies.get(cookie_name)
        if token:
            logger.debug(f"Found token in cookie: {cookie_name}")
            return token

    logger.debug("No authentication token found in request")
    return None


def _decode_agui_token(token: str) -> Optional[tuple[dict, str]]:
    """Decode the JWT and return (payload, user id), or None when invalid."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        logger.debug("Invalid AGUI token")
        return None

    user_id = payload.get("sub")
    if not user_id:
        logger.debug("AGUI token missing sub claim")
        return None

    try:
        parsed_user_id = str(uuid.UUID(str(user_id)))
    except ValueError:
        logger.debug("AGUI token sub is not a valid UUID")
        return None

    return payload, parsed_user_id


def _build_auth_user(payload: dict, parsed_user_id: str, token: str) -> AuthUser:
    """Build the authenticated user from the token payload."""
    return AuthUser(
        user_id=parsed_user_id,
        phone=str(payload.get("phone") or ""),
        full_name=str(payload.get("name") or payload.get("full_name") or ""),
        role=str(payload.get("role") or "user"),
        access_token=token,
    )


async def get_current_user(
    request: Request, token: Optional[str] = Depends(get_token_from_request)
) -> Optional[AuthUser]:
    """Validate the JWT and expose the user identity plus raw token."""
    if not token:
        logger.debug("No token provided")
        return None

    decoded = _decode_agui_token(token)
    if decoded is None:
        return None

    payload, parsed_user_id = decoded
    return _build_auth_user(payload, parsed_user_id, token)


async def require_auth(
    user: Optional[AuthUser] = Depends(get_current_user),
) -> AuthUser:
    """Require a valid AGUI token."""
    if not user:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
