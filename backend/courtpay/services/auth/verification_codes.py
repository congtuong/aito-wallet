"""The email verification codes."""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from courtpay.auth.jwt import ghost_member_id_from_token
from courtpay.config import settings
from courtpay.models.user import User
from courtpay.services.auth.dispatch import CodeDispatchStatus
from courtpay.services.auth.email_lookup import find_user_by_email
from courtpay.services.auth.errors import CodeInvalidError, EmailAlreadyRegisteredError
from courtpay.shared.time import now_utc
from courtpay.utils.email import normalize_email

logger = logging.getLogger(__name__)

CODE_LOG_MARKER = "email-verification-code"

VERIFICATION_CODE_TTL_MINUTES = 15


def _log_code(to_email: str, code: str) -> None:
    """Write the verification code to the log when explicitly enabled.

    A local run has no real mailbox to read, so the code goes to stdout
    where an automated run can pick it up. Off by default: enabling it
    anywhere else would leak live codes into log storage.
    """
    if not settings.EMAIL_LOG_CODES:
        return
    logger.info("%s email=%s code=%s", CODE_LOG_MARKER, to_email, code)


def _now() -> datetime:
    """Legacy alias — delegates to :func:`app.shared.time.now_utc`.
    Kept so existing call sites keep their meaning (tz-aware UTC)."""
    return now_utc()


def _hash_code(code: str) -> str:
    """SHA-256 hex digest. Mirrors the existing reset-token scheme."""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RegisterJoinResult:
    """Outcome of an atomic register+join. ``member_id`` + ``tenant_id``
    are populated only when ``verify_code`` ran with share context."""

    member_id: uuid.UUID | None
    tenant_id: uuid.UUID | None


