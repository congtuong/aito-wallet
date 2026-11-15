"""Shared helpers for the backend test suite.

Test-support code that more than one test file needs lives here, so the
same implementation is not copy-pasted into every file.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import datetime
from typing import Any
from unittest.mock import patch

from sqlalchemy.ext.asyncio import AsyncSession


def make_db_override(db_session: AsyncSession):
    """The app's ``get_db`` dependency, pointed at the test session.

    One implementation for every test that needs the app to talk to the
    test database instead of a real one:

        app.dependency_overrides[get_db] = make_db_override(db_session)

    Returning the function (rather than registering it) lets the test
    decide when the override is installed and when it is removed.
    """
    from courtpay.database import get_db
    from courtpay.main import app

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    return override_get_db


def make_tenant_member_override(member: Any):
    """A ``get_tenant_member`` override that always resolves to ``member``."""
    from courtpay.shared.dependencies import get_tenant_member

    async def override_get_tenant_member(*args: Any, **kwargs: Any):
        return member

    return get_tenant_member, override_get_tenant_member


async def link_member_account(
    db_session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    name: str,
    email: str | None = None,
    telegram_chat_id: str | None = "123456",
    notify_telegram: bool = True,
    notify_email: bool = True,
):
    """Create a linked account and its tenant member in one call.

    Most notification tests need a recipient whose Telegram/email channels are
    actually reachable; a bare ``TenantMember`` is a ghost and only gets
    in-app. This helper keeps the two rows and the Telegram link consistent.
    """
    from courtpay.models.agents import TelegramLink
    from courtpay.models.tenant_member import TenantMember
    from courtpay.models.user import User

    user = User(
        id=uuid.uuid4(),
        email=email or f"{member_id}@example.com",
        name=name,
        notify_telegram=notify_telegram,
        notify_email=notify_email,
    )
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        user_id=user.id,
        name=name,
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([user, member])
    if telegram_chat_id is not None:
        db_session.add(
            TelegramLink(
                user_id=user.id,
                telegram_chat_id=telegram_chat_id,
                telegram_user_id=telegram_chat_id,
            )
        )
    await db_session.flush()
    return user, member


@contextmanager
def reachable_channels(*, telegram: bool = True, email: bool = True):
    """Make Telegram/email look configured for the duration of a test."""
    from courtpay.services.notifications import preferences as pref_module

    with (
        patch.object(
            pref_module.settings,
            "TELEGRAM_BOT_TOKEN",
            "test-bot-token" if telegram else None,
        ),
        patch.object(pref_module.settings, "EMAIL_ENABLED", email),
        patch.object(
            pref_module.settings,
            "SMTP_HOST",
            "smtp.test" if email else None,
        ),
    ):
        yield
