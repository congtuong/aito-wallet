"""Tests for post-run reflection phase (Hermes-style learning)."""

from unittest.mock import Mock

import pytest

from courtpay_agents.agent.execution.reflection import (
    _extract_user_intent,
    _summarize_tool_calls,
    reflect_on_run,
)


# --- _extract_user_intent ---

def test_extract_user_intent_from_messages():
    messages = [
        Mock(role="system", content="You are an agent"),
        Mock(role="user", content="tạo khoản chi 500k"),
        Mock(role="assistant", content="OK"),
    ]
    assert _extract_user_intent(messages) == "tạo khoản chi 500k"


def test_extract_user_intent_no_user_message():
    messages = [
        Mock(role="system", content="You are an agent"),
    ]
    assert _extract_user_intent(messages) == ""


def test_extract_user_intent_empty_messages():
    assert _extract_user_intent([]) == ""


# --- _summarize_tool_calls ---

def test_summarize_tool_calls_with_success_and_failure():
    tools = [
        Mock(
            tool_name="list_members",
            tool_args={},
            tool_call_error=False,
            result='{"success": true, "data": []}',
        ),
        Mock(
            tool_name="create_expense",
            tool_args={"amount": 500000},
            tool_call_error=False,
            result='{"success": false, "message": "db error"}',
        ),
    ]
    summary = _summarize_tool_calls(tools)
    assert len(summary) == 2
    assert summary[0]["name"] == "list_members"
    assert summary[0]["success"] is True
    assert summary[1]["name"] == "create_expense"
    assert summary[1]["success"] is False
    assert summary[1]["error_hint"] == "db error"


def test_summarize_tool_calls_empty():
    assert _summarize_tool_calls([]) == []
    assert _summarize_tool_calls(None) == []


# --- reflect_on_run ---

@pytest.mark.asyncio
async def test_reflect_on_run_stores_reflection():
    run_output = Mock()
    run_output.run_id = "run-123"
    run_output.session_id = "session-456"
    run_output.content = "Done"
    run_output.tools = [
        Mock(
            tool_name="list_members",
            tool_args={},
            tool_call_error=False,
            result='{"success": true}',
        ),
    ]
    run_output.messages = [
        Mock(role="user", content="hello"),
    ]
    run_output.session_state = {}

    agent = Mock()
    agent.session_state = {}

    session = Mock()

    # The reflection runs in the background (it must not delay the
    # answer), so the test awaits the task it returns.
    task = await reflect_on_run(run_output=run_output, agent=agent, session=session)
    if task is not None:
        await task

    reflections = agent.session_state.get("execution_state", {}).get("reflections", [])
    assert len(reflections) == 1
    ref = reflections[0]
    assert ref["run_id"] == "run-123"
    assert ref["session_id"] == "session-456"
    assert ref["user_intent"] == "hello"
    assert ref["success"] is True
    assert len(ref["tools_called"]) == 1


@pytest.mark.asyncio
async def test_reflect_on_run_with_failure():
    run_output = Mock()
    run_output.run_id = "run-789"
    run_output.session_id = "session-abc"
    run_output.content = "Failed"
    run_output.tools = [
        Mock(
            tool_name="create_expense",
            tool_args={"amount": 500000},
            tool_call_error=False,
            result='{"success": false, "message": "timeout"}',
        ),
    ]
    run_output.messages = [
        Mock(role="user", content="tạo chi phí"),
    ]
    run_output.session_state = {
        "execution_state": {
            "pending_action": {
                "type": "retryable_tool_plan",
                "attempts": 2,
            }
        }
    }

    agent = Mock()
    agent.session_state = dict(run_output.session_state)

    session = Mock()

    # The reflection runs in the background (it must not delay the
    # answer), so the test awaits the task it returns.
    task = await reflect_on_run(run_output=run_output, agent=agent, session=session)
    if task is not None:
        await task

    reflections = agent.session_state["execution_state"]["reflections"]
    assert len(reflections) == 1
    ref = reflections[0]
    assert ref["success"] is False
    assert ref["recovery_attempts"] == 2
    assert len(ref["failures"]) == 1
    assert ref["failures"][0]["tool"] == "create_expense"
    assert ref["failures"][0]["reason"] == "timeout"


@pytest.mark.asyncio
async def test_reflect_on_run_appends_to_existing():
    run_output = Mock()
    run_output.run_id = "run-2"
    run_output.session_id = "session-x"
    run_output.content = "OK"
    run_output.tools = []
    run_output.messages = []
    run_output.session_state = {
        "execution_state": {
            "reflections": [{"run_id": "run-1"}],
        }
    }

    agent = Mock()
    agent.session_state = dict(run_output.session_state)

    session = Mock()

    # The reflection runs in the background (it must not delay the
    # answer), so the test awaits the task it returns.
    task = await reflect_on_run(run_output=run_output, agent=agent, session=session)
    if task is not None:
        await task

    reflections = agent.session_state["execution_state"]["reflections"]
    assert len(reflections) == 2
    assert reflections[0]["run_id"] == "run-1"
    assert reflections[1]["run_id"] == "run-2"


@pytest.mark.asyncio
async def test_reflect_on_run_skips_when_no_agent():
    run_output = Mock()
    # Should not raise
    await reflect_on_run(run_output=run_output, agent=None, session=Mock())
