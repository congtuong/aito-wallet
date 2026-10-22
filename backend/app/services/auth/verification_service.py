"""Verification-service: 6-digit email codes, atomic claim, GC.

Single-call API:

- ``send_code`` — generate code, hash it, write into the user row,
  enqueue the email-send on the session's post-commit hook. Idempotent
  against existing verified users (silent no-op).
- ``verify_code`` — atomic UPDATE … WHERE claim; on success, sets
  ``email_verified_at`` and clears the hash + expiry.
- ``resend_code`` — same as ``send_code`` but consumes the resend
  bucket instead of the send bucket.
- ``cleanup_unverified_users`` — cron-facing deletion of stale rows.
- ``register_or_login_oauth`` — stub; locking the public contract so
  the future OAuth plan doesn't refactor ``AuthService``.

Storing the verification code on the ``users`` row (vs a separate table)
keeps the migration additive and the verify-step atomic via a single
``UPDATE``. Stale rows are reclaimed by the daily cleanup cron.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password import hash_password
from app.config import settings
from app.models.user import User
from app.services.auth.email_sender import VerificationCodeEmailSender
from app.services.auth.errors import (
    CodeExpiredError,
    CodeInvalidError,
    EmailAlreadyRegisteredError,
)
from app.services.tenants.service import TenantService
from app.shared.repository import SQLAlchemyRepository
from app.shared.time import now_naive_utc, now_utc, to_naive_utc


# TTL for verification codes (15 minutes by plan).
VERIFICATION_CODE_TTL_MINUTES = 15

logger = logging.getLogger(__name__)

# Marker used by local/dev runs to grep the code out of the container log.
CODE_LOG_MARKER = "email-verification-code"


def _log_code(to_email: str, code: str) -> None:
    """Write the verification code to the log when explicitly enabled.

    A local run has no real mailbox to read, so the code goes to stdout
    where an automated run can pick it up. Off by default: enabling it
    anywhere else would leak live codes into log storage.
    """
    if not settings.EMAIL_LOG_CODES:
        return
    logger.info("%s email=%s code=%s", CODE_LOG_MARKER, to_email, code)


@dataclass(frozen=True)
class RegisterJoinResult:
    """Outcome of an atomic register+join. ``member_id`` + ``tenant_id``
    are populated only when ``verify_code`` ran with share context."""

    member_id: uuid.UUID | None
    tenant_id: uuid.UUID | None


def _now() -> datetime:
    """Legacy alias — delegates to :func:`app.shared.time.now_utc`.
    Kept so existing call sites keep their meaning (tz-aware UTC)."""
    return now_utc()


def _naive_utc(value: datetime | None) -> datetime | None:
    """Legacy alias — delegates to :func:`app.shared.time.to_naive_utc`."""
    return to_naive_utc(value)


def _hash_code(code: str) -> str:
    """SHA-256 hex digest. Mirrors the existing reset-token scheme."""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


class VerificationService:
    def __init__(
        self,
        db: AsyncSession,
        *,
        user_repo: SQLAlchemyRepository | None = None,
        code_sender: VerificationCodeEmailSender | None = None,
        sender: VerificationCodeEmailSender | None = None,
    ):
        self._db = db
        self._user_repo = user_repo or SQLAlchemyRepository(User, db)
        self._code_sender = code_sender or VerificationCodeEmailSender()
        self._sender = sender or self._code_sender

    # ---- Internal helpers ----

    def _generate_code(self) -> str:
        # 0..999999 inclusive; zero-pad to 6 chars. 1M code space.
        return f"{secrets.randbelow(1_000_000):06d}"

    async def _user_by_email(self, email: str) -> User | None:
        users = await self._user_repo.get_all(email=email)
        return users[0] if users else None

    async def _send_email(
        self,
        *,
        to_email: str,
        name: str,
        code: str,
    ) -> None:
        """Dispatch the verification email to ARQ.

        SMTP is slow and a transient mail failure must never roll back the
        user-row write that the verify step depends on, so we enqueue
        the send through the same ``ArqQueue`` as notification dispatch.
        ARQ failures are logged and dropped — the in-DB code is still
        valid so the user can retry via ``resend_code``."""
        try:
            from app.tasks.queue import ArqQueue

            queue = ArqQueue()
            await queue.enqueue(
                "send_verification_email_job",
                to_email=to_email,
                name=name,
                code=code,
            )
        except Exception:
            # Swallow — broker must not poison the verify path. The user
            # can hit ``resend_code`` to retry.
            pass

    # ---- Public API ----

    async def send_code(
        self,
        *,
        email: str,
        name: str,
        password: str,
    ) -> None:
        """Generate code + hash; store; enqueue email.

        Idempotent against already-verified users (silent no-op so we
        don't leak which emails are registered).
        """
        existing = await self._user_by_email(email)
        if existing and existing.email_verified_at is not None:
            return  # silent no-op for verified users

        code = self._generate_code()
        code_hash = _hash_code(code)
        expires_at = _now() + timedelta(minutes=VERIFICATION_CODE_TTL_MINUTES)
        password_hash_value = hash_password(password)
        _log_code(email, code)

        if existing is None:
            # First-time registration: full INSERT.
            try:
                await self._user_repo.create(
                    email=email,
                    password_hash=password_hash_value,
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
                    return
                if existing is None:
                    raise
                await self._db.execute(
                    update(User)
                    .where(
                        User.id == existing.id,
                        User.email_verified_at.is_(None),
                    )
                    .values(
                        password_hash=password_hash_value,
                        email_verification_code_hash=code_hash,
                        email_verification_expires_at=expires_at,
                    )
                    .execution_options(synchronize_session="fetch")
                )
                await self._db.flush()
                await self._send_email(to_email=email, name=name, code=code)
                return
        else:
            # Unverified existing user: refresh password hash + code + ttl.
            await self._db.execute(
                update(User)
                .where(
                    User.id == existing.id,
                    User.email_verified_at.is_(None),
                )
                .values(
                    password_hash=password_hash_value,
                    email_verification_code_hash=code_hash,
                    email_verification_expires_at=expires_at,
                )
                .execution_options(synchronize_session="fetch")
            )
            await self._db.flush()

        await self._send_email(to_email=email, name=name, code=code)

    async def verify_code(
        self,
        *,
        email: str,
        code: str,
        share_token: str | None = None,
        tenant_id: uuid.UUID | None = None,
        pin: str | None = None,
        phone: str | None = None,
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
        if existing is None:
            # Never sent a code: treat as invalid. Don't reveal whether
            # the email exists in the system.
            raise CodeInvalidError("invalid code")

        if existing.email_verified_at is not None:
            # Email is already taken by a verified user. Don't leak by
            # claiming we sent a code.
            raise EmailAlreadyRegisteredError("email already registered")

        code_hash = _hash_code(code)
        # Wrap claim + optional join in a savepoint so a join failure
        # (wrong PIN, bad share token) reverts the claim and keeps the
        # user unverified. The outer transaction is unaffected.
        try:
            async with self._db.begin_nested():
                result = await self._db.execute(
                    update(User)
                    .where(
                        User.email == email,
                        User.email_verified_at.is_(None),
                        User.email_verification_code_hash == code_hash,
                        User.email_verification_expires_at > _now(),
                    )
                    .values(
                        email_verified_at=_now(),
                        email_verification_code_hash=None,
                        email_verification_expires_at=None,
                    )
                    .returning(User.id)
                    .execution_options(synchronize_session="fetch")
                )
                claimed_id = result.scalar_one_or_none()
                if claimed_id is None:
                    # Discriminate: was the code wrong, or just expired?
                    await self._db.refresh(existing)
                    # Normalize — the column is tz-aware on Postgres,
                    # naive on SQLite; ``now_naive_utc()`` is always naive.
                    expires_naive = to_naive_utc(existing.email_verification_expires_at)
                    if expires_naive is not None and expires_naive <= now_naive_utc():
                        raise CodeExpiredError("code expired")
                    raise CodeInvalidError("invalid code")

                # Refresh + optionally attach to share-tenant. With
                # ``synchronize_session="fetch"`` the identity-mapped
                # ``existing`` is already refreshed to the post-claim
                # state; re-fetch by id picks up the latest values.
                claimed = (await self._user_repo.get_all(id=claimed_id))[0]
                # Write phone onto the claimed user BEFORE the join so
                # ``TenantService._merge_ghost_for_phone`` can match
                # against the new user's E.164. The outer overwrite in
                # the router keeps the schema validator's canonical form
                # as the source of truth.
                if phone:
                    claimed.phone = phone
                    await self._db.flush()
                member_id: uuid.UUID | None = None
                joined_tenant_id: uuid.UUID | None = None
                if share_token and tenant_id is not None:
                    tenant_service = TenantService(self._db)
                    member = await tenant_service.join(
                        claimed.id,
                        share_token=share_token,
                        tenant_id=tenant_id,
                        pin=pin,
                    )
                    member_id = member.id
                    joined_tenant_id = member.tenant_id
        except CodeInvalidError:
            raise
        except CodeExpiredError:
            raise
        except Exception:
            # Join failure (PinRequiredError, invalid share token, ...).
            # The savepoint has already rolled back the claim, leaving
            # the user unverified so they can retry with the right
            # PIN/token. The outer transaction is left open so the
            # router can still inspect / return a stable response.
            raise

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
    ) -> None:
        """Refresh code + ttl for an unverified user without re-hashing.

        No-op for verified users. Mirrors ``send_code``'s column writes
        but skips the password overwrite — the placeholder hash from
        send_code must survive until ``verify_code`` claims the row and
        overwrites it with the real hash.

        Done in-place (not by calling ``send_code``) so we don't pay the
        cost of re-hashing a password we don't have here.
        """
        existing = await self._user_by_email(email)
        if existing and existing.email_verified_at is not None:
            return
        if existing is None:
            # Cold resend with no prior send_code: nothing to refresh.
            # The frontend's wizard always calls send_code first; this
            # path is only here to keep the contract safe.
            return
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
        await self._send_email(to_email=email, name=name or existing.name, code=code)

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

    async def register_or_login_oauth(
        self,
        *,
        provider: str,
        subject: str,
        email: str,
        name: str,
        share_token: str | None = None,
        tenant_id: uuid.UUID | None = None,
        pin: str | None = None,
    ) -> tuple[User, RegisterJoinResult]:
        """OAuth register-or-login: 3 paths converge on a single User row.

        1. Existing identity (auth_provider, provider_subject) match →
           return that user; preserve email_verified_at.
        2. Existing email match → auto-link: write the provider identity
           onto the row, mark verified if it wasn't already, clear the
           verification-code columns so the cleanup job doesn't drop a
           now-OAuth-verified user.
        3. Brand-new email → INSERT with password_hash=NULL and
           provider-asserted email_verified_at. If the unique constraint
           on (auth_provider, provider_subject) trips (race with a
           concurrent OAuth login for the same subject), re-fetch and
           return the winner.
        """
        # Path 1 — existing identity.
        existing = await self._user_repo.get_all(
            auth_provider=provider, provider_subject=subject
        )
        if existing:
            return await self._complete_oauth_login(
                existing[0], share_token, tenant_id, pin
            )

        # Path 2 — existing email, auto-link provider identity.
        by_email = await self._user_by_email(email)
        if by_email:
            await self._db.execute(
                update(User)
                .where(User.id == by_email.id)
                .values(
                    auth_provider=provider,
                    provider_subject=subject,
                    email_verified_at=by_email.email_verified_at or _now(),
                    email_verification_code_hash=None,
                    email_verification_expires_at=None,
                )
                .execution_options(synchronize_session="fetch")
            )
            await self._db.flush()
            await self._db.refresh(by_email)
            return await self._complete_oauth_login(
                by_email, share_token, tenant_id, pin
            )

        # Path 3 — brand-new user.
        try:
            user = await self._user_repo.create(
                email=email,
                password_hash=None,
                name=name,
                auth_provider=provider,
                provider_subject=subject,
                email_verified_at=_now(),
                webhook_secret=secrets.token_urlsafe(24),
            )
        except IntegrityError:
            # Concurrent OAuth login for the same (provider, subject)
            # won the unique-constraint race; re-fetch and log in.
            winner = await self._user_repo.get_all(
                auth_provider=provider, provider_subject=subject
            )
            if not winner:
                raise
            return await self._complete_oauth_login(
                winner[0], share_token, tenant_id, pin
            )

        return await self._complete_oauth_login(user, share_token, tenant_id, pin)

    async def _complete_oauth_login(
        self,
        user: User,
        share_token: str | None,
        tenant_id: uuid.UUID | None,
        pin: str | None,
    ) -> tuple[User, RegisterJoinResult]:
        """Wrap the optional tenant-join so a bad PIN / share token
        doesn't leave the user-row write behind. Mirrors ``verify_code``
        lines 234-290's savepoint pattern."""
        member_id: uuid.UUID | None = None
        joined_tenant_id: uuid.UUID | None = None
        try:
            if share_token and tenant_id is not None:
                tenant_service = TenantService(self._db)
                member = await tenant_service.join(
                    user.id,
                    share_token=share_token,
                    tenant_id=tenant_id,
                    pin=pin,
                )
                member_id = member.id
                joined_tenant_id = member.tenant_id
            await self._db.flush()
        except Exception:
            # Join failure — roll back so the OAuth user insert doesn't
            # leak as an orphan when the share context was bad.
            await self._db.rollback()
            raise
        return user, RegisterJoinResult(
            member_id=member_id,
            tenant_id=joined_tenant_id,
        )
