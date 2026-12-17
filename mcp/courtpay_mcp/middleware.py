"""API key and tenant context middleware for the MCP server.

MCP no longer reads the database. The middleware validates the service API
key and publishes the caller-supplied tenant/member headers into context
variables; the backend re-validates the acting member from its own database
on every tool call (see ``courtpay.shared.service_auth``).

Every active caller (agents' chat/AGUI/Telegram factories) sends
``X-Tenant-Id`` and ``X-Member-Id``. The tenant context is optional at the
transport level because an initial MCP session handshake may arrive before a
tool call; tools raise when the context is missing.
"""

from __future__ import annotations

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from courtpay_mcp.config import settings
from courtpay_mcp.tenant_context import member_id_var, tenant_id_var

logger = logging.getLogger(__name__)


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """Validate the MCP API key and publish request tenant context."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)

        if not self._has_valid_api_key(request):
            logger.warning(
                "Rejected request with a missing or invalid MCP API key: %s %s",
                request.method,
                request.url.path,
            )
            return JSONResponse(status_code=401, content={"error": "Unauthorized"})

        if request.url.path.startswith("/mcp"):
            self._apply_tenant_context(request)

        return await call_next(request)

    @staticmethod
    def _has_valid_api_key(request: Request) -> bool:
        api_key = request.headers.get("X-MCP-API-Key")
        return bool(api_key) and api_key == settings.MCP_API_KEY

    @staticmethod
    def _apply_tenant_context(request: Request) -> None:
        tenant_id = request.headers.get("X-Tenant-Id")
        member_id = request.headers.get("X-Member-Id")

        if tenant_id:
            tenant_id_var.set(tenant_id)
        if member_id:
            member_id_var.set(member_id)
