"""Per-request auth context for AGUI-to-MCP token forwarding.

AGUI middleware sets the JWT token in a context var.
MCPTools' header_provider reads it and forwards to MCP.
"""
from contextvars import ContextVar

# Set by AguiAuthMiddleware per-request, read by MCP header_provider.
auth_token_var: ContextVar[str | None] = ContextVar("auth_token", default=None)