class VerificationCodesMixin:
    """The email verification codes."""

    def _generate_code(self) -> str:
        # 0..999999 inclusive; zero-pad to 6 chars. 1M code space.
        return f"{secrets.randbelow(1_000_000):06d}"

    async def _user_by_email(self, email: str) -> User | None:
        return await find_user_by_email(self._db, email)

    async def _send_email(
        self,
        *,
        to_email: str,
        name: str,
        code: str,
    ) -> bool:
        """Dispatch the verification email to ARQ.

        SMTP is slow and a transient mail failure must never roll back the
        user-row write that the verify step depends on, so we enqueue
        the send through the same ``ArqQueue`` as notification dispatch.
        ARQ failures do not roll back the in-DB code — it is still valid,
        so ``resend_code`` can retry. The caller is told whether the job
        actually reached the broker, because "email sent" must not be
        reported when nothing was queued."""
        try:
            from courtpay.tasks.queue import ArqQueue

            return await ArqQueue().enqueue(
                "send_verification_email_job",
                to_email=to_email,
                name=name,
                code=code,
            )
        except Exception:  # noqa: BLE001 — a broker outage must not break registration
            # Swallow — the in-DB code stays valid, so ``resend_code`` can retry.
            return False

    async def send_code(
        self,
        *,
        email: str,
        name: str,
        password: str | None = None,
    ) -> CodeDispatchStatus:
        """Generate code + hash; store; enqueue email.

        Returns what happened, including "this address already has a
        verified account" — the router turns that into a 409 so the user
        is sent to sign in instead of waiting for a code that will never
        be sent. The *code* itself still never reveals account existence
        through timing or side effects.
        """
        # One address, whatever case it was typed in: the row, the code
        # and the mail all use the canonical form.
        email = normalize_email(email) or email
        existing = await self._user_by_email(email)
        if existing and existing.email_verified_at is not None:
            return CodeDispatchStatus.ALREADY_REGISTERED

        code = self._generate_code()
        code_hash = _hash_code(code)
        expires_at = _now() + timedelta(minutes=VERIFICATION_CODE_TTL_MINUTES)
        _log_code(email, code)

        if existing is None:
            # First-time registration: full INSERT.
            should_send = await self._create_user_with_code(
                email=email,
                name=name,
                code_hash=code_hash,
                expires_at=expires_at,
            )
            if not should_send:
                return CodeDispatchStatus.ALREADY_REGISTERED
        else:
            # Unverified existing user: refresh code + ttl. The password
            # hash is never touched here — a pending row has none, and a
            # row that already has one must keep it.
            await self._refresh_user_code(
                user_id=existing.id,
                code_hash=code_hash,
                expires_at=expires_at,
            )

        queued = await self._send_email(to_email=email, name=name, code=code)
        return (
            CodeDispatchStatus.SENT if queued else CodeDispatchStatus.QUEUE_UNAVAILABLE
        )

    async def _create_user_with_code(
        self,
        *,
        email: str,
        name: str,
        code_hash: str,
        expires_at: datetime,
    ) -> bool:
        """INSERT the user row carrying the new code.

        Returns ``True`` when the code should be emailed, ``False`` when a
        concurrent request already verified the account.
        """
        try:
            await self._user_repo.create(
                email=email,
                # No password until the code is claimed: the row is a
                # registration in progress, not an account yet.
                password_hash=None,
                name=name,
                webhook_secret=secrets.token_urlsafe(24),
                email_verification_code_hash=code_hash,
                email_verification_expires_at=expires_at,
            )
        except IntegrityError:
            # Lost a race with another send_code. Re-fetch + retry
            # the update branch.
            existing = await self._user_by_email(email)
            if existing and existing.email_verified_at is not None:
                return False
            if existing is None:
                raise
            await self._refresh_user_code(
                user_id=existing.id,
                code_hash=code_hash,
                expires_at=expires_at,
            )
            return True
        return True

    async def _refresh_user_code(
        self,
        *,
        user_id: uuid.UUID,
        code_hash: str,
        expires_at: datetime,
    ) -> None:
        """Refresh the verification code + ttl on an unverified user row."""
        await self._db.execute(
            update(User)
            .where(
                User.id == user_id,
                User.email_verified_at.is_(None),
            )
            .values(
                email_verification_code_hash=code_hash,
                email_verification_expires_at=expires_at,
            )
            .execution_options(synchronize_session="fetch")
        )
        await self._db.flush()

    async def verify_code(
        self,
        *,
        email: str,
        code: str,
        share_token: str | None = None,
        tenant_id: uuid.UUID | None = None,
        pin: str | None = None,
        phone: str | None = None,
        ghost_token: str | None = None,
    ) -> tuple[User, RegisterJoinResult]:
        """Claim the verification code atomically.

        UPDATE ... WHERE matches on (email, hash, not-yet-expired,
        not-yet-verified). Successful claim sets ``email_verified_at``
        to NOW() and nulls the hash/expiry columns. Failed claims are
        discriminated into ``CodeInvalidError`` / ``CodeExpiredError``
        / ``EmailAlreadyRegisteredError`` so the router can surface a
        stable discriminator to the frontend.
        """
        existing = await self._user_by_email(email)
        self._assert_claimable(existing)

        code_hash = _hash_code(code)
        claimed, member_id, joined_tenant_id = await self._claim_and_join(
            email=email,
            code_hash=code_hash,
            existing=existing,
            share_token=share_token,
            tenant_id=tenant_id,
            pin=pin,
            phone=phone,
            ghost_member_id=ghost_member_id_from_token(ghost_token),
        )

        await self._db.flush()
        return claimed, RegisterJoinResult(
            member_id=member_id,
            tenant_id=joined_tenant_id,
        )

    async def resend_code(
        self,
        *,
        email: str,
        name: str | None = None,
    ) -> CodeDispatchStatus:
        """Refresh code + ttl for an unverified user without re-hashing.

        No-op for verified users. Mirrors ``send_code``'s column writes
        but skips the password overwrite — the placeholder hash from
        send_code must survive until ``verify_code`` claims the row and
        overwrites it with the real hash.

        Done in-place (not by calling ``send_code``) so we don't pay the
        cost of re-hashing a password we don't have here.
        """
        email = normalize_email(email) or email
        existing = await self._user_by_email(email)
        if existing and existing.email_verified_at is not None:
            return CodeDispatchStatus.ALREADY_REGISTERED
        if existing is None:
            # Cold resend with no prior send_code: nothing to refresh.
            # The frontend's wizard always calls send_code first; this
            # path is only here to keep the contract safe.
            return CodeDispatchStatus.NOTHING_TO_SEND
        code = self._generate_code()
        code_hash = _hash_code(code)
        expires_at = _now() + timedelta(minutes=VERIFICATION_CODE_TTL_MINUTES)
        _log_code(email, code)
        await self._db.execute(
            update(User)
            .where(User.id == existing.id, User.email_verified_at.is_(None))
            .values(
                email_verification_code_hash=code_hash,
                email_verification_expires_at=expires_at,
            )
            .execution_options(synchronize_session="fetch")
        )
        await self._db.flush()
        queued = await self._send_email(
            to_email=email, name=name or existing.name, code=code
        )
        return (
            CodeDispatchStatus.SENT if queued else CodeDispatchStatus.QUEUE_UNAVAILABLE
        )

    async def cleanup_unverified_users(
        self,
        *,
        retention_hours: int = 24,
    ) -> int:
        """Delete rows where ``email_verified_at`` is NULL and the row
        is older than the retention window. Returns rowcount.

        Safe to run hourly: unverified users have no FK-referenced rows
        beyond their own password_hash, so no cascade risk."""
        cutoff = _now() - timedelta(hours=retention_hours)
        result = await self._db.execute(
            update(User)
            .where(
                User.email_verified_at.is_(None),
                User.created_at < cutoff,
            )
            .values(email_verification_code_hash=None)
            .returning(User.id)
            .execution_options(synchronize_session=False)
        )
        # ``update`` returning gives us candidate ids; we then issue a
        # delete on those ids. Cleaner as a single DELETE below, but
        # keeping the contract focused on rowcount = deleted.
        ids = [row[0] for row in result.all()]
        if not ids:
            return 0
        from sqlalchemy import delete

        delete_result = await self._db.execute(delete(User).where(User.id.in_(ids)))
        await self._db.flush()
        return delete_result.rowcount or 0

    @staticmethod
    def _assert_claimable(existing: User | None) -> None:
        """Reject an email that cannot be claimed.

        Never sent a code: treat as invalid. Don't reveal whether the
        email exists in the system. An email already taken by a verified
        user is reported as registered — don't leak by claiming we sent a
        code.
        """
        if existing is None:
            raise CodeInvalidError("invalid code")

        if existing.email_verified_at is not None:
            raise EmailAlreadyRegisteredError("email already registered")
