"""Tests for AGUI per-request agent creation."""

import uuid
from unittest.mock import AsyncMock, Mock, patch

import pytest
from ag_ui.core import RunAgentInput
from starlette.requests import Request

from courtpay_agents.agent.agui.auth import AuthUser
from courtpay_agents.agent.agui_factory import (
    _extract_tenant_id,
    _latest_user_turn,
    _resolve_route_for_session,
    create_agui_agent,
)


def _make_request(path: str = "/agui") -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [],
            "query_string": b"",
        }
    )


def _make_run_input(state: dict[str, str]) -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": state,
            "messages": [],
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


def test_extract_tenant_id_from_agui_state() -> None:
    run_input = _make_run_input({"tenant_id": "tenant-123"})

    assert _extract_tenant_id(run_input, _make_request()) == "tenant-123"


@pytest.mark.asyncio
async def test_create_agui_agent_uses_verified_membership() -> None:
    current_user = AuthUser(
        user_id=str(uuid.uuid4()),
        phone="",
        access_token="token",
    )
    run_input = _make_run_input({"tenant_id": "tenant-123"})
    request = _make_request()

    membership = {"member_id": uuid.uuid4()}
    created_agent = Mock()
    fake_db = AsyncMock()

    # Stable session returned by get_or_create_session
    stable_session_id = uuid.uuid4()
    fake_session = Mock()
    fake_session.id = stable_session_id

    class FakeSessionMaker:
        async def __aenter__(self):
            return fake_db

        async def __aexit__(self, exc_type, exc, tb):
            return None

    with patch(
        "courtpay_agents.agent.agui_factory.async_session_maker",
        return_value=FakeSessionMaker(),
    ), patch(
        "courtpay_agents.agent.agui_factory.verify_tenant_member",
        AsyncMock(return_value=membership),
    ) as mock_verify, patch(
        "courtpay_agents.agent.agui_factory.get_or_create_session",
        AsyncMock(return_value=fake_session),
    ) as mock_get_session, patch(
        "courtpay_agents.agent.agui_factory.create_agent",
        AsyncMock(return_value=created_agent),
    ) as mock_create:
        result = await create_agui_agent(current_user, request, run_input)

    assert result is created_agent
    mock_verify.assert_awaited_once()
    # Verify stable session lookup was called with correct params
    mock_get_session.assert_awaited_once_with(
        db=fake_db,
        tenant_id="tenant-123",
        member_id=str(membership["member_id"]),
        channel="agui",
    )
    # Verify agent uses stable session ID (not CopilotKit's thread_id)
    mock_create.assert_awaited_once()
    create_kwargs = mock_create.await_args.kwargs
    assert create_kwargs["session_id"] == str(stable_session_id)
    assert create_kwargs["tenant_id"] == "tenant-123"
    assert create_kwargs["member_id"] == str(membership["member_id"])
    assert create_kwargs["db"] is fake_db
    assert create_kwargs["user_id"] == current_user.user_id
    assert create_kwargs["telegram_chat_id"] is None
    # The route is decided in code and handed to the factory.
    assert create_kwargs["route"].module is None


_IMAGE_PART = {
    "type": "image",
    "source": {"type": "data", "value": "aGk=", "mimeType": "image/png"},
}


def _make_run_input_with_messages(messages: list[dict]) -> RunAgentInput:
    return RunAgentInput.model_validate(
        {
            "threadId": "thread-123",
            "runId": "run-123",
            "state": {"tenant_id": "tenant-123"},
            "messages": messages,
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
    )


def test_latest_user_turn_reports_an_image_only_message() -> None:
    """An image-only turn must not borrow the text of an older turn."""
    run_input = _make_run_input_with_messages(
        [
            {"id": "m1", "role": "user", "content": "liệt kê các thành viên"},
            {"id": "m2", "role": "user", "content": [_IMAGE_PART]},
        ]
    )

    text, has_images = _latest_user_turn(run_input)

    assert text == ""
    assert has_images is True


def test_latest_user_turn_reads_text_and_image_together() -> None:
    run_input = _make_run_input_with_messages(
        [
            {
                "id": "m1",
                "role": "user",
                "content": [_IMAGE_PART, {"type": "text", "text": "tạo hoá đơn"}],
            }
        ]
    )

    text, has_images = _latest_user_turn(run_input)

    assert text == "tạo hoá đơn"
    assert has_images is True


def test_an_image_turn_gets_the_expense_write_tools() -> None:
    """The receipt turn must expose create_expense, not the read-only set."""
    route = _resolve_route_for_session("sess-image-turn", "", has_images=True)

    assert route.module == "module-expense"
    assert "create_expense" in route.tools
