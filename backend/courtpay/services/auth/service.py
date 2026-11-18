import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.jwt import (
    assert_refresh_not_revoked,
    create_token,
    password_version_from_payload,
    revoke_refresh_token,
    verify_token,
)
from courtpay.auth.password import hash_password, verify_password
from courtpay.config import settings
from courtpay.models.password_reset_token import PasswordResetToken
from courtpay.models.user import User
from courtpay.services.auth.email_lookup import find_user_by_email
from courtpay.services.auth.email_sender import (
    PasswordResetEmailSender,
)
from courtpay.services.auth.errors import EmailNotVerifiedError, PasswordNotSetError
from courtpay.shared.repository import RepositoryProtocol, SQLAlchemyRepository
from courtpay.shared.time import now_naive_utc


@dataclass(frozen=True)
class PasswordResetDispatch:
    email: str
    name: str
    reset_url: str
    token_id: uuid.UUID
    user_id: uuid.UUID
    previous_token_id: uuid.UUID | None = None
    previous_token_invalidated_at: datetime | None = None


@dataclass(frozen=True)
class RegisterJoinResult:
    """Outcome of an atomic register+join. ``member_id`` + ``tenant_id``
    are populated only when ``register`` ran with share context."""

    member_id: uuid.UUID | None
    tenant_id: uuid.UUID | None


