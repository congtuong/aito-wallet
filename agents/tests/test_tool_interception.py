"""Tests for code-enforced tool interception (Hermes-style runtime recovery)."""

from unittest.mock import Mock

from courtpay_agents.agent.execution.interceptor import (
    _is_recoverable_failure,
    _maybe_advance_task_plan,
    _maybe_save_retryable_plan,
    intercept_tool_result,
    reset_tool_call_ledger,
)
from courtpay_agents.agent.execution.types import Task, TaskPlan

# --- _is_recoverable_failure ---

def test_is_recoverable_failure_dict_success_false():
    assert _is_recoverable_failure({"success": False, "message": "error"}) is True


def test_is_recoverable_failure_dict_success_true():
    assert _is_recoverable_failure({"success": True, "data": {}}) is False


def test_is_recoverable_failure_string_json():
    assert _is_recoverable_failure('{"success": false, "message": "not found"}') is True


def test_is_recoverable_failure_string_no_json():
    assert _is_recoverable_failure("some random error") is False


def test_is_recoverable_failure_none():
    assert _is_recoverable_failure(None) is False


def test_is_recoverable_failure_dict_no_success_key():
    assert _is_recoverable_failure({"data": "stuff"}) is False


# --- intercept_tool_result ---

async def test_intercept_success_no_agent():
    mock_func = Mock(return_value={"success": True})
    result = await intercept_tool_result("list_members", mock_func, {})
    assert result == {"success": True}
    mock_func.assert_called_once_with(**{})


async def test_intercept_success_no_task_plan():
    mock_func = Mock(return_value={"success": True, "data": []})
    agent = Mock()
    agent.session_state = {}

    result = await intercept_tool_result("list_members", mock_func, {}, agent=agent)

    assert result == {"success": True, "data": []}
    assert "execution_state" not in agent.session_state


async def test_intercept_failure_saves_retryable_plan():
    mock_func = Mock(return_value={"success": False, "message": "member not found"})
    agent = Mock()
    agent.session_state = {}

    result = await intercept_tool_result("get_member", mock_func, {"member_id": "m1"}, agent=agent)

    assert result == {"success": False, "message": "member not found"}
    execution_state = agent.session_state.get("execution_state")
    assert execution_state is not None
    pending = execution_state["pending_action"]
    assert pending["type"] == "retryable_tool_plan"
    assert pending["payload"]["failed_tool"] == "get_member"
    assert pending["payload"]["failed_args"] == {"member_id": "m1"}
    assert pending["attempts"] == 1
    assert pending["max_attempts"] == 5


async def test_intercept_repeated_failure_increments_attempts():
    mock_func = Mock(return_value={"success": False, "message": "still broken"})
    agent = Mock()
    agent.session_state = {
        "execution_state": {
            "pending_action": {
                "type": "retryable_tool_plan",
                "reason": "previous fail",
                "payload": {"failed_tool": "get_member"},
                "attempts": 1,
                "max_attempts": 5,
            }
        }
    }

    result = await intercept_tool_result("get_member", mock_func, {"member_id": "m1"}, agent=agent)

    assert result == {"success": False, "message": "still broken"}
    pending = agent.session_state["execution_state"]["pending_action"]
    assert pending["attempts"] == 2


async def test_intercept_max_attempts_clears_plan():
    mock_func = Mock(return_value={"success": False, "message": "always broken"})
    agent = Mock()
    agent.session_state = {
        "execution_state": {
            "pending_action": {
                "type": "retryable_tool_plan",
                "reason": "previous fail",
                "payload": {"failed_tool": "get_member"},
                "attempts": 4,
                "max_attempts": 5,
            }
        }
    }

    result = await intercept_tool_result("get_member", mock_func, {"member_id": "m1"}, agent=agent)

    assert result == {"success": False, "message": "always broken"}
    assert agent.session_state["execution_state"]["pending_action"] is None


