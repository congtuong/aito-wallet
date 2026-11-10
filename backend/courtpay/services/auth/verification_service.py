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

import uuid

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.user import User
from courtpay.services.auth.email_sender import VerificationCodeEmailSender
from courtpay.services.auth.errors import (
    CodeExpiredError,
    CodeInvalidError,
)
from courtpay.services.auth.verification_codes import (
    VerificationCodesMixin,
    _now,
)
from courtpay.services.auth.verification_oauth import VerificationOAuthMixin
from courtpay.services.tenants.service import TenantService
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_naive_utc, to_naive_utc
from courtpay.utils.email import normalize_email

# TTL for verification codes (15 minutes by plan).


# Marker used by local/dev runs to grep the code out of the container log.


class VerificationService(
    VerificationCodesMixin,
    VerificationOAuthMixin,
):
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

    # ---- Public API ----

    async def _claim_and_join(
        self,
        *,
        email: str,
        code_hash: str,
        existing: User,
        share_token: str | None,
        tenant_id: uuid.UUID | None,
        pin: str | None,
        phone: str | None,
        ghost_member_id: uuid.UUID | None,
    ) -> tuple[User, uuid.UUID | None, uuid.UUID | None]:
        """Claim the code and optionally attach to a share-tenant.

        Wraps claim + optional join in a savepoint so a join failure
        (wrong PIN, bad share token) reverts the claim and keeps the
        user unverified. The outer transaction is unaffected.
        """
        try:
            async with self._db.begin_nested():
                claimed, member_id, joined_tenant_id = await self._claim_and_attach(
                    email=email,
                    code_hash=code_hash,
                    existing=existing,
                    share_token=share_token,
                    tenant_id=tenant_id,
                    pin=pin,
                    phone=phone,
                    ghost_member_id=ghost_member_id,
                )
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

        return claimed, member_id, joined_tenant_id

    async def _claim_and_attach(
        self,
        *,
        email: str,
        code_hash: str,
        existing: User,
        share_token: str | None,
        tenant_id: uuid.UUID | None,
        pin: str | None,
        phone: str | None,
        ghost_member_id: uuid.UUID | None,
    ) -> tuple[User, uuid.UUID | None, uuid.UUID | None]:
        """Claim the code, write the phone, optionally join a share-tenant."""
        claimed_id = await self._claim_code(email, code_hash, existing)

        # Refresh + optionally attach to share-tenant. With
        # ``synchronize_session="fetch"`` the identity-mapped
        # ``existing`` is already refreshed to the post-claim
        # state; re-fetch by id picks up the latest values.
        claimed = (await self._user_repo.get_all(id=claimed_id))[0]
        # Write phone onto the claimed user BEFORE the join so
        # ``TenantService._merge_ghost_for_identity`` can match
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
                ghost_member_id=ghost_member_id,
            )
            member_id = member.id
            joined_tenant_id = member.tenant_id
        return claimed, member_id, joined_tenant_id

    async def _claim_code(
        self, email: str, code_hash: str, existing: User
    ) -> uuid.UUID:
        """Atomically claim the verification code; return the claimed user id.

        Raises ``CodeExpiredError`` when the stored code was past its TTL,
        ``CodeInvalidError`` otherwise.
        """
        canonical = normalize_email(email)
        result = await self._db.execute(
            update(User)
            .where(
                func.lower(User.email) == canonical,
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
        return claimed_id
