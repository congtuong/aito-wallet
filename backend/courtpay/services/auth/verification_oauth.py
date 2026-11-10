"""Signing in with an OAuth identity."""

from __future__ import annotations

import secrets
import uuid

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from courtpay.models.user import User
from courtpay.services.auth.verification_codes import (
    RegisterJoinResult,
    _now,
)
from courtpay.services.tenants.service import TenantService


class VerificationOAuthMixin:
    """Signing in with an OAuth identity."""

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
           return that user, confirming the address if it was never
           confirmed (accounts created before OAuth auto-verification).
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
            user = await self._confirm_oauth_email(existing[0])
            return await self._complete_oauth_login(user, share_token, tenant_id, pin)

        # Path 2 — existing email, auto-link provider identity.
        by_email = await self._user_by_email(email)
        if by_email:
            return await self._link_oauth_identity(
                by_email, provider, subject, share_token, tenant_id, pin
            )

        # Path 3 — brand-new user.
        return await self._register_oauth_user(
            provider, subject, email, name, share_token, tenant_id, pin
        )

    async def _confirm_oauth_email(self, user: User) -> User:
        """The provider asserted this address, so the row is verified.

        Every OAuth path funnels through here: a row whose
        ``email_verified_at`` is NULL (created before OAuth marked rows
        verified, or registered but never confirmed) must not be asked to
        claim a code it cannot receive. Clearing the code columns also stops
        the cleanup job from deleting a now provider-verified row.
        """
        if user.email_verified_at is not None:
            return user

        await self._db.execute(
            update(User)
            .where(User.id == user.id)
            .values(
                email_verified_at=_now(),
                email_verification_code_hash=None,
                email_verification_expires_at=None,
            )
            .execution_options(synchronize_session="fetch")
        )
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def _link_oauth_identity(
        self,
        user: User,
        provider: str,
        subject: str,
        share_token: str | None,
        tenant_id: uuid.UUID | None,
        pin: str | None,
    ) -> tuple[User, RegisterJoinResult]:
        """Path 2 — write the OAuth identity onto an existing email row.

        Marks the row verified if it wasn't already and clears the
        verification-code columns so the cleanup job doesn't drop a
        now-OAuth-verified user.
        """
        await self._db.execute(
            update(User)
            .where(User.id == user.id)
            .values(
                auth_provider=provider,
                provider_subject=subject,
            )
            .execution_options(synchronize_session="fetch")
        )
        await self._db.flush()
        await self._db.refresh(user)
        user = await self._confirm_oauth_email(user)
        return await self._complete_oauth_login(user, share_token, tenant_id, pin)

    async def _register_oauth_user(
        self,
        provider: str,
        subject: str,
        email: str,
        name: str,
        share_token: str | None,
        tenant_id: uuid.UUID | None,
        pin: str | None,
    ) -> tuple[User, RegisterJoinResult]:
        """Path 3 — INSERT a brand-new user with password_hash=NULL.

        If the unique constraint on (auth_provider, provider_subject) trips
        (race with a concurrent OAuth login for the same subject), re-fetch
        and return the winner.
        """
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
