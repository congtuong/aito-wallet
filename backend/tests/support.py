"""Shared helpers for the backend test suite.

Test-support code that more than one test file needs lives here, so the
same implementation is not copy-pasted into every file.
"""

from __future__ import annotations

from typing import Any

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
