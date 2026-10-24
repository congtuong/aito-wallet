"""Tests for /api/v1/preferences router.

Covers the slim scalar-only surface that replaced /api/v1/profile after the
agno 3.x `learning=True` migration. Notes / lessons / counter entries were
removed; only the per-user scalars remain.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from courtpay_agents.auth import get_current_user
from courtpay_agents.routers import preferences


@pytest.fixture
def app(user_id):
    """FastAPI app with the preferences router + an auth override."""
    app = FastAPI()
    app.include_router(preferences.router, prefix="/api")

    async def fake_current_user():
        return {"user_id": user_id}

    app.dependency_overrides[get_current_user] = fake_current_user
    return app


@pytest.fixture
def client(app):
    return TestClient(app)


# ---- GET ----


def test_get_preferences_returns_defaults_for_new_user(client, user_id):
    res = client.get("/api/v1/preferences")
    assert res.status_code == 200
    body = res.json()
    assert body["user_id"] == str(user_id)
    assert body["preferred_language"] == "vi"
    assert body["last_used_bank_config_id"] is None
    assert body["auto_settle_after_close"] is True
    assert body["auto_settle_samples"] == 0
    assert body["auto_settle_accepts"] == 0
    assert body["qr_compact_mode"] is False


def test_get_preferences_returns_persisted_state(client, user_id):
    # PATCH first to create + update the row
    bank = str(uuid.uuid4())
    patch = client.patch(
        "/api/v1/preferences",
        json={
            "preferred_language": "en",
            "last_used_bank_config_id": bank,
            "auto_settle_after_close": False,
            "qr_compact_mode": True,
        },
    )
    assert patch.status_code == 200

    get = client.get("/api/v1/preferences")
    assert get.status_code == 200
    body = get.json()
    assert body["preferred_language"] == "en"
    assert body["last_used_bank_config_id"] == bank
    assert body["auto_settle_after_close"] is False
    assert body["qr_compact_mode"] is True


# ---- PATCH ----


def test_patch_preferences_partial_update(client):
    patch = client.patch(
        "/api/v1/preferences",
        json={"preferred_language": "en"},
    )
    assert patch.status_code == 200
    body = patch.json()
    assert body["preferred_language"] == "en"
    # Other fields keep defaults
    assert body["auto_settle_after_close"] is True
    assert body["qr_compact_mode"] is False


def test_patch_preferences_empty_body_returns_current_state(client):
    # Create a row by patching once
    client.patch("/api/v1/preferences", json={"qr_compact_mode": True})
    # Empty body should be a no-op that still returns the current state
    res = client.patch("/api/v1/preferences", json={})
    assert res.status_code == 200
    assert res.json()["qr_compact_mode"] is True


def test_patch_preferences_rejects_invalid_language(client):
    res = client.patch(
        "/api/v1/preferences",
        json={"preferred_language": "fr"},
    )
    assert res.status_code == 422


def test_patch_preferences_accepts_none_to_clear_bank_config(client):
    bank = str(uuid.uuid4())
    client.patch(
        "/api/v1/preferences",
        json={"last_used_bank_config_id": bank},
    )
    res = client.patch(
        "/api/v1/preferences",
        json={"last_used_bank_config_id": None},
    )
    assert res.status_code == 200
    assert res.json()["last_used_bank_config_id"] is None


# ---- Auth ----


def test_preferences_requires_authentication():
    """No auth override → 401 from get_current_user's JWT requirement."""
    app = FastAPI()
    app.include_router(preferences.router, prefix="/api")
    client = TestClient(app)
    res = client.get("/api/v1/preferences")
    assert res.status_code in (401, 403)
