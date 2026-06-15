"""Integration test: retry hook re-executes tools with LLM-corrected args."""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agent.execution.interceptor import (
    _maybe_retry_with_lesson,
    intercept_tool_result,
)
from cortexmem.profile_store import (
    FileUserProfileStore,
    MemoryNote,
    UserSkillProfile,
)


@pytest.fixture
def store(tmp_path: Path) -> FileUserProfileStore:
    return FileUserProfileStore(tmp_path)


@pytest.fixture
def user_id() -> str:
    return str(uuid.uuid4())


def _make_agent(user_id: str, profile_store, learned_lessons=None) -> MagicMock:
    a = MagicMock()
    a.session_state = {"retry_used": False}
    a.context = {"user_id": user_id, "profile_store": profile_store}
    return a


# ── _maybe_retry_with_lesson unit-ish tests ──────────────────────────────────


@pytest.mark.asyncio
async def test_retry_skipped_when_disabled_in_settings(store, user_id):
    agent = _make_agent(user_id, store)
    fail_result = {"success": False, "message": "validation: x required"}

    with patch("app.agent.execution.interceptor.settings") as mock_settings:
        mock_settings.ENABLE_LESSON_RETRY = False
        out = await _maybe_retry_with_lesson("create_expense", lambda **_: fail_result, {}, fail_result, agent)
    assert out is fail_result


@pytest.mark.asyncio
async def test_retry_skipped_when_retry_already_used(store, user_id):
    agent = _make_agent(user_id, store)
    agent.session_state["retry_used"] = True
    fail_result = {"success": False, "message": "x"}

    out = await _maybe_retry_with_lesson("create_expense", lambda **_: fail_result, {}, fail_result, agent)
    assert out is fail_result


@pytest.mark.asyncio
async def test_retry_returns_original_when_no_profile_store(user_id):
    agent = MagicMock()
    agent.session_state = {"retry_used": False}
    agent.context = {"user_id": user_id}  # no profile_store
    fail_result = {"success": False, "message": "x"}

    out = await _maybe_retry_with_lesson("create_expense", lambda **_: fail_result, {}, fail_result, agent)
    assert out is fail_result


@pytest.mark.asyncio
async def test_retry_lesson_aware_rewrites_args_and_succeeds(store, user_id):
    """With a lesson + LLM, retry re-executes with corrected args."""
    # Pre-populate profile with a relevant lesson
    profile = await store.get(user_id)
    profile.learned_lessons = [
        "validation: paid_by_name must be non-empty — always supply the payer name"
    ]
    await store.save(user_id, profile)

    fail_result = {"success": False, "message": "validation: paid_by_name must be non-empty"}
    success_result = {"success": True, "data": {"id": "x"}}

    # LLM returns corrected args
    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value='{"paid_by_name": "Bob"}')

    def fake_function(**kwargs):
        # Verify corrected args received
        assert kwargs.get("paid_by_name") == "Bob", f"got {kwargs}"
        return success_result

    agent = _make_agent(user_id, store)

    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        out = await _maybe_retry_with_lesson(
            "create_expense", fake_function, {"paid_by_name": ""}, fail_result, agent
        )

    assert out is success_result
    assert agent.session_state["retry_used"] is True
    fake_llm._call.assert_awaited_once()


@pytest.mark.asyncio
async def test_retry_blind_when_no_matching_lesson(store, user_id):
    """No lesson → blind prompt → LLM may return same args or null. Original returned either way."""
    profile = await store.get(user_id)
    profile.learned_lessons = ["completely unrelated tip"]
    await store.save(user_id, profile)

    fail_result = {"success": False, "message": "validation: x"}
    success_result = {"success": True}

    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value='{"paid_by_name": "Bob"}')

    def fake_function(**kwargs):
        return success_result

    agent = _make_agent(user_id, store)

    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        out = await _maybe_retry_with_lesson(
            "create_expense", fake_function, {"paid_by_name": ""}, fail_result, agent
        )

    assert out is success_result
    assert agent.session_state["retry_used"] is True


