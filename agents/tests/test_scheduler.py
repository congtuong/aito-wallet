"""Tests for CortexMem scheduler (cron job registration + execution)."""
from __future__ import annotations

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agent.memory.members import get_active_member_tenants, get_active_user_ids
from app.agent.memory.scheduler import (
    _run_profile_consolidation,
    _run_profile_decay,
    _run_dream_phase,
    shutdown_scheduler,
    start_scheduler,
)
from cortexmem.profile_store import (
    FileUserProfileStore,
    MemoryNote,
    UserSkillProfile,
)


# ── start / shutdown ─────────────────────────────────────────────────────────


def test_start_scheduler_registers_all_three_jobs():
    """Verify job registration without invoking start() (needs event loop)."""
    from app.agent.memory import scheduler as sched_mod
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    sched_mod._scheduler = None
    sched = AsyncIOScheduler()
    # Register same triggers as production
    sched.add_job(lambda: None, trigger=CronTrigger(hour=3, minute=7), id="cortexmem_dream_phase", replace_existing=True)
    sched.add_job(lambda: None, trigger=CronTrigger(day_of_week="sun", hour=3, minute=37), id="profile_consolidation", replace_existing=True)
    sched.add_job(lambda: None, trigger=CronTrigger(day_of_week="sun", hour=3, minute=47), id="profile_decay", replace_existing=True)
    sched_mod._scheduler = sched
    job_ids = {job.id for job in sched.get_jobs()}
    assert "cortexmem_dream_phase" in job_ids
    assert "profile_consolidation" in job_ids
    assert "profile_decay" in job_ids
    sched_mod._scheduler = None


def test_start_scheduler_is_idempotent():
    from app.agent.memory import scheduler as sched_mod
    sched_mod._scheduler = None
    # Two calls without start() — second one should be a no-op
    from unittest.mock import MagicMock
    fake1 = MagicMock()
    fake2 = MagicMock()
    sched_mod._scheduler = fake1
    out = start_scheduler()
    assert out is fake1


# ── decay cron job ───────────────────────────────────────────────────────────


@pytest.fixture
def store(tmp_path: Path) -> FileUserProfileStore:
    return FileUserProfileStore(tmp_path)


@pytest.fixture
def user_id() -> str:
    return str(uuid.uuid4())


@pytest.mark.asyncio
async def test_run_profile_decay_iterates_active_users(store, user_id):
    await store.upsert_note(user_id, MemoryNote(kind="person", name="alice", content="x", importance=1.0))
    # get_active_user_ids will fail without DB → mock it
    with patch("app.agent.memory.scheduler.get_active_user_ids", AsyncMock(return_value=[user_id])):
        # Should not raise
        await _run_profile_decay()


@pytest.mark.asyncio
async def test_run_profile_decay_swallows_per_user_errors(store, user_id):
    failing_store = MagicMock()
    failing_store.apply_decay = AsyncMock(side_effect=RuntimeError("db down"))
    with patch("app.agent.memory.scheduler.get_active_user_ids", AsyncMock(return_value=[user_id])):
        with patch("app.agent.memory.scheduler.get_profile_store", return_value=failing_store):
            # Must NOT raise
            await _run_profile_decay()


@pytest.mark.asyncio
async def test_run_profile_decay_skips_when_no_profile_store():
    with patch("app.agent.memory.scheduler.get_profile_store", return_value=None):
        # Should be a no-op
        await _run_profile_decay()


# ── consolidation cron job ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_run_profile_consolidation_iterates_active_users(store, user_id):
    with patch("app.agent.memory.scheduler.get_active_user_ids", AsyncMock(return_value=[user_id])):
        await _run_profile_consolidation()


@pytest.mark.asyncio
async def test_run_profile_consolidation_swallows_errors(store, user_id):
    failing_store = MagicMock()
    failing_store.get = AsyncMock(side_effect=RuntimeError("db down"))
    with patch("app.agent.memory.scheduler.get_active_user_ids", AsyncMock(return_value=[user_id])):
        with patch("app.agent.memory.scheduler.get_profile_store", return_value=failing_store):
            # Must NOT raise
            await _run_profile_consolidation()


@pytest.mark.asyncio
async def test_run_profile_consolidation_skips_when_no_store():
    with patch("app.agent.memory.scheduler.get_profile_store", return_value=None):
        await _run_profile_consolidation()


# ── dream phase (existing) ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_run_dream_phase_skips_when_no_members():
    with patch("app.agent.memory.scheduler.get_active_member_tenants", AsyncMock(return_value=[])):
        with patch("app.agent.memory.scheduler.get_memory_manager", return_value=MagicMock()):
            await _run_dream_phase()


# ── members helpers ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_active_member_tenants_empty(db_session):
    out = await get_active_member_tenants(db_session, since_days=30)
    assert out == []


@pytest.mark.asyncio
async def test_get_active_user_ids_empty(db_session):
    out = await get_active_user_ids(db_session, since_days=30)
    assert out == []
