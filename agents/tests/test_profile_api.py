"""Tests for user-facing memory API (GET/POST/DELETE/PATCH /api/v1/profile)."""
from __future__ import annotations

import time
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import settings
from app.routers import profile as profile_router
from app.routers.profile import _rate_buckets


def _token_for(user_uuid: uuid.UUID) -> str:
    return jwt.encode(
        {"sub": str(user_uuid)},
        settings.JWT_SECRET,
        algorithm="HS256",
    )


@pytest.fixture(autouse=True)
def _clear_rate_buckets():
    """Reset in-process rate-limit state between tests."""
    _rate_buckets.clear()
    yield
    _rate_buckets.clear()


@pytest.fixture
def app(tmp_path: Path):
    """FastAPI app with profile router + an isolated FileUserProfileStore."""
    app = FastAPI()
    app.include_router(profile_router.router)

    fake_store = MagicMock()
    fake_store.notes_data = []  # list[MemoryNote]
    fake_store.lessons_data = []
    fake_store.scalars = {}  # type: dict[str, Any]

    async def _get(uid):
        from cortexmem.profile_store import UserSkillProfile
        return UserSkillProfile(
            notes=list(fake_store.notes_data),
            learned_lessons=list(fake_store.lessons_data),
        )

    async def _upsert_note(uid, note):
        from cortexmem.profile_store import UserSkillProfile
        # replace by (kind, name) or append
        key = f"{note.kind}::{note.name}"
        replaced = False
        for i, n in enumerate(fake_store.notes_data):
            if f"{n.kind}::{n.name}" == key and n.is_active():
                fake_store.notes_data[i] = note
                replaced = True
                break
        if not replaced:
            fake_store.notes_data.append(note)
        return await _get(uid)

    async def _soft_delete(uid, note_id):
        for n in fake_store.notes_data:
            if n.id == note_id:
                from datetime import datetime, timezone
                n.valid_to = datetime.now(timezone.utc)
                n.importance = 0.0
        return await _get(uid)

    async def _add_lesson(uid, lesson, max_lessons=15):
        if lesson and lesson not in fake_store.lessons_data:
            fake_store.lessons_data.insert(0, lesson)
            fake_store.lessons_data[:] = fake_store.lessons_data[:max_lessons]
        return await _get(uid)

    async def _remove_lesson(uid, lesson):
        fake_store.lessons_data[:] = [l for l in fake_store.lessons_data if l != lesson]
        return await _get(uid)

    async def _patch(uid, updates):
        from cortexmem.profile_store import UserSkillProfile
        cur = await _get(uid)
        data = cur.model_dump()
        for k, v in updates.items():
            if v is None:
                data.pop(k, None)
            else:
                data[k] = v
        return UserSkillProfile.model_validate(data)

    fake_store.get = AsyncMock(side_effect=_get)
    fake_store.upsert_note = AsyncMock(side_effect=_upsert_note)
    fake_store.soft_delete_note = AsyncMock(side_effect=_soft_delete)
    fake_store.add_lesson = AsyncMock(side_effect=_add_lesson)
    fake_store.remove_lesson = AsyncMock(side_effect=_remove_lesson)

    async def _patch_with_persist(uid, updates):
        from cortexmem.profile_store import UserSkillProfile
        cur = await _get(uid)
        data = cur.model_dump()
        for k, v in updates.items():
            if v is None:
                data.pop(k, None)
            else:
                data[k] = v
        out = UserSkillProfile.model_validate(data)
        # Persist scalar changes back to fake state
        if "preferred_language" in updates:
            fake_store.scalars["preferred_language"] = updates["preferred_language"]
        if "qr_compact_mode" in updates:
            fake_store.scalars["qr_compact_mode"] = updates["qr_compact_mode"]
        if "auto_settle_after_close" in updates:
            fake_store.scalars["auto_settle_after_close"] = updates["auto_settle_after_close"]
        return out

    fake_store.patch = AsyncMock(side_effect=_patch_with_persist)

    async def _get_with_persist(uid):
        from cortexmem.profile_store import UserSkillProfile
        scalars = dict(fake_store.scalars or {})
        return UserSkillProfile(
            notes=list(fake_store.notes_data),
            learned_lessons=list(fake_store.lessons_data),
            **scalars,
        )

    fake_store.get = AsyncMock(side_effect=_get_with_persist)

    with patch("app.routers.profile.get_profile_store", return_value=fake_store):
        app.state.fake_store = fake_store
        yield app


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def user_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def auth_headers(user_id) -> dict:
    return {"Authorization": f"Bearer {_token_for(user_id)}"}


