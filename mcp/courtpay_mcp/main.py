"""MCP server with code-enforced tenant isolation.

All tools receive tenant_id from middleware-injected context, NOT as parameters.
This makes it impossible for an LLM agent to access another tenant's data,
even through prompt injection.

The tools live in ``courtpay_mcp.tools._register_<domain>``: each domain
module owns the schemas the model sees, and the matching ``<domain>_tools``
module owns the implementation. Importing the domain modules here is what
registers them on the server.
"""
import logging

from starlette.responses import JSONResponse
from starlette.routing import Route

from courtpay_mcp.config import settings
from courtpay_mcp.middleware import ApiKeyMiddleware
from courtpay_mcp.server import get_db, mcp  # noqa: F401  (get_db is the patch target)

logger = logging.getLogger(__name__)

# Importing each domain module registers its tools on the server.
from courtpay_mcp.tools import (  # noqa: F401  (import registers the tools)
    _register_activity,
    _register_event,
    _register_expense,
    _register_member,
    _register_note,
    _register_notification,
    _register_payment,
    _register_recurring,
    _register_report,
    _register_settlement,
    _register_transfer,
)

# Re-export the tool functions so `from courtpay_mcp.main import <tool>`
# keeps working for callers and tests that reach for a tool directly.
from courtpay_mcp.tools._register_activity import *  # noqa: F401,F403
from courtpay_mcp.tools._register_event import *  # noqa: F401,F403
from courtpay_mcp.tools._register_expense import *  # noqa: F401,F403
from courtpay_mcp.tools._register_member import *  # noqa: F401,F403
from courtpay_mcp.tools._register_note import *  # noqa: F401,F403
from courtpay_mcp.tools._register_notification import *  # noqa: F401,F403
from courtpay_mcp.tools._register_payment import *  # noqa: F401,F403
from courtpay_mcp.tools._register_recurring import *  # noqa: F401,F403
from courtpay_mcp.tools._register_report import *  # noqa: F401,F403
from courtpay_mcp.tools._register_settlement import *  # noqa: F401,F403
from courtpay_mcp.tools._register_transfer import *  # noqa: F401,F403


async def health_check(request):
    """Health check endpoint that bypasses auth."""
    return JSONResponse({"status": "healthy", "service": "badminton-mcp"})


# In v2, streamable_http_app() returns a Starlette app whose own built-in lifespan
# already drives the session manager (no manual lifespan override needed). The
# earlier workaround comment about "Starlette mount() does not propagate lifespan"
# only applied to v1 sub-app mounts — v2's returned app is the full Starlette,
# used directly with our extra route + middleware layered on top.
_mcp_app = mcp.streamable_http_app(json_response=True, host="0.0.0.0")
_mcp_app.router.routes.insert(0, Route("/health", health_check))
_mcp_app.add_middleware(ApiKeyMiddleware)


async def value_error_handler(request, exc):
    """Handle ValueErrors (validation/logic failures) with 400 Bad Request."""
    return JSONResponse(
        status_code=400,
        content={"error": str(exc), "type": "bad_request"}
    )


async def general_exception_handler(request, exc):
    """Handle all other unexpected exceptions with 500 Internal Server Error.

    Internal exception text may contain SQL, paths or record details; keep
    it in the server log, never in the client response.
    """
    logger.error(
        "Unhandled MCP error on %s %s: %s",
        getattr(request, "method", "?"),
        getattr(getattr(request, "url", None), "path", "?"),
        exc,
        exc_info=exc,
    )
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected error occurred"}
    )


_mcp_app.add_exception_handler(ValueError, value_error_handler)
_mcp_app.add_exception_handler(Exception, general_exception_handler)

app = _mcp_app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.MCP_PORT,
    )
