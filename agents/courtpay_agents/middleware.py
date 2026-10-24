"""Authentication middleware for AGUI endpoints.

Extracts JWT from incoming AGUI requests and stores it in a context var
so the MCP header_provider can forward it to the MCP server for validation.
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from courtpay_agents.auth_context import auth_token_var


class AguiAuthMiddleware(BaseHTTPMiddleware):
    """Middleware to extract JWT on AGUI paths and forward to MCP.

    Stores the token in a per-request context var. The MCPTools
    header_provider reads this var and passes the token to MCP
    as an Authorization header, where MCP validates it and
    resolves tenant context from the JWT claims.
    """

    async def dispatch(self, request: Request, call_next):
        # Skip auth for non-agui paths
        if not request.url.path.startswith("/agui"):
            return await call_next(request)

        # Extract JWT token
        auth = request.headers.get("Authorization", "")
        token = auth.replace("Bearer ", "") if auth.startswith("Bearer ") else ""

        if not token:
            return JSONResponse({"error": "Missing token"}, status_code=401)

        # Store token in context var for MCP header_provider
        auth_token_var.set(token)

        return await call_next(request)
