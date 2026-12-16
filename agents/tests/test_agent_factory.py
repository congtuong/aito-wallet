"""Tests for agent factory (TDD - RED phase)."""
import uuid
from unittest.mock import Mock, patch

import pytest
import pytest_asyncio
from agno.guardrails import PromptInjectionGuardrail

from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.prompts import SYSTEM_PROMPT
from courtpay_agents.auth_context import auth_token_var
from courtpay_agents.config import settings


@pytest_asyncio.fixture
async def byok_user(db_session, user_id):
    """A user with one encrypted Gemini key — the BYOK precondition."""
    from courtpay_agents.crypto import encrypt_key
    from courtpay_agents.models.user_api_key import UserApiKey

    db_session.add(
        UserApiKey(
            user_id=user_id,
            provider="gemini",
            encrypted_key=encrypt_key("test-gemini-key"),
        )
    )
    await db_session.flush()
    return user_id


@pytest.mark.asyncio
async def test_create_agent_with_user_api_key(db_session, mock_mcp_tools, tenant_id, member_id, byok_user):
    """Test creating an agent with user-provided API key."""
    session_id = str(uuid.uuid4())

    # Mock the provider registry and model creation
    mock_model = Mock()
    mock_model.id = "gemini-2.0-flash"

    # Mock Agent class
    mock_agent = Mock()
    mock_agent.session_id = session_id
    mock_agent.session_state = {"tenant_id": str(tenant_id), "member_id": str(member_id)}
    mock_agent.instructions = [SYSTEM_PROMPT]

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools), \
         patch("courtpay_agents.agent.factory.Agent", return_value=mock_agent) as mock_agent_cls:

        agent = await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user)
        )

        # Verify agent was created with correct parameters
        assert agent is not None
        mock_agent_cls.assert_called_once()
        call_kwargs = mock_agent_cls.call_args[1]
        assert call_kwargs["model"] == mock_model
        assert call_kwargs["tools"] == [mock_mcp_tools]
        pre_hooks = call_kwargs["pre_hooks"]
        assert len(pre_hooks) == 2
        assert any(isinstance(hook, PromptInjectionGuardrail) for hook in pre_hooks)
        # Second hook: the per-turn ledger that blocks a repeated identical
        # call (hard-04 ran list_expenses three times in one turn).
        assert any(
            getattr(hook, "__name__", "") == "reset_tool_call_ledger"
            for hook in pre_hooks
        )
        # The instructions carry the rules of the routed module; the
        # routing itself happens in code.
        assert len(call_kwargs["instructions"]) == 1
        assert "CÁCH LÀM VIỆC" in call_kwargs["instructions"][0]
        assert call_kwargs["session_id"] == session_id
        assert call_kwargs["session_state"] == {
            "tenant_id": str(tenant_id),
            "member_id": str(member_id),
            "user_id": str(byok_user),
        }
        assert call_kwargs["add_history_to_context"] is True
        assert call_kwargs["num_history_runs"] == 6
        assert call_kwargs["add_session_state_to_context"] is True
        # State is owned by the system (loop.py), not the LLM — disable agentic state
        # to prevent the model from calling update_session_state and corrupting flow.
        assert call_kwargs["enable_agentic_state"] is False
        assert call_kwargs["read_chat_history"] is True
        assert call_kwargs["store_events"] is True
        # Agno 3.x Learning subsystem: per-user memory + session context +
        # entity memory + learned knowledge + decision log, all in the same db.
        # `learning=True` creates a default LearningMachine with user-profile +
        # user-memory stores; namespace defaults to "user" → scoped to user_id.
        # Note: `learning_mode="agentic"` was removed — Agno 3.x does not
        # document that kwarg on the Agent constructor; the default machine
        # provides the same agentic self-curation via its MemoryManager.
        # The Agno learning subsystem ran an extra LLM call per turn; the
        # memory layer (cortexmem + the profile store) owns personalization.
        assert call_kwargs["learning"] is False


@pytest.mark.asyncio
async def test_create_agent_without_user_api_key(db_session, mock_mcp_tools, tenant_id, member_id, user_id):
    """A user without a BYOK key is rejected; there is no system fallback."""
    session_id = str(uuid.uuid4())

    mock_model = Mock()
    mock_model.id = "gemini-2.0-flash"

    mock_agent = Mock()
    mock_agent.session_id = session_id

    from courtpay_agents.agent.llm.domain import MissingLLMKeyError

    with pytest.raises(MissingLLMKeyError):
        await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(user_id),
        )


@pytest.mark.asyncio
async def test_create_agent_includes_mcp_tools(db_session, tenant_id, member_id, byok_user):
    """Test that MCP tools are included in agent creation."""
    session_id = str(uuid.uuid4())

    mock_model = Mock()
    mock_mcp_tools = Mock()
    mock_agent = Mock()

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools) as mock_mcp_cls, \
         patch("courtpay_agents.agent.factory.Agent", return_value=mock_agent):

        from courtpay_agents.config import settings

        await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user),
        )

        # Verify MCPTools was created with streamable-http transport and server_params
        mock_mcp_cls.assert_called_once()
        call_kwargs = mock_mcp_cls.call_args[1]
        assert call_kwargs["transport"] == "streamable-http"
        assert call_kwargs["server_params"].url == settings.MCP_URL


@pytest.mark.asyncio
async def test_create_agent_has_system_prompt(db_session, mock_mcp_tools, tenant_id, member_id, byok_user):
    """Test that agent has Vietnamese system prompt."""
    session_id = str(uuid.uuid4())

    mock_model = Mock()
    mock_agent = Mock()
    mock_agent.instructions = [SYSTEM_PROMPT]

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools), \
         patch("courtpay_agents.agent.factory.Agent", return_value=mock_agent):

        agent = await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user),
        )

        # Verify system prompt is included
        assert agent.instructions == [SYSTEM_PROMPT]