async def test_intercept_task_advance_on_success():
    mock_func = Mock(return_value={"success": True, "data": {"id": "exp-1"}})
    agent = Mock()
    agent.session_state = {
        "execution_state": {
            "task_plan": TaskPlan(
                tasks=[
                    Task(id="task-0", description="Liệt kê thành viên", expected_tools=["list_members"], status="completed"),
                    Task(id="task-1", description="Tạo khoản chi", expected_tools=["create_expense"], status="in_progress"),
                ],
                current_task_index=1,
            ).model_dump(mode="json")
        }
    }

    result = await intercept_tool_result(
        "create_expense", mock_func, {"total_amount": 500000}, agent=agent
    )

    assert result == {"success": True, "data": {"id": "exp-1"}}
    task_plan = TaskPlan.model_validate(agent.session_state["execution_state"]["task_plan"])
    assert task_plan.tasks[1].status == "completed"
    assert task_plan.is_complete is True


async def test_intercept_no_advance_when_tool_not_expected():
    mock_func = Mock(return_value={"success": True, "data": []})
    agent = Mock()
    agent.session_state = {
        "execution_state": {
            "task_plan": TaskPlan(
                tasks=[
                    Task(id="task-0", description="Liệt kê thành viên", expected_tools=["list_members"], status="in_progress"),
                ],
                current_task_index=0,
            ).model_dump(mode="json")
        }
    }

    result = await intercept_tool_result(
        "create_expense", mock_func, {"total_amount": 500000}, agent=agent
    )

    assert result == {"success": True, "data": []}
    task_plan = TaskPlan.model_validate(agent.session_state["execution_state"]["task_plan"])
    assert task_plan.tasks[0].status == "in_progress"


async def test_intercept_failure_also_marks_task_failed():
    mock_func = Mock(return_value={"success": False, "message": "db error"})
    agent = Mock()
    agent.session_state = {
        "execution_state": {
            "task_plan": TaskPlan(
                tasks=[
                    Task(id="task-0", description="Tạo khoản chi", expected_tools=["create_expense"], status="in_progress"),
                ],
                current_task_index=0,
            ).model_dump(mode="json")
        }
    }

    result = await intercept_tool_result(
        "create_expense", mock_func, {"total_amount": 500000}, agent=agent
    )

    assert result == {"success": False, "message": "db error"}
    task_plan = TaskPlan.model_validate(agent.session_state["execution_state"]["task_plan"])
    assert task_plan.tasks[0].status == "failed"


# --- _maybe_advance_task_plan edge cases ---

def test_maybe_advance_skips_when_no_execution_state():
    agent = Mock()
    agent.session_state = {}
    _maybe_advance_task_plan("list_members", agent)
    assert agent.session_state == {}


def test_maybe_advance_skips_when_no_task_plan():
    agent = Mock()
    agent.session_state = {"execution_state": {}}
    _maybe_advance_task_plan("list_members", agent)
    assert "task_plan" not in agent.session_state["execution_state"]


# --- _maybe_save_retryable_plan edge cases ---

def test_maybe_save_skips_when_no_agent():
    # Should not raise
    _maybe_save_retryable_plan("tool", {}, {"success": False}, None)


def test_maybe_save_extracts_reason_from_message():
    agent = Mock()
    agent.session_state = {}
    _maybe_save_retryable_plan(
        "get_member",
        {"member_id": "m1"},
        {"success": False, "message": "not found"},
        agent,
    )
    pending = agent.session_state["execution_state"]["pending_action"]
    assert pending["reason"] == "not found"


def test_maybe_save_extracts_reason_from_string_result():
    agent = Mock()
    agent.session_state = {}
    _maybe_save_retryable_plan(
        "get_member",
        {"member_id": "m1"},
        '{"success": false, "message": "timeout"}',
        agent,
    )
    pending = agent.session_state["execution_state"]["pending_action"]
    assert pending["reason"] == "timeout"


# --- per-turn call ledger ---------------------------------------------------


async def test_a_repeated_identical_call_is_answered_from_the_ledger():
    mock_func = Mock(return_value={"success": True, "data": [1]})
    agent = Mock()
    agent.session_state = {}
    reset_tool_call_ledger(agent)

    first = await intercept_tool_result(
        "list_expenses", mock_func, {"limit": 5}, agent=agent
    )
    second = await intercept_tool_result(
        "list_expenses", mock_func, {"limit": 5}, agent=agent
    )

    assert first == {"success": True, "data": [1]}
    assert second["success"] is False
    assert "không gọi lại" in second["message"]
    mock_func.assert_called_once()