class AuthService:
    def __init__(
        self,
        repository: RepositoryProtocol[User],
        db: AsyncSession,
        email_sender: PasswordResetEmailSender | None = None,
    ):
        self._repository = repository
        self._db = db
        self._email_sender = email_sender or PasswordResetEmailSender()
        self._password_reset_repository = SQLAlchemyRepository(PasswordResetToken, db)

    async def register(
        self,
        email: str,
        password: str,
        name: str,
        phone: str | None = None,
        *,
        share_token: str | None = None,
        tenant_id: uuid.UUID | None = None,
        pin: str | None = None,
    ) -> tuple[User, "RegisterJoinResult"]:
        """Register a new user and, optionally, attach to a tenant.

        Atomic register+join: when ``share_token`` + ``tenant_id`` are
        present, the User and TenantMember are written in a single
        transaction so a join failure rolls back the user creation.
        Without them, ``register`` is direct signup only.

        Returns ``(user, result)`` where ``result`` carries ``member_id``
        + ``tenant_id`` when share context was provided, else both are
        ``None``.
        """
        from courtpay.services.tenants.service import TenantService

        # The whole registration flow shares the session's autobegun
        # transaction — ``get_db`` commits on success or rolls back on
        # exception. We rollback explicitly on join failure so the User
        # insert never leaks as an orphan row. Do not commit here: doing
        # so would double-commit and break the production dependency.
        try:
            existing = await find_user_by_email(self._db, email)
            if existing:
                raise ValueError(f"Email {email} is already registered")

            password_hash = hash_password(password)
            # Legacy single-step register: there is no code step here, so
            # the account must be usable immediately — otherwise the login
            # gate would leave it permanently unverified.
            user = await self._repository.create(
                email=email,
                password_hash=password_hash,
                name=name,
                phone=phone,
                webhook_secret=secrets.token_urlsafe(24),
                email_verified_at=now_naive_utc(),
            )

            member_id: uuid.UUID | None = None
            joined_tenant_id: uuid.UUID | None = None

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
            await self._db.rollback()
            raise

        return user, RegisterJoinResult(
            member_id=member_id,
            tenant_id=joined_tenant_id,
        )

    async def login(self, email: str, password: str) -> dict[str, str]:
        # One account per address, whatever case the person typed.
        user = await find_user_by_email(self._db, email)
        if user is None:
            raise ValueError("Invalid credentials")

        # A two-step registration writes the row before the code is
        # confirmed and deliberately sets no password. There is nothing to
        # compare yet, and the only useful answer is "finish verifying".
        # An OAuth account also has no password, but its address *is*
        # confirmed: telling that person to verify is a dead end, so they
        # get a discriminator pointing at the provider sign-in instead.
        if user.password_hash is None:
            if user.email_verified_at is None:
                raise EmailNotVerifiedError()
            raise PasswordNotSetError()

        if not verify_password(password, user.password_hash):
            raise ValueError("Invalid credentials")

        # Right password, but the address was never confirmed. Saying
        # "invalid credentials" here is both wrong and a dead end.
        if user.email_verified_at is None:
            raise EmailNotVerifiedError()

        extra_payload = {"password_version": user.password_version}
        return {
            "access_token": create_token(
                str(user.id), token_type="access", extra_payload=extra_payload
            ),
            "refresh_token": create_token(
                str(user.id),
                minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
                token_type="refresh",
                extra_payload=extra_payload,
            ),
        }

    async def refresh(self, refresh_token: str) -> dict[str, str]:
        try:
            payload = verify_token(refresh_token, expected_type="refresh")
            user_id = uuid.UUID(payload["sub"])
        except Exception:
            raise ValueError("Invalid refresh token")

        # Reject already-rotated refresh tokens (one-time-use guarantee).
        try:
            await assert_refresh_not_revoked(payload)
        except Exception:
            raise ValueError("Invalid refresh token")

        # A PIN session must stay a PIN session: refreshing it may not
        # widen a one-membership credential into an account-wide one.
        if payload.get("ghost"):
            return await self._refresh_member_session(payload, refresh_token)

        user = await self._repository.get_by_id(user_id)
        if user is None:
            # Pre-claim ghost token (legacy): ``sub`` is the member id, so
            # there is no user row to describe.
            return await self._refresh_ghost(payload, refresh_token, user_id)
        if password_version_from_payload(payload) != user.password_version:
            raise ValueError("Invalid refresh token")

        # Rotate: revoke the old refresh-token jti before minting the new
        # pair. Even if the new mint fails after this point, the old token
        # is already dead — replaying it returns 401.
        revoke_refresh_token(refresh_token)

        extra_payload = {"password_version": user.password_version}
        return {
            "access_token": create_token(
                str(user.id), token_type="access", extra_payload=extra_payload
            ),
            "refresh_token": create_token(
                str(user.id),
                minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
                token_type="refresh",
                extra_payload=extra_payload,
            ),
        }

    async def _refresh_member_session(
        self, payload: dict, refresh_token: str
    ) -> dict[str, str]:
        """Re-mint a PIN session with the same tenant/member scope.

        Used for both ghost rows and linked accounts: the refreshed pair
        keeps ``ghost``, ``tenant_id``, ``member_id`` and the member's
        auth version, so a stolen PIN never becomes a full account
        session and a PIN rotation still invalidates the pair.
        """
        from courtpay.models.tenant_member import TenantMember

        raw_member_id = payload.get("member_id")
        if not raw_member_id:
            raise ValueError("Invalid refresh token")
        try:
            member_uuid = uuid.UUID(str(raw_member_id))
        except ValueError:
            raise ValueError("Invalid refresh token")

        member = await SQLAlchemyRepository(TenantMember, self._db).get_by_id(
            member_uuid
        )
        if member is None or member.archived_at is not None:
            raise ValueError("Invalid refresh token")
        if member.auth_version != payload.get("member_auth_version", 0):
            raise ValueError("Invalid refresh token")
        # A linked member's token names its own account in ``sub``; anything
        # else is a forged pairing.
        if member.user_id is not None and str(member.user_id) != str(
            payload.get("sub")
        ):
            raise ValueError("Invalid refresh token")

        # A linked row must carry the account's *live* password version: the
        # tenant path compares it on every request, so minting 0 would break
        # the refreshed session for anyone who ever changed a password.
        password_version = 0
        if member.user_id is not None:
            user = await self._repository.get_by_id(member.user_id)
            if user is None:
                raise ValueError("Invalid refresh token")
            password_version = user.password_version

        revoke_refresh_token(refresh_token)

        extra_payload = {
            "tenant_id": str(member.tenant_id),
            "member_id": str(member.id),
            "member_auth_version": member.auth_version,
            "password_version": password_version,
            "ghost": True,
        }
        subject = str(member.user_id) if member.user_id else str(member.id)
        return {
            "access_token": create_token(
                subject,
                minutes=settings.GHOST_JWT_EXPIRE_MINUTES,
                token_type="access",
                extra_payload=extra_payload,
            ),
            "refresh_token": create_token(
                subject,
                minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
                token_type="refresh",
                extra_payload=extra_payload,
            ),
        }

    async def _refresh_ghost(
        self, payload: dict, refresh_token: str, member_id: uuid.UUID
    ) -> dict[str, str]:
        """Mint a fresh token pair for a ghost (PIN-only) member.

        The ghost JWT carries the tenant and member ids plus the member's
        auth version; the refreshed pair keeps the same claims so the
        member-scoped dependencies resolve it exactly like the original.
        """
        from courtpay.models.tenant_member import TenantMember

        member = await SQLAlchemyRepository(TenantMember, self._db).get_by_id(member_id)
        if member is None:
            raise ValueError("Invalid refresh token")
        claimed_version = payload.get("member_auth_version", 0)
        if member.auth_version != claimed_version:
            raise ValueError("Invalid refresh token")

        revoke_refresh_token(refresh_token)

        extra_payload = {
            "tenant_id": str(member.tenant_id),
            "member_id": str(member.id),
            "member_auth_version": member.auth_version,
            "password_version": 0,
            "ghost": True,
        }
        return {
            "access_token": create_token(
                str(member.id),
                minutes=settings.GHOST_JWT_EXPIRE_MINUTES,
                token_type="access",
                extra_payload=extra_payload,
            ),
            "refresh_token": create_token(
                str(member.id),
                minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES,
                token_type="refresh",
                extra_payload=extra_payload,
            ),
        }

    async def get_current_user(self, token: str) -> User:
        try:
            payload = verify_token(token)
            user_id = uuid.UUID(payload["sub"])
        except Exception:
            raise ValueError("Invalid token")

        if payload.get("ghost"):
            # PIN sessions are member-scoped; account routes need the
            # password/OAuth session.
            raise ValueError("Member session is not an account session")

        user = await self._repository.get_by_id(user_id)
        if user is None:
            raise ValueError("User not found")
        if password_version_from_payload(payload) != user.password_version:
            raise ValueError("Invalid token")

        return user

    async def update_bank_account(
        self,
        user_id: uuid.UUID,
        *,
        bank_bin: str | None,
        bank_account_number: str | None,
        bank_account_name: str | None,
        momo_link: str | None = None,
        preferred_bank_app: str | None = None,
    ) -> User:
        from courtpay.utils.payment_links import (
            normalize_bank_app_id,
            normalize_momo_link,
        )

        normalized = {
            "bank_bin": self._normalize_optional_string(bank_bin),
            "bank_account_number": self._normalize_optional_string(bank_account_number),
            "bank_account_name": self._normalize_optional_string(bank_account_name),
            "momo_link": normalize_momo_link(momo_link),
            "preferred_bank_app": normalize_bank_app_id(preferred_bank_app),
        }

        bank_values = [
            normalized["bank_bin"],
            normalized["bank_account_number"],
            normalized["bank_account_name"],
        ]
        provided = [value is not None for value in bank_values]
        if any(provided) and not all(provided):
            raise ValueError("Bank account config must be complete")

        user = await self._repository.update(user_id, **normalized)
        if user is None:
            raise ValueError("User not found")
        return user

    async def set_preferred_bank_app(
        self, user_id: uuid.UUID, app_id: str | None
    ) -> User:
        """Save only the payer's app; payout fields are untouched."""
        from courtpay.utils.payment_links import normalize_bank_app_id

        user = await self._repository.update(
            user_id, preferred_bank_app=normalize_bank_app_id(app_id)
        )
        if user is None:
            raise ValueError("User not found")
        return user

    @staticmethod
    def _normalize_optional_string(value: str | None) -> str | None:
        if value is None:
            return None

        normalized = value.strip()
        return normalized or None

    async def get_webhook_secret(self, user_id: uuid.UUID) -> str | None:
        """Get the webhook secret for a user."""
        user = await self._repository.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")
        return user.webhook_secret

    async def regenerate_webhook_secret(self, user_id: uuid.UUID) -> str:
        """Regenerate the webhook secret for a user."""
        new_secret = secrets.token_urlsafe(24)
        user = await self._repository.update(user_id, webhook_secret=new_secret)
        if user is None:
            raise ValueError("User not found")
        return new_secret

    async def request_password_reset(self, email: str) -> PasswordResetDispatch | None:
        user = await find_user_by_email(self._db, email)
        if user is None:
            return None

        raw_token = secrets.token_urlsafe(32)
        token_hash = self._hash_reset_token(raw_token)
        now = now_naive_utc()
        expires_at = now + timedelta(
            minutes=settings.RESET_PASSWORD_TOKEN_EXPIRE_MINUTES
        )

        issued = await self._issue_password_reset_token(
            user=user,
            token_hash=token_hash,
            expires_at=expires_at,
            now=now,
        )
        if issued is None:
            return None
        created_token, previous_active_token = issued

        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
        return PasswordResetDispatch(
            email=user.email,
            name=user.name,
            reset_url=reset_url,
            token_id=created_token.id,
            user_id=user.id,
            previous_token_id=(
                previous_active_token.id if previous_active_token is not None else None
            ),
            previous_token_invalidated_at=(
                now if previous_active_token is not None else None
            ),
        )

    async def send_password_reset_email(self, dispatch: PasswordResetDispatch) -> None:
        # ``PasswordResetEmailSender`` exposes ``send_to(to_email, **ctx)``
        # rather than the old ``send_password_reset_email`` Protocol. The
        # EmailSender ABC owns SMTP transport.
        await self._email_sender.send_to(
            to_email=dispatch.email,
            name=dispatch.name,
            reset_url=dispatch.reset_url,
        )

    async def restore_password_reset_after_failed_delivery(
        self, dispatch: PasswordResetDispatch
    ) -> None:
        restored_at = now_naive_utc()
        async with self._db.begin_nested():
            await self._db.execute(
                update(PasswordResetToken)
                .where(
                    PasswordResetToken.id == dispatch.token_id,
                    PasswordResetToken.used_at.is_(None),
                )
                .values(used_at=restored_at)
            )
            if (
                dispatch.previous_token_id is not None
                and dispatch.previous_token_invalidated_at is not None
            ):
                await self._db.execute(
                    update(PasswordResetToken)
                    .where(
                        PasswordResetToken.id == dispatch.previous_token_id,
                        PasswordResetToken.used_at
                        == dispatch.previous_token_invalidated_at,
                    )
                    .values(used_at=None)
                )

    async def reset_password(self, token: str, new_password: str) -> None:
        token_hash = self._hash_reset_token(token)
        consumed_at = now_naive_utc()

        claim_result = await self._db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > consumed_at,
            )
            .values(used_at=consumed_at)
        )
        if claim_result.rowcount != 1:
            raise ValueError("Invalid or expired reset token")

        result = await self._db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash
            )
        )
        reset_token = result.scalar_one_or_none()
        if reset_token is None:
            raise ValueError("Invalid or expired reset token")

        user = await self._repository.get_by_id(reset_token.user_id)
        if user is None:
            raise ValueError("Invalid or expired reset token")

        new_password_hash = hash_password(new_password)
        update_result = await self._db.execute(
            update(User)
            .where(
                User.id == user.id,
                User.password_version == reset_token.password_version,
            )
            .values(
                password_hash=new_password_hash,
                password_version=User.password_version + 1,
            )
        )
        if update_result.rowcount != 1:
            raise ValueError("Invalid or expired reset token")
        await self._db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=consumed_at)
        )
        await self._db.flush()

    async def change_password(
        self, user_id: uuid.UUID, current_password: str, new_password: str
    ) -> None:
        user = await self._repository.get_by_id(user_id)
        if user is None or not verify_password(current_password, user.password_hash):
            raise ValueError("Invalid current password")
        if verify_password(new_password, user.password_hash):
            raise ValueError("New password must be different from current password")

        changed_at = now_naive_utc()
        new_password_hash = hash_password(new_password)

        update_result = await self._db.execute(
            update(User)
            .where(
                User.id == user.id,
                User.password_hash == user.password_hash,
            )
            .values(
                password_hash=new_password_hash,
                password_version=User.password_version + 1,
            )
        )
        if update_result.rowcount != 1:
            raise ValueError("Invalid current password")
        await self._db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=changed_at)
        )

    async def _issue_password_reset_token(
        self,
        *,
        user: User,
        token_hash: str,
        expires_at: datetime,
        now: datetime,
    ) -> tuple[PasswordResetToken, PasswordResetToken | None] | None:
        """Create a reset token, invalidating any previous active one.

        Returns ``None`` when no token could be issued (the user has no
        password version, or a concurrent active token conflicts).
        """
        previous_active_token = None
        try:
            async with self._db.begin_nested():
                result = await self._db.execute(
                    select(PasswordResetToken).where(
                        PasswordResetToken.user_id == user.id,
                        PasswordResetToken.used_at.is_(None),
                    )
                )
                previous_active_token = result.scalar_one_or_none()

                current_password_version = await self._db.scalar(
                    select(User.password_version).where(User.id == user.id)
                )
                if current_password_version is None:
                    return None

                await self._db.execute(
                    update(PasswordResetToken)
                    .where(
                        PasswordResetToken.user_id == user.id,
                        PasswordResetToken.used_at.is_(None),
                    )
                    .values(used_at=now)
                )

                created_token = await self._password_reset_repository.create(
                    user_id=user.id,
                    token_hash=token_hash,
                    password_version=current_password_version,
                    expires_at=expires_at,
                    used_at=None,
                )
        except IntegrityError as exc:
            if self._is_active_reset_token_conflict(exc):
                return None
            raise
        return created_token, previous_active_token

    @staticmethod
    def _hash_reset_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _is_active_reset_token_conflict(exc: IntegrityError) -> bool:
        message = str(exc).lower()
        return (
            "uq_password_reset_tokens_one_active_per_token" in message
            or "duplicate active token" in message
            or "unique constraint failed: auth_password_reset_tokens.token_id"
            in message
        )
