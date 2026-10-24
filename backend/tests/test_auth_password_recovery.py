from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from courtpay.auth.jwt import create_token, verify_token
from courtpay.models.password_reset_token import PasswordResetToken
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.services.auth.service import AuthService
from courtpay.shared.repository import SQLAlchemyRepository


class FakeEmailSender:
    """In-process sender that records what ``send_to`` got called with.

    Mirrors the new ``EmailSender`` ABC surface — the AuthService calls
    ``send_to(to_email, **ctx)`` (rather than the legacy
    ``send_password_reset_email``).
    """

    def __init__(self) -> None:
        self.messages: list[dict[str, str]] = []

    async def build_message(self, *, to_email: str, **ctx):
        from email.message import EmailMessage

        msg = EmailMessage()
        msg["Subject"] = "Reset your password"
        msg["To"] = to_email
        msg.set_content(f"{ctx.get('name', '')}: {ctx.get('reset_url', '')}")
        return msg

    async def send_to(
        self,
        *,
        to_email: str,
        name: str,
        reset_url: str,
    ) -> None:
        self.messages.append(
            {
                "email": to_email,
                "name": name,
                "reset_url": reset_url,
            }
        )


class FailingEmailSender:
    async def build_message(self, *, to_email: str, **ctx):
        from email.message import EmailMessage

        msg = EmailMessage()
        msg["Subject"] = "Reset your password"
        msg["To"] = to_email
        msg.set_content("")
        return msg

    async def send_to(self, *, to_email: str, **ctx) -> None:
        raise RuntimeError("smtp failed")