async def test_a_call_with_different_arguments_still_runs():
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}
    reset_tool_call_ledger(agent)

    await intercept_tool_result("get_expense_detail", mock_func, {"id": "a"}, agent=agent)
    await intercept_tool_result("get_expense_detail", mock_func, {"id": "b"}, agent=agent)

    assert mock_func.call_count == 2


async def test_a_failed_call_is_not_remembered():
    """A failure may be retried: only a successful call makes a repeat useless."""
    mock_func = Mock(return_value={"success": False, "message": "not found"})
    agent = Mock()
    agent.session_state = {}
    reset_tool_call_ledger(agent)

    await intercept_tool_result("get_member", mock_func, {"id": "m1"}, agent=agent)
    await intercept_tool_result("get_member", mock_func, {"id": "m1"}, agent=agent)

    assert mock_func.call_count == 2


async def test_without_the_pre_hook_nothing_is_blocked():
    """Callers that never run the pre-hook keep the old behaviour."""
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}

    await intercept_tool_result("list_members", mock_func, {}, agent=agent)
    await intercept_tool_result("list_members", mock_func, {}, agent=agent)

    assert mock_func.call_count == 2


async def test_reset_clears_the_ledger_between_turns():
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}
    reset_tool_call_ledger(agent)
    await intercept_tool_result("list_members", mock_func, {}, agent=agent)

    reset_tool_call_ledger(agent)
    await intercept_tool_result("list_members", mock_func, {}, agent=agent)

    assert mock_func.call_count == 2


async def test_a_read_after_a_write_runs_again():
    """list -> create -> list: the second read must see the new expense.

    The ledger used to keep the first read's fingerprint, so the only fresh
    read in the turn was refused with "already called".
    """
    calls = []

    def fake(name, result):
        def run(**kwargs):
            calls.append(name)
            return result

        return run

    agent = Mock()
    agent.session_state = {}
    reset_tool_call_ledger(agent)

    await intercept_tool_result("list_expenses", fake("read-1", {"success": True}), {}, agent=agent)
    await intercept_tool_result(
        "create_expense",
        fake("write", {"success": True}),
        {"title": "Cầu", "total_amount": 100},
        agent=agent,
    )
    await intercept_tool_result("list_expenses", fake("read-2", {"success": True}), {}, agent=agent)

    assert calls == ["read-1", "write", "read-2"]


async def test_a_write_is_never_deduped():
    """Two identical writes are the caller's decision, not the ledger's."""
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}
    reset_tool_call_ledger(agent)

    await intercept_tool_result(
        "create_expense", mock_func, {"title": "x", "total_amount": 1}, agent=agent
    )
    await intercept_tool_result(
        "create_expense", mock_func, {"title": "x", "total_amount": 1}, agent=agent
    )

    assert mock_func.call_count == 2


async def test_an_unconfirmed_turn_cannot_run_a_write_tool():
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}
    agent._write_confirmed = False
    reset_tool_call_ledger(agent)

    result = await intercept_tool_result(
        "create_expense",
        mock_func,
        {"title": "x", "total_amount": 1},
        agent=agent,
    )

    assert mock_func.call_count == 0
    assert result["success"] is False
    assert "xác nhan" in result["message"].lower()


async def test_confirmed_turn_can_run_multiple_planned_writes():
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}
    agent._write_confirmed = True
    reset_tool_call_ledger(agent)

    first = await intercept_tool_result(
        "create_expense",
        mock_func,
        {"title": "x", "total_amount": 1},
        agent=agent,
    )
    second = await intercept_tool_result(
        "add_member",
        mock_func,
        {"name": "Alice", "phone": "0900000000"},
        agent=agent,
    )

    assert first == {"success": True}
    assert second == {"success": True}
    assert mock_func.call_count == 2


async def test_reads_and_telegram_delivery_run_without_confirmation():
    mock_func = Mock(return_value={"success": True})
    agent = Mock()
    agent.session_state = {}
    agent._write_confirmed = False
    reset_tool_call_ledger(agent)

    await intercept_tool_result("list_members", mock_func, {}, agent=agent)
    await intercept_tool_result(
        "send_message", mock_func, {"message": "hi"}, agent=agent
    )

    assert mock_func.call_count == 2