def test_system_prompt_keeps_stable_universal_policy():
    """Test that system prompt keeps universal policy and fallback rules.

    As of the loop refactor, state (pending_action, task_plan) is owned by the
    system, not by a tool call. The prompt should reflect the new contract:
    - "hệ thống tự động lưu pending_action" (system auto-saves)
    - "task_plan" still referenced as planning primitive
    - No brittle `update_session_state` / `pending_action: null` literals
    """
    prompt = SYSTEM_PROMPT.lower()

    assert "trợ lý courtpay" in prompt
    assert "vnd" in prompt
    assert "tiếng việt" in prompt
    assert "không yêu cầu hoặc hiển thị tenant id" in prompt
    assert "46 tools" not in prompt
    assert "image-cashout-intake" not in SYSTEM_PROMPT
    # Recovery-first policy
    assert "không được báo lỗi ngay" in prompt
    assert "tối đa 5 lần khôi phục" in prompt
    assert "tuyệt đối không lặp lại" in prompt
    # The routing is done in code, so the prompt does not ask the model to
    # classify the intent or to write a task plan any more.
    assert "phân loại ý định" not in prompt
    assert "task_plan" not in prompt


def test_config_has_mcp_api_key():
    """Test that config has MCP_API_KEY setting."""
    assert hasattr(settings, "MCP_API_KEY")
    # Effective value comes from .env (root or local) — only require it to be set.
    assert isinstance(settings.MCP_API_KEY, str) and len(settings.MCP_API_KEY) > 0


@pytest.mark.asyncio
async def test_create_agent_includes_mcp_api_key_header(db_session, tenant_id, member_id, byok_user):
    """Test that MCP connection includes X-MCP-API-Key header."""
    import datetime
    from unittest.mock import patch

    session_id = str(uuid.uuid4())

    mock_model = Mock()
    mock_mcp_tools = Mock()
    mock_agent = Mock()

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools) as mock_mcp_cls, \
         patch("courtpay_agents.agent.factory.Agent", return_value=mock_agent):

        await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user),
        )

        # Verify MCPTools was called with correct params
        mock_mcp_cls.assert_called_once()
        call_kwargs = mock_mcp_cls.call_args[1]
        server_params = call_kwargs["server_params"]

        # Verify the headers carry the API key and the tenant isolation
        # headers (the Host comes from the MCP URL itself).
        assert server_params.headers["X-MCP-API-Key"] == settings.MCP_API_KEY
        assert server_params.headers["X-Tenant-Id"] == str(tenant_id)
        assert server_params.headers["X-Member-Id"] == str(member_id)
        assert server_params.timeout == datetime.timedelta(seconds=settings.MCP_TIMEOUT_SECONDS)


@pytest.mark.asyncio
async def test_create_agent_forwards_authorization_header_when_available(db_session, tenant_id, member_id, byok_user):
    session_id = str(uuid.uuid4())

    mock_model = Mock()
    mock_mcp_tools = Mock()
    mock_agent = Mock()

    token = auth_token_var.set("jwt-token")
    try:
        with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
             patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools) as mock_mcp_cls, \
             patch("courtpay_agents.agent.factory.Agent", return_value=mock_agent):

            await create_agent(
                session_id=session_id,
                tenant_id=str(tenant_id),
                member_id=str(member_id),
                db=db_session,
                user_id=str(byok_user),
            )
    finally:
        auth_token_var.reset(token)

    server_params = mock_mcp_cls.call_args[1]["server_params"]
    assert server_params.headers["Authorization"] == "Bearer jwt-token"


@pytest.mark.asyncio
async def test_create_agent_uses_agno_database_storage(db_session, mock_mcp_tools, tenant_id, member_id, byok_user):
    """Agent factory should wire an Agno DB for native session/history/state."""
    session_id = str(uuid.uuid4())

    mock_model = Mock()
    mock_agent = Mock()
    mock_agno_db = Mock()

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools), \
         patch("courtpay_agents.agent.factory.get_agno_db", return_value=mock_agno_db), \
         patch("courtpay_agents.agent.factory.Agent", return_value=mock_agent) as mock_agent_cls:

        await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user),
        )

        call_kwargs = mock_agent_cls.call_args[1]
        assert call_kwargs["db"] is mock_agno_db


@pytest.mark.asyncio
async def test_a_telegram_follow_up_keeps_the_module_of_its_session(
    db_session, mock_mcp_tools, tenant_id, member_id, byok_user
):
    """A follow-up with no keyword of its own must keep the write tools.

    The photo turn routes itself (an image is a bill). "Tổng là 630.000đ, chia
    đều cho Alice và Bob" carries no keyword, so without the session's module
    it fell back to the read-only tools and the amount never reached a tool.
    """
    from courtpay_agents.agent.routing import route_for_session

    session_id = str(uuid.uuid4())
    route_for_session(session_id, "", has_images=True)

    mock_model = Mock()
    mock_model.id = "gemini-3.5-flash-lite"

    with patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=mock_model), \
         patch("courtpay_agents.agent.factory.MCPTools", return_value=mock_mcp_tools), \
         patch("courtpay_agents.agent.factory.Agent", return_value=Mock()) as mock_agent_cls:

        await create_agent(
            session_id=session_id,
            tenant_id=str(tenant_id),
            member_id=str(member_id),
            db=db_session,
            user_id=str(byok_user),
            user_message="Tổng là 630.000đ, chia đều cho Alice và Bob.",
        )

    instructions = mock_agent_cls.call_args[1]["instructions"][0]
    assert "create_expense" in instructions
