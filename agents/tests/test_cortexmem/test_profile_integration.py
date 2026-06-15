"""Integration tests: UserProfileStore ↔ loop._inject_memory_context ↔ reflection write-back.

Covers the Hermes USER.md analog path: profile is read on session start,
rendered into agent instructions, and counters are bumped after successful runs.
"""
import uuid
from pathlib import Path
from typing import Any

import pytest

from cortexmem.profile_store import (
    CounterEntry,
    FileUserProfileStore,
    UserSkillProfile,
)
from app.agent.execution.loop import _inject_memory_context, _apply_memory_instruction
from app.agent.execution.reflection import _write_back_profile


def _user_id() -> str:
    return str(uuid.uuid4())


class _FakeAgent:
    """Minimal duck-typed agent for loop/reflection tests."""

    def __init__(
        self,
        *,
        user_id: str,
        tenant_id: str | None = None,
        member_id: str | None = None,
        profile_store: FileUserProfileStore | None = None,
        memory_manager: Any = None,
    ) -> None:
        self.session_state = {
            "tenant_id": tenant_id or str(uuid.uuid4()),
            "member_id": member_id or str(uuid.uuid4()),
            "user_id": user_id,
        }
        self.context = {
            "memory_manager": memory_manager,
            "profile_store": profile_store,
            "user_id": user_id,
        }
        self.instructions: list[str] = ["BASE"]
        self._base_instructions: list[str] = ["BASE"]


@pytest.mark.asyncio
async def test_inject_memory_context_renders_profile_block(tmp_path: Path):
    user_id = _user_id()
    store = FileUserProfileStore(tmp_path)
    await store.save(
        user_id,
        UserSkillProfile(
            preferred_language="vi",
            default_paid_by_name="Alice",
            common_participants=[CounterEntry(name="Bob", count=4)],
        ),
    )
    agent = _FakeAgent(user_id=user_id, profile_store=store)
    state: dict[str, Any] = {}

    await _inject_memory_context(agent, "tao booking moi", state)

    # Last instruction appended should be the profile block (rendered first).
    last = agent.instructions[-1]
    assert "## User Skill Profile" in last
    assert "Alice" in last
    assert "Bob (4)" in last
    # Stashed in session_state for later inspection.
    assert state["user_profile"]["default_paid_by_name"] == "Alice"


@pytest.mark.asyncio
async def test_inject_memory_context_handles_missing_profile_store(tmp_path: Path):
    agent = _FakeAgent(user_id=_user_id(), profile_store=None)
    state: dict[str, Any] = {}

    await _inject_memory_context(agent, "x", state)

    # No profile block injected, no crash.
    assert state.get("user_profile") is None
    # Instructions should remain at base since memory_manager is also None.
    assert agent.instructions == ["BASE"]


@pytest.mark.asyncio
async def test_inject_memory_context_skips_profile_when_user_id_missing(tmp_path: Path):
    """A member without an authenticated user_id should not crash the run."""
    store = FileUserProfileStore(tmp_path)
    agent = _FakeAgent(user_id="", profile_store=store)
    state: dict[str, Any] = {}

    await _inject_memory_context(agent, "x", state)

    # No crash, no profile block, no stashed state.
    assert state.get("user_profile") is None


@pytest.mark.asyncio
async def test_write_back_profile_bumps_counters_on_success(tmp_path: Path):
    user_id = _user_id()
    store = FileUserProfileStore(tmp_path)
    agent = _FakeAgent(user_id=user_id, profile_store=store)

    tool_summary = [
        {
            "name": "create_expense",
            "args": {
                "paid_by_name": "Alice",
                "category": "booking",
                "participant_names": ["Bob", "Charlie"],
            },
            "success": True,
        },
        {
            "name": "create_expense",
            "args": {"paid_by_name": "Alice", "category": "booking"},
            "success": True,
        },
        {"name": "remove_member", "args": {}, "success": True},  # ignored
        {
            "name": "create_expense",
            "args": {"paid_by_name": "Alice"},
            "success": False,
        },  # ignored
    ]

    await _write_back_profile(agent, tool_summary)

    profile = await store.get(user_id)
    payer_count = next(c.count for c in profile.common_participants if c.name == "Alice")
    bob_count = next(c.count for c in profile.common_participants if c.name == "Bob")
    charlie_count = next(c.count for c in profile.common_participants if c.name == "Charlie")
    booking_count = next(c.count for c in profile.common_categories if c.name == "booking")
    assert payer_count == 2
    assert bob_count == 1
    assert charlie_count == 1
    assert booking_count == 2


@pytest.mark.asyncio
async def test_write_back_profile_swallows_errors(tmp_path: Path):
    """Profile learning must never break the agent run."""
    user_id = _user_id()
    store = FileUserProfileStore(tmp_path)
    agent = _FakeAgent(user_id=user_id, profile_store=store)

    # Point the store at an unwritable path to force failure.
    (tmp_path / f"{user_id}.json").write_text("garbage")

    tool_summary = [
        {
            "name": "create_expense",
            "args": {"paid_by_name": "Alice", "category": "booking"},
            "success": True,
        },
    ]
    # Corrupt file makes save() raise. We must not propagate.
    await _write_back_profile(agent, tool_summary)


def test_apply_memory_instruction_orders_profile_first():
    agent = _FakeAgent(user_id=_user_id())
    ctx = {"personalized_facts": ["fact-1"], "similar_episodes": [], "relevant_skills": []}
    _apply_memory_instruction(
        agent,
        ctx,
        profile_block="## User Skill Profile (learned)\n- Language: vi",
    )
    # Profile block is appended first into the appended block, then cortexmem facts.
    # So when we look at the final appended instruction (joined), profile is the first section.
    last = agent.instructions[-1]
    profile_pos = last.find("## User Skill Profile")
    fact_pos = last.find("fact-1")
    assert profile_pos != -1 and fact_pos != -1
    assert profile_pos < fact_pos, "profile block must come before cortexmem facts"