@pytest.mark.asyncio
async def test_retry_returns_original_when_llm_says_null(store, user_id):
    profile = await store.get(user_id)
    profile.learned_lessons = ["validation: paid_by_name must be non-empty"]
    await store.save(user_id, profile)

    fail_result = {"success": False, "message": "validation: paid_by_name must be non-empty"}
    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value="null")  # no fix possible

    agent = _make_agent(user_id, store)
    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        out = await _maybe_retry_with_lesson(
            "create_expense", lambda **_: fail_result, {}, fail_result, agent
        )

    assert out is fail_result
    assert agent.session_state["retry_used"] is True


@pytest.mark.asyncio
async def test_retry_returns_original_when_llm_returns_same_args(store, user_id):
    profile = await store.get(user_id)
    profile.learned_lessons = ["validation tip"]
    await store.save(user_id, profile)

    fail_result = {"success": False, "message": "validation: x"}
    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value='{"paid_by_name": "Alice"}')  # same as args

    args = {"paid_by_name": "Alice"}
    agent = _make_agent(user_id, store)
    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        out = await _maybe_retry_with_lesson("create_expense", lambda **_: fail_result, args, fail_result, agent)

    assert out is fail_result


@pytest.mark.asyncio
async def test_retry_falls_back_to_original_when_retry_raises(store, user_id):
    profile = await store.get(user_id)
    profile.learned_lessons = ["validation tip"]
    await store.save(user_id, profile)

    fail_result = {"success": False, "message": "validation: x"}
    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value='{"paid_by_name": "Bob"}')

    def broken_function(**kwargs):
        raise RuntimeError("tool broken on retry")

    agent = _make_agent(user_id, store)
    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        out = await _maybe_retry_with_lesson(
            "create_expense", broken_function, {"paid_by_name": ""}, fail_result, agent
        )

    assert out is fail_result
    assert agent.session_state["retry_used"] is True


# ── intercept_tool_result end-to-end ────────────────────────────────────────


@pytest.mark.asyncio
async def test_intercept_tool_result_succeeds_without_retry(store, user_id):
    """Successful tool call → no retry triggered, return result as-is."""
    success = {"success": True, "data": {"id": "x"}}
    agent = _make_agent(user_id, store)

    def fn(**kwargs):
        return success

    # Use close_expense — no pre-flight check, no special validation
    out = await intercept_tool_result("close_expense", fn, {"a": 1}, agent=agent)
    assert out is success
    assert "retry_used" not in agent.session_state or not agent.session_state.get("retry_used")


@pytest.mark.asyncio
async def test_intercept_tool_result_retries_on_failure_with_lesson(store, user_id):
    """Failure → retry → success replaces the original failure."""
    profile = await store.get(user_id)
    profile.learned_lessons = ["validation: paid_by_name must be non-empty — always supply it"]
    await store.save(user_id, profile)

    fail_first = {"success": False, "message": "validation: paid_by_name must be non-empty"}
    success = {"success": True, "data": {"id": "x"}}

    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value='{"paid_by_name": "Bob"}')

    call_count = {"n": 0}

    def fn(**kwargs):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return fail_first
        return success

    agent = _make_agent(user_id, store)

    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        out = await intercept_tool_result("close_expense", fn, {"paid_by_name": ""}, agent=agent)

    assert out is success, f"expected success after retry, got {out}"
    assert call_count["n"] == 2, f"expected 2 calls (fail + retry), got {call_count['n']}"
    assert agent.session_state["retry_used"] is True


@pytest.mark.asyncio
async def test_intercept_tool_result_does_not_retry_twice(store, user_id):
    """Second failure in same turn → no retry (retry_used already set)."""
    profile = await store.get(user_id)
    profile.learned_lessons = ["validation tip"]
    await store.save(user_id, profile)

    fail = {"success": False, "message": "validation: x"}
    fake_llm = MagicMock()
    fake_llm._call = AsyncMock(return_value='{"a": 1}')

    def fn(**kwargs):
        return fail

    agent = _make_agent(user_id, store)

    with patch("app.agent.execution.interceptor.get_llm_extractor", return_value=fake_llm):
        # First call: should retry (and fail again)
        out1 = await intercept_tool_result("close_expense", fn, {}, agent=agent)
        # Second call in same turn: should NOT retry
        out2 = await intercept_tool_result("close_expense", fn, {}, agent=agent)

    assert out1 is fail
    assert out2 is fail
    # LLM called only once (for the first retry)
    assert fake_llm._call.await_count == 1
