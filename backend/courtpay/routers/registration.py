"""The registration routes.""

Sending the email code, verifying it, and creating the account.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi import status as http_status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.shared.client_ip import resolve_client_ip
from courtpay.middleware.register_rate_limit import (
    check_resend_code,
    check_resend_code_ip,
    check_send_code,
    check_send_code_ip,
)
from courtpay.models.user import User
from courtpay.routers.auth_dependencies import (
    _issue_token_pair,
)
from courtpay.schemas.auth import (
    AuthResponse,
    EmailDispatchResponse,
    ResendCodeRequest,
    SendCodeRequest,
    VerifyCodeRequest,
)
from courtpay.services.auth.dispatch import CodeDispatchStatus
from courtpay.services.auth.errors import (
    CodeExpiredError,
    CodeInvalidError,
    EmailAlreadyRegisteredError,
    PinRequiredError,
)
from courtpay.services.auth.verification_service import VerificationService

router = APIRouter(tags=["auth"])


def _code_dispatch_response(status: CodeDispatchStatus) -> EmailDispatchResponse:
    """Translate what the service did into the HTTP contract.

    ``email_sent`` must mean "a mail job is queued", never "the request
    completed": otherwise a pre-existing verified account (no code, no
    email) looks identical to a fresh signup and the user waits forever.
    An existing account is a 409 the UI can turn into "sign in instead";
    a broken broker is a 503 the UI can ask the user to retry.
    """
    if status is CodeDispatchStatus.SENT:
        return EmailDispatchResponse(email_sent=True)
    if status is CodeDispatchStatus.ALREADY_REGISTERED:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT, detail="email_taken"
        )
    if status is CodeDispatchStatus.NOTHING_TO_SEND:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT, detail="code_not_requested"
        )
    raise HTTPException(
        status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="email_dispatch_failed",
    )


@router.post(
    "/register/send-code",
    response_model=EmailDispatchResponse,
    status_code=http_status.HTTP_202_ACCEPTED,
)
async def send_register_code(
    data: SendCodeRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Step 1 of two-step registration.

    Generates a 6-digit verification code, stores the hash + 15-minute
    TTL on the (new or refreshed) user row, and dispatches the email
    through ARQ. Always returns 202 — never leaks whether the email is
    already registered.
    """
    # IP first: once the caller is over it, a fresh email allocates nothing.
    if not check_send_code_ip(resolve_client_ip(request)) or not check_send_code(
        data.email
    ):
        raise HTTPException(
            status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
        )
    verification = VerificationService(session)
    # We don't have the real password yet — placeholder hash. ``verify_code``
    # overwrites with the real hash right before claiming.
    status = await verification.send_code(
        email=data.email,
        name=data.name,
        password="pending",  # pragma: allowlist secret
    )
    await session.commit()
    return _code_dispatch_response(status)


@router.post("/register/verify-code", response_model=AuthResponse)
async def verify_register_code(
    data: VerifyCodeRequest,
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Step 2 — atomic code claim + (optional) share-token attach.

    Returns the JWT pair so the frontend can store tokens and route to
    ``/t/new`` (direct signup) or ``/t/<id>/telegram-link`` (share flow).
    """
    verification = VerificationService(session)
    user, join_result = await _claim_register_code(verification, data)

    await _apply_register_profile(session, user, data)

    tokens = _issue_token_pair(user)
    return AuthResponse(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token=tokens["access_token"],
        user_id=user.id,
        name=user.name,
        email=user.email,
        tenant_id=join_result.tenant_id,
        member_id=join_result.member_id,
    )


def _register_code_error_detail(exc: Exception) -> str:
    """HTTP detail discriminator for a failed registration-code claim."""
    if isinstance(exc, CodeInvalidError):
        return "code_invalid"
    if isinstance(exc, CodeExpiredError):
        return "code_expired"
    return "email_taken"


def _share_token_http_error(exc: ValueError) -> HTTPException:
    """Map a share-token failure to its HTTP error."""
    msg = str(exc)
    if msg == "Invalid share token":
        return HTTPException(status_code=http_status.HTTP_401_UNAUTHORIZED, detail=msg)
    return HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail=msg)


async def _claim_register_code(
    verification: VerificationService, data: VerifyCodeRequest
):
    """Claim the verification code, mapping service errors to HTTP errors."""
    try:
        return await verification.verify_code(
            email=data.email,
            code=data.code,
            share_token=data.share_token,
            tenant_id=data.tenant_id,
            pin=data.pin,
            phone=data.phone,
            ghost_token=data.ghost_token,
        )
    except (CodeInvalidError, CodeExpiredError, EmailAlreadyRegisteredError) as exc:
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail=_register_code_error_detail(exc),
        )
    except PinRequiredError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST, detail="pin_required"
        )
    except ValueError as exc:
        raise _share_token_http_error(exc)


def _register_profile_updates(
    data: VerifyCodeRequest, *, requires_password: bool = False
) -> dict[str, object]:
    """Columns to overwrite on the freshly verified user row."""
    from fastapi import HTTPException

    from courtpay.auth.password import hash_password

    update_values: dict[str, object] = {}
    if data.password:
        update_values["password_hash"] = hash_password(data.password)
    elif requires_password:
        # The row has no password yet (a two-step registration that is
        # being confirmed now). Verifying without one would leave an
        # account nobody can sign in to.
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="password_required",
        )
    if data.name:
        update_values["name"] = data.name
    if data.phone:
        update_values["phone"] = data.phone
    return update_values


def _sync_register_profile_fields(
    user: User, data: VerifyCodeRequest, update_values: dict[str, object]
) -> None:
    """Mirror the written columns onto the in-memory user row."""
    if "name" in update_values:
        user.name = data.name
    if "phone" in update_values:
        user.phone = data.phone


async def _apply_register_profile(
    session: AsyncSession, user: User, data: VerifyCodeRequest
) -> None:
    """Real password overwrite.

    ``verify_code`` already nulled the code columns; we now write the real
    hash + the user-supplied name in case it changed between send_code and
    verify.

    The /verify-email re-verify page (already-logged-in user) sends
    ``password=""`` because it never collected the password a second time —
    the row already holds the real hash from the original send_code. Skip
    the overwrite in that case so we don't blank the hash. Same for
    ``name``: an empty string means "no change".
    """
    update_values = _register_profile_updates(
        data, requires_password=user.password_hash is None
    )
    if not update_values:
        return

    # ``synchronize_session=False`` skips the ORM's in-Python
    # session-sync pass — which would otherwise trip on the tz
    # mismatch between the naive ``email_verified_at`` we just
    # wrote in ``verify_code`` and the tz-aware column type.
    await session.execute(
        User.__table__.update()
        .where(User.id == user.id)
        .values(**update_values)
        .execution_options(synchronize_session=False)
    )
    _sync_register_profile_fields(user, data, update_values)


@router.post(
    "/register/resend-code",
    response_model=EmailDispatchResponse,
    status_code=http_status.HTTP_202_ACCEPTED,
)
async def resend_register_code(
    data: ResendCodeRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Refresh code + TTL using the resend bucket (1/min)."""
    if not check_resend_code_ip(resolve_client_ip(request)) or not check_resend_code(
        data.email
    ):
        raise HTTPException(
            status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
        )
    verification = VerificationService(session)
    status = await verification.resend_code(email=data.email)
    await session.commit()
    return _code_dispatch_response(status)
