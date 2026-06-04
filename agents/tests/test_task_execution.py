"""Tests for task planning and execution loop."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from ag_ui.core import RunAgentInput

from app.agent.execution.loop import prepare_agent_run
from app.agent.execution.planner import (
    generate_task_plan,
    get_current_task_hint,
    should_generate_task_plan,
)
from app.agent.execution.types import ExecutionState, Task, TaskPlan, TaskStatus


def _make_run_input(*, state: dict, content: str = "tạo khoản chi cầu lông 500k") -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": state,
            "messages": [
                {"id": "m1", "role": "user", "content": content},
            ],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


@pytest.mark.asyncio
async def test_generate_task_plan_returns_structured_plan() -> None:
    mock_agent = Mock()
    mock_agent.model = Mock()

    expected_plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Liệt kê thành viên", expected_tools=["list_members"]),
            Task(id="task-1", description="Tạo khoản chi", expected_tools=["create_expense"]),
        ],
        original_intent="tạo khoản chi cầu lông 500k",
    )

    mock_run_output = Mock()
    mock_run_output.content = expected_plan

    with patch("app.agent.execution.planner.Agent") as MockAgent:
        mock_planning_agent = Mock()
        mock_planning_agent.arun = AsyncMock(return_value=mock_run_output)
        MockAgent.return_value = mock_planning_agent

        plan = await generate_task_plan(mock_agent, "tạo khoản chi cầu lông 500k")

    assert plan is not None
    assert len(plan.tasks) == 2
    assert plan.tasks[0].description == "Liệt kê thành viên"
    assert plan.tasks[1].expected_tools == ["create_expense"]
    assert plan.original_intent == "tạo khoản chi cầu lông 500k"


@pytest.mark.asyncio
async def test_generate_task_plan_returns_none_on_empty_result() -> None:
    mock_agent = Mock()
    mock_agent.model = Mock()

    mock_run_output = Mock()
    mock_run_output.content = None

    with patch("app.agent.execution.planner.Agent") as MockAgent:
        mock_planning_agent = Mock()
        mock_planning_agent.arun = AsyncMock(return_value=mock_run_output)
        MockAgent.return_value = mock_planning_agent

        plan = await generate_task_plan(mock_agent, "hello")

    assert plan is None


def test_should_generate_task_plan_when_no_plan() -> None:
    state = ExecutionState()
    assert should_generate_task_plan(state) is True


def test_should_generate_task_plan_when_plan_complete() -> None:
    plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Done", status="completed"),
        ]
    )
    state = ExecutionState(task_plan=plan)
    assert should_generate_task_plan(state) is True


def test_should_not_generate_task_plan_when_plan_active() -> None:
    plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="In progress", status="in_progress"),
            Task(id="task-1", description="Pending", status="pending"),
        ]
    )
    state = ExecutionState(task_plan=plan)
    assert should_generate_task_plan(state) is False


def test_get_current_task_hint_includes_plan_and_current_task() -> None:
    plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Liệt kê thành viên", status="completed"),
            Task(id="task-1", description="Tạo khoản chi", status="in_progress", expected_tools=["create_expense"]),
            Task(id="task-2", description="Xác nhận", status="pending"),
        ],
        current_task_index=1,
    )
    hint = get_current_task_hint(plan)

    assert "KẾ HOẠCH THỰC HIỆN" in hint
    assert "Liệt kê thành viên" in hint
    assert "Tạo khoản chi" in hint
    assert "NHIỆM VỤ HIỆN TẠI" in hint
    assert "create_expense" in hint


def test_get_current_task_hint_returns_empty_when_no_plan() -> None:
    assert get_current_task_hint(None) == ""
    assert get_current_task_hint(TaskPlan()) == ""


@pytest.mark.asyncio
async def test_prepare_agent_run_generates_task_plan_when_none_exists() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(return_value=None)
    agent.model = Mock()

    expected_plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Liệt kê thành viên"),
            Task(id="task-1", description="Tạo khoản chi"),
        ],
    )
    mock_run_output = Mock()
    mock_run_output.content = expected_plan

    with patch("app.agent.execution.planner.Agent") as MockAgent:
        mock_planning_agent = Mock()
        mock_planning_agent.arun = AsyncMock(return_value=mock_run_output)
        MockAgent.return_value = mock_planning_agent

        prepared = await prepare_agent_run(
            agent,
            _make_run_input(state={"tenant_id": "tenant-123"}),
        )

    assert prepared.task_plan is not None
    assert len(prepared.task_plan.tasks) == 2
    # Task plan should be in session_state, not injected into message
    assert prepared.session_state["execution_state"]["task_plan"] is not None
    last_msg = prepared.messages[-1]
    assert "KẾ HOẠCH THỰC HIỆN" not in last_msg.content
    assert "NHIỆM VỤ HIỆN TẠI" not in last_msg.content


@pytest.mark.asyncio
async def test_prepare_agent_run_reuses_existing_task_plan() -> None:
    existing_plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Done", status="completed"),
            Task(id="task-1", description="Tạo khoản chi", status="pending"),
        ],
        current_task_index=1,
    )

    agent = Mock()
    agent.aget_session = AsyncMock(
        return_value=SimpleNamespace(
            session_data={
                "session_state": {
                    "execution_state": {
                        "task_plan": existing_plan.model_dump(mode="json"),
                    }
                }
            }
        )
    )

    prepared = await prepare_agent_run(
        agent,
        _make_run_input(state={"tenant_id": "tenant-123"}, content="tiếp tục"),
    )

    assert prepared.task_plan is not None
    assert prepared.task_plan.current_task_index == 1
    assert prepared.task_plan.current_task.description == "Tạo khoản chi"
    # Task plan should be in session_state, not injected into message
    assert prepared.session_state["execution_state"]["task_plan"] is not None
    last_msg = prepared.messages[-1]
    assert "KẾ HOẠCH THỰC HIỆN" not in last_msg.content
    assert "Tạo khoản chi" not in last_msg.content


@pytest.mark.asyncio
async def test_prepare_agent_run_does_not_generate_plan_for_empty_messages() -> None:
    agent = Mock()
    agent.aget_session = AsyncMock(return_value=None)

    run_input = RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": {},
            "messages": [],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )

    prepared = await prepare_agent_run(agent, run_input)

    assert prepared.task_plan is None


def test_task_plan_advance_and_mark_complete() -> None:
    plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Step 1"),
            Task(id="task-1", description="Step 2"),
            Task(id="task-2", description="Step 3"),
        ]
    )

    assert plan.current_task.description == "Step 1"
    assert plan.mark_current_completed() is True
    assert plan.tasks[0].status == "completed"
    assert plan.current_task.description == "Step 2"
    assert plan.mark_current_completed("done") is True
    assert plan.tasks[1].result_summary == "done"
    assert plan.current_task.description == "Step 3"
    assert plan.mark_current_completed() is False
    assert plan.is_complete is True


def test_task_plan_mark_current_failed() -> None:
    plan = TaskPlan(
        tasks=[
            Task(id="task-0", description="Step 1"),
            Task(id="task-1", description="Step 2"),
        ]
    )
    plan.mark_current_failed("missing data")
    assert plan.tasks[0].status == "failed"
    assert plan.tasks[0].result_summary == "missing data"
    assert plan.has_failed is True


def test_task_plan_is_complete_false_for_empty_plan() -> None:
    plan = TaskPlan()
    assert plan.is_complete is False
    assert plan.current_task is None
