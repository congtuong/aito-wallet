"""Fixtures for the live-stack e2e suite.

The suite talks to a running dev stack over HTTP. Every fixture is
skipped silently when the stack is unreachable only through an explicit
assertion, so a misconfigured run fails loudly instead of passing
vacuously.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, Iterator

import httpx
import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from e2e.support import (  # noqa: E402
    BASE_URL,
    LiveDatabase,
    Seeder,
    read_verification_code,
)

pytestmark = pytest.mark.e2e


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Tag every test in this suite with the ``e2e`` marker."""
    for item in items:
        item.add_marker(pytest.mark.e2e)


@pytest.fixture(scope="session")
def base_url() -> str:
    """Base URL of the live API."""
    return BASE_URL


@pytest.fixture(scope="session")
def api_client() -> Iterator[httpx.Client]:
    """HTTP client pointed at the live API."""
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        yield client


@pytest.fixture(scope="session", autouse=True)
def live_stack_is_up(api_client: httpx.Client) -> None:
    """Fail fast (and clearly) when the dev stack is not running."""
    try:
        response = api_client.get("/health")
    except httpx.HTTPError as exc:
        pytest.fail(f"Live stack not reachable at {BASE_URL}: {exc}")
    assert response.status_code == 200, (
        f"Live stack health check failed at {BASE_URL}: {response.text}"
    )


@pytest.fixture(scope="session")
def database() -> LiveDatabase:
    """Direct database access used for seeding and assertions."""
    return LiveDatabase()


@pytest.fixture()
def seeder(database: LiveDatabase) -> Iterator[Seeder]:
    """Seed rows for one test and remove them afterwards."""
    seeder = Seeder(database)
    try:
        yield seeder
    finally:
        seeder.cleanup()


@pytest.fixture(scope="session")
def code_reader() -> Callable[[str], str]:
    """Read the 6-digit email verification code out of the compose logs."""
    return read_verification_code