@pytest.mark.asyncio
class TestAuthPasswordRecoveryService:
    async def test_forgot_password_existing_user_persists_reset_token(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="recover@example.com",
            password="password123",  # pragma: allowlist secret
            name="Recover User",
        )

        dispatch = await service.request_password_reset("recover@example.com")

        result = await db_session.execute(select(PasswordResetToken))
        reset_tokens = list(result.scalars().all())

        assert dispatch is not None
        assert len(reset_tokens) == 1
        assert reset_tokens[0].token_hash
        assert reset_tokens[0].token_hash != dispatch.reset_url.split("token=")[1]
        assert reset_tokens[0].expires_at > datetime.now(timezone.utc).replace(tzinfo=None)
        assert reset_tokens[0].used_at is None
        assert email_sender.messages == []

    async def test_forgot_password_returns_dispatch_without_sending_email(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="dispatch@example.com",
            password="password123",  # pragma: allowlist secret
            name="Dispatch User",
        )

        dispatch = await service.request_password_reset("dispatch@example.com")

        assert dispatch is not None
        assert dispatch.email == "dispatch@example.com"
        assert email_sender.messages == []

    async def test_forgot_password_sends_email_when_dispatch_is_delivered(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="immediate-send@example.com",
            password="password123",  # pragma: allowlist secret
            name="Immediate Send User",
        )

        dispatch = await service.request_password_reset("immediate-send@example.com")
        assert dispatch is not None
        await service.send_password_reset_email(dispatch)

        assert len(email_sender.messages) == 1
        assert email_sender.messages[0]["email"] == "immediate-send@example.com"

    async def test_reset_password_with_valid_token_updates_password_and_consumes_token(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        user, _join_result = await service.register(
            email="reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Reset User",
        )
        login_tokens = await service.login("reset@example.com", "password123")

        dispatch = await service.request_password_reset("reset@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]

        await service.reset_password(reset_token, "new-password123")

        refreshed_user = await repo.get_by_id(user.id)
        assert refreshed_user is not None
        assert refreshed_user.password_version == 1

        with pytest.raises(ValueError, match="Invalid credentials"):
            await service.login("reset@example.com", "password123")

        new_login_tokens = await service.login("reset@example.com", "new-password123")
        access_payload = verify_token(new_login_tokens["access_token"], expected_type="access")
        assert access_payload["password_version"] == 1

        with pytest.raises(ValueError, match="Invalid token"):
            await service.get_current_user(login_tokens["access_token"])

        with pytest.raises(ValueError, match="Invalid refresh token"):
            await service.refresh(login_tokens["refresh_token"])

        result = await db_session.execute(select(PasswordResetToken))
        saved_token = result.scalar_one()
        assert saved_token.used_at is not None

    async def test_reset_password_with_invalid_token_raises(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session, email_sender=FakeEmailSender())

        _user, _join_result = await service.register(
            email="invalid@example.com",
            password="password123",  # pragma: allowlist secret
            name="Invalid Token User",
        )

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password("bad-token", "new-password123")

    async def test_reset_password_with_expired_token_raises(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        user, _join_result = await service.register(
            email="expired@example.com",
            password="password123",  # pragma: allowlist secret
            name="Expired Token User",
        )

        dispatch = await service.request_password_reset("expired@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]

        result = await db_session.execute(select(PasswordResetToken))
        saved_token = result.scalar_one()
        saved_token.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        await db_session.flush()

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(reset_token, "new-password123")

        refreshed_user = await repo.get_by_id(user.id)
        assert refreshed_user is not None
        assert refreshed_user.password_version == 0

    async def test_reset_password_cannot_reuse_consumed_token(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="reuse@example.com",
            password="password123",  # pragma: allowlist secret
            name="Reuse Token User",
        )

        dispatch = await service.request_password_reset("reuse@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]

        await service.reset_password(reset_token, "new-password123")

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(reset_token, "newer-password123")

    async def test_new_reset_request_invalidates_older_reset_token(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="rotate-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Rotate Reset User",
        )

        first_dispatch = await service.request_password_reset("rotate-reset@example.com")
        assert first_dispatch is not None
        first_reset_token = first_dispatch.reset_url.split("token=")[1]

        second_dispatch = await service.request_password_reset("rotate-reset@example.com")
        assert second_dispatch is not None
        second_reset_token = second_dispatch.reset_url.split("token=")[1]

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(first_reset_token, "new-password123")

        await service.reset_password(second_reset_token, "new-password123")

    async def test_successful_reset_invalidates_other_outstanding_reset_tokens(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="multi-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Multi Reset User",
        )

        first_dispatch = await service.request_password_reset("multi-reset@example.com")
        assert first_dispatch is not None
        first_reset_token = first_dispatch.reset_url.split("token=")[1]

        second_dispatch = await service.request_password_reset("multi-reset@example.com")
        assert second_dispatch is not None
        second_reset_token = second_dispatch.reset_url.split("token=")[1]

        await service.reset_password(second_reset_token, "new-password123")

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(first_reset_token, "newer-password123")

    async def test_password_reset_tokens_allow_only_one_active_token_per_user(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session, email_sender=FakeEmailSender())

        user, _join_result = await service.register(
            email="active-token-limit@example.com",
            password="password123",  # pragma: allowlist secret
            name="Active Token Limit User",
        )

        password_reset_repository = SQLAlchemyRepository(PasswordResetToken, db_session)
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        await password_reset_repository.create(
            user_id=user.id,
            token_hash="first-token-hash",
            expires_at=now + timedelta(minutes=30),
            used_at=None,
        )

        with pytest.raises(IntegrityError):
            await password_reset_repository.create(
                user_id=user.id,
                token_hash="second-token-hash",
                expires_at=now + timedelta(minutes=30),
                used_at=None,
            )

        await db_session.rollback()

    async def test_forgot_password_keeps_existing_active_token_on_unique_conflict(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="conflict-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Conflict Reset User",
        )

        dispatch = await service.request_password_reset("conflict-reset@example.com")
        assert dispatch is not None
        original_reset_token = dispatch.reset_url.split("token=")[1]
        original_create = service._password_reset_repository.create

        async def create_and_fail(**kwargs):
            await original_create(**kwargs)
            raise IntegrityError("statement", {}, Exception("duplicate active token"))

        service._password_reset_repository.create = create_and_fail

        dispatch = await service.request_password_reset("conflict-reset@example.com")

        result = await db_session.execute(select(PasswordResetToken))
        reset_tokens = list(result.scalars().all())
        active_tokens = [token for token in reset_tokens if token.used_at is None]

        assert dispatch is None
        assert len(email_sender.messages) == 0
        assert len(active_tokens) == 1

        await service.reset_password(original_reset_token, "new-password123")

    async def test_forgot_password_reraises_unrelated_integrity_error(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session, email_sender=FakeEmailSender())

        _user, _join_result = await service.register(
            email="integrity-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Integrity Reset User",
        )

        async def create_and_fail(**kwargs):
            raise IntegrityError("statement", {}, Exception("foreign key failed"))

        service._password_reset_repository.create = create_and_fail

        with pytest.raises(IntegrityError):
            dispatch = await service.request_password_reset("integrity-reset@example.com")

    async def test_restore_password_reset_after_failed_delivery_restores_previous_token(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="restore-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Restore Reset User",
        )

        first_dispatch = await service.request_password_reset("restore-reset@example.com")
        assert first_dispatch is not None
        await service.send_password_reset_email(first_dispatch)
        first_reset_token = first_dispatch.reset_url.split("token=")[1]

        second_dispatch = await service.request_password_reset("restore-reset@example.com")
        assert second_dispatch is not None

        await service.restore_password_reset_after_failed_delivery(second_dispatch)

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(second_dispatch.reset_url.split("token=")[1], "new-password123")

        await service.reset_password(first_reset_token, "new-password123")

    async def test_change_password_invalidates_outstanding_reset_tokens(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        user, _join_result = await service.register(
            email="change-password-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Change Password Reset User",
        )

        dispatch = await service.request_password_reset("change-password-reset@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]

        await service.change_password(user.id, "password123", "new-password123")

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(reset_token, "newer-password123")

    async def test_reset_password_uses_atomic_password_version_increment(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        user, _join_result = await service.register(
            email="atomic-version-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Atomic Version Reset User",
        )

        dispatch = await service.request_password_reset("atomic-version-reset@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]

        original_execute = db_session.execute
        triggered = False

        async def execute_and_bump(*args, **kwargs):
            nonlocal triggered
            statement = args[0]
            if not triggered and "UPDATE users SET password_hash" in str(statement):
                triggered = True
                await original_execute(
                    update(User)
                    .where(User.id == user.id)
                    .values(password_version=User.password_version + 1)
                )
            return await original_execute(*args, **kwargs)

        db_session.execute = execute_and_bump

        with pytest.raises(ValueError, match="Invalid or expired reset token"):
            await service.reset_password(reset_token, "new-password123")

        refreshed_user = await repo.get_by_id(user.id)
        assert refreshed_user is not None
        assert refreshed_user.password_version == 1

    async def test_change_password_uses_compare_and_swap_password_hash_guard(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session, email_sender=FakeEmailSender())

        user, _join_result = await service.register(
            email="atomic-version-change@example.com",
            password="password123",  # pragma: allowlist secret
            name="Atomic Version Change User",
        )

        original_execute = db_session.execute
        triggered = False

        async def execute_and_replace_password(*args, **kwargs):
            nonlocal triggered
            statement = args[0]
            if not triggered and "UPDATE users SET password_hash" in str(statement):
                triggered = True
                await original_execute(
                    update(User)
                    .where(User.id == user.id)
                    .values(
                        password_hash="concurrent-password-hash",  # pragma: allowlist secret
                        password_version=User.password_version + 1,
                    )
                )
            return await original_execute(*args, **kwargs)

        db_session.execute = execute_and_replace_password

        with pytest.raises(ValueError, match="Invalid current password"):
            await service.change_password(user.id, "password123", "new-password123")

        refreshed_user = await repo.get_by_id(user.id)
        assert refreshed_user is not None
        assert refreshed_user.password_version == 1

    async def test_reset_password_claims_token_before_password_update(self, db_session):
        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)

        _user, _join_result = await service.register(
            email="atomic-reset@example.com",
            password="password123",  # pragma: allowlist secret
            name="Atomic Reset User",
        )

        dispatch = await service.request_password_reset("atomic-reset@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]

        original_execute = db_session.execute
        nested_error: Exception | None = None
        triggered = False

        async def execute_and_retry(*args, **kwargs):
            nonlocal nested_error, triggered
            statement = args[0]
            if not triggered and "UPDATE users SET password_hash" in str(statement):
                triggered = True
                try:
                    await service.reset_password(reset_token, "nested-password123")
                except Exception as exc:  # pragma: no branch - test captures exact error below
                    nested_error = exc
            return await original_execute(*args, **kwargs)

        db_session.execute = execute_and_retry

        await service.reset_password(reset_token, "new-password123")

        assert isinstance(nested_error, ValueError)
        assert str(nested_error) == "Invalid or expired reset token"


@pytest.mark.asyncio
class TestAuthPasswordRecoveryRouter:
    async def test_forgot_password_endpoint_runs_post_commit_email_delivery(
        self,
        db_session,
    ):
        from courtpay.database import get_db
        from courtpay.main import app
        from courtpay.routers.auth import get_auth_service

        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)
        _user, _join_result = await service.register(
            email="route-existing@example.com",
            password="password123",  # pragma: allowlist secret
            name="Route Existing User",
        )

        async def override_get_db():
            try:
                yield db_session
                await db_session.commit()
                post_commit_tasks = list(db_session.info.pop("post_commit_tasks", []))
                for task in post_commit_tasks:
                    try:
                        await task()
                    except Exception:
                        continue
            except Exception:
                await db_session.rollback()
                raise

        async def override_get_auth_service() -> AuthService:
            return service

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_auth_service] = override_get_auth_service

        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/auth/forgot-password",
                    json={"email": "route-existing@example.com"},
                )

            assert response.status_code == 202
            assert response.json()["message"]
            assert len(email_sender.messages) == 1

            result = await db_session.execute(select(PasswordResetToken))
            reset_tokens = list(result.scalars().all())

            assert len(reset_tokens) == 1
            assert reset_tokens[0].used_at is None
        finally:
            app.dependency_overrides.clear()

    async def test_forgot_password_endpoint_returns_202_for_unknown_email(
        self,
        db_session,
    ):
        from courtpay.database import get_db
        from courtpay.main import app

        async def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/auth/forgot-password",
                    json={"email": "missing@example.com"},
                )

            assert response.status_code == 202
            assert response.json()["message"]
        finally:
            app.dependency_overrides.clear()

    async def test_old_access_token_is_rejected_on_shared_dependency_route(
        self,
        db_session,
    ):
        from courtpay.database import get_db
        from courtpay.main import app
        from courtpay.services.tenants.service import TenantService

        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)
        user, _join_result = await service.register(
            email="shared-route@example.com",
            password="password123",  # pragma: allowlist secret
            name="Shared Route User",
        )
        tokens = await service.login("shared-route@example.com", "password123")

        tenant_service = TenantService(db_session)
        await tenant_service.create(user.id, "Recovery Club")

        dispatch = await service.request_password_reset("shared-route@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]
        await service.reset_password(reset_token, "new-password123")

        async def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get(
                    "/api/tenants",
                    headers={"Authorization": f"Bearer {tokens['access_token']}"},
                )

            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    async def test_old_access_token_is_rejected_on_tenant_member_route(
        self,
        db_session,
    ):
        from courtpay.database import get_db
        from courtpay.main import app
        from courtpay.services.tenants.service import TenantService

        repo = SQLAlchemyRepository(User, db_session)
        email_sender = FakeEmailSender()
        service = AuthService(repo, db_session, email_sender=email_sender)
        user, _join_result = await service.register(
            email="tenant-member-route@example.com",
            password="password123",  # pragma: allowlist secret
            name="Tenant Member Route User",
        )
        tokens = await service.login("tenant-member-route@example.com", "password123")

        tenant_service = TenantService(db_session)
        tenant = await tenant_service.create(user.id, "Recovery Club")

        dispatch = await service.request_password_reset("tenant-member-route@example.com")
        assert dispatch is not None
        reset_token = dispatch.reset_url.split("token=")[1]
        await service.reset_password(reset_token, "new-password123")

        async def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get(
                    f"/api/activity/{tenant.id}",
                    headers={"Authorization": f"Bearer {tokens['access_token']}"},
                )

            assert response.status_code == 401
        finally:
            app.dependency_overrides.clear()

    async def test_legacy_access_token_is_accepted_on_tenant_member_route(
        self,
        db_session,
    ):
        from courtpay.database import get_db
        from courtpay.main import app
        from courtpay.services.tenants.service import TenantService

        repo = SQLAlchemyRepository(User, db_session)
        service = AuthService(repo, db_session, email_sender=FakeEmailSender())
        user, _join_result = await service.register(
            email="legacy-tenant-member@example.com",
            password="password123",  # pragma: allowlist secret
            name="Legacy Tenant Member User",
        )
        legacy_access_token = create_token(str(user.id))

        tenant_service = TenantService(db_session)
        tenant = await tenant_service.create(user.id, "Recovery Club")

        async def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db

        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get(
                    f"/api/activity/{tenant.id}",
                    headers={"Authorization": f"Bearer {legacy_access_token}"},
                )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()