# ── GET /v1/profile ──────────────────────────────────────────────────────────


def test_get_profile_unauthenticated_returns_401(client):
    res = client.get("/v1/profile")
    assert res.status_code in (401, 403)


def test_get_profile_returns_empty_profile(client, app, auth_headers):
    res = client.get("/v1/profile", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["preferred_language"] == "vi"
    assert body["notes"] == []
    assert body["learned_lessons"] == []


def test_get_profile_serializes_notes(client, app, user_id, auth_headers):
    from cortexmem.profile_store import MemoryNote
    note = MemoryNote(kind="person", name="alice", content="Often pays")
    app.state.fake_store.notes_data.append(note)
    res = client.get("/v1/profile", headers=auth_headers)
    assert res.status_code == 200
    notes = res.json()["notes"]
    assert len(notes) == 1
    assert notes[0]["name"] == "alice"
    assert notes[0]["is_active"] is True


# ── POST /v1/profile/notes ───────────────────────────────────────────────────


def test_add_note_creates_new_note(client, app, user_id, auth_headers):
    res = client.post(
        "/v1/profile/notes",
        headers=auth_headers,
        json={"kind": "preference", "name": "language", "content": "I prefer Vietnamese", "importance": 0.7},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["name"] == "language"
    assert body["kind"] == "preference"
    assert body["user_id_supplied"] is True


def test_add_note_rejects_invalid_kind(client, app, user_id, auth_headers):
    res = client.post(
        "/v1/profile/notes",
        headers=auth_headers,
        json={"kind": "bogus", "name": "x"},
    )
    assert res.status_code == 422


def test_add_note_requires_auth(client):
    res = client.post(
        "/v1/profile/notes",
        json={"kind": "person", "name": "x"},
    )
    assert res.status_code in (401, 403)


# ── DELETE /v1/profile/notes/{id} ────────────────────────────────────────────


def test_delete_note_soft_deletes(client, app, user_id, auth_headers):
    from cortexmem.profile_store import MemoryNote
    note = MemoryNote(kind="person", name="alice", content="x")
    app.state.fake_store.notes_data.append(note)
    res = client.delete(f"/v1/profile/notes/{note.id}", headers=auth_headers)
    assert res.status_code == 204
    assert note.is_active() is False


def test_delete_note_404_when_not_found(client, user_id, auth_headers):
    res = client.delete(f"/v1/profile/notes/{uuid.uuid4().hex}", headers=auth_headers)
    assert res.status_code == 404


def test_delete_note_rejects_invalid_uuid(client, user_id, auth_headers):
    res = client.delete("/v1/profile/notes/not-a-uuid", headers=auth_headers)
    assert res.status_code == 400


# ── DELETE /v1/profile/lessons/{idx} ────────────────────────────────────────


def test_delete_lesson_by_index(client, app, user_id, auth_headers):
    app.state.fake_store.lessons_data[:] = ["lesson_a", "lesson_b", "lesson_c"]
    res = client.delete("/v1/profile/lessons/1", headers=auth_headers)
    assert res.status_code == 204
    assert app.state.fake_store.lessons_data == ["lesson_a", "lesson_c"]


def test_delete_lesson_404_on_out_of_range(client, user_id, auth_headers):
    res = client.delete("/v1/profile/lessons/99", headers=auth_headers)
    assert res.status_code == 404


# ── PATCH /v1/profile/scalars ────────────────────────────────────────────────


def test_patch_scalars_updates_language(client, user_id, auth_headers):
    res = client.patch(
        "/v1/profile/scalars",
        headers=auth_headers,
        json={"preferred_language": "en"},
    )
    assert res.status_code == 200
    assert res.json()["preferred_language"] == "en"


def test_patch_scalars_rejects_empty(client, user_id, auth_headers):
    res = client.patch("/v1/profile/scalars", headers=auth_headers, json={})
    assert res.status_code == 400


# ── rate limiting ────────────────────────────────────────────────────────────


def test_rate_limit_returns_429(client, user_id, auth_headers):
    # Exhaust the bucket (10 allowed)
    for _ in range(10):
        client.get("/v1/profile", headers=auth_headers)
    # 11th should 429
    res = client.get("/v1/profile", headers=auth_headers)
    assert res.status_code == 429
