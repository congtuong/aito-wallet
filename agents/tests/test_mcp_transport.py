"""Test MCP transport configuration - TDD approach."""
import os
from unittest.mock import MagicMock

from courtpay_agents.config import Settings


class TestMCPTransportConfig:
    """Verify MCP configuration uses streamable-http, not SSE transport."""

    def test_mcp_url_points_to_mcp_endpoint_not_sse(self):
        """MCP_URL should point to /mcp endpoint, not /sse.

        Agno v2.5.16 uses streamable-http transport which expects
        the /mcp endpoint, not /sse.
        """
        settings = Settings()
        # URL should end with /mcp, not /sse
        assert settings.MCP_URL.endswith("/mcp"), (
            f"MCP_URL should end with /mcp for streamable-http transport, "
            f"got: {settings.MCP_URL}"
        )
        # URL should NOT contain /sse
        assert "/sse" not in settings.MCP_URL, (
            f"MCP_URL should not contain /sse (old SSE transport), "
            f"got: {settings.MCP_URL}"
        )

    def test_mcp_url_default_value(self):
        """MCP_URL default should be http://mcp:8002/mcp."""
        # Clear env var and .env file override to test actual default value
        mcp_url_backup = os.environ.pop("MCP_URL", None)
        try:
            settings = Settings(_env_file=None)
            assert settings.MCP_URL == "http://mcp:8002/mcp", (
                f"MCP_URL default should be http://mcp:8002/mcp, "
                f"got: {settings.MCP_URL}"
            )
        finally:
            if mcp_url_backup:
                os.environ["MCP_URL"] = mcp_url_backup

    def test_mcp_tools_uses_streamable_http_transport(self):
        """Verify MCPTools is created with streamable-http transport."""
        import asyncio
        import uuid
        from unittest.mock import AsyncMock, patch

        # Mock the MCPTools class to capture initialization arguments
        with patch("courtpay_agents.agent.factory.MCPTools") as mock_mcp_tools, \
             patch("courtpay_agents.agent.factory.LiteLLMModelFactory.build", return_value=MagicMock()), \
             patch("courtpay_agents.agent.factory.get_agno_db", return_value=MagicMock()), \
             patch("courtpay_agents.agent.factory.Agent", return_value=MagicMock()), \
             patch("courtpay_agents.agent.factory.build_llm_config_service") as mock_service:
            mock_mcp_tools.return_value = MagicMock()
            from courtpay_agents.agent.llm.domain import UserLLMConfig

            mock_service.return_value.resolve = AsyncMock(
                return_value=UserLLMConfig(
                    provider="gemini",
                    model="gemini-2.0-flash",
                    credentials={"api_key": "test-key"},
                    config={},
                )
            )

            from courtpay_agents.agent.factory import create_agent

            asyncio.run(
                create_agent(
                    session_id=str(uuid.uuid4()),
                    tenant_id=str(uuid.uuid4()),
                    member_id=str(uuid.uuid4()),
                    db=MagicMock(),
                    user_id=str(uuid.uuid4()),
                )
            )

            mock_mcp_tools.assert_called_once()
            call_kwargs = mock_mcp_tools.call_args.kwargs

            assert call_kwargs.get("transport") == "streamable-http", (
                "MCPTools should use streamable-http transport"
            )
            assert "server_params" in call_kwargs, (
                "MCPTools should be called with server_params"
            )
