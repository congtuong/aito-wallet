"""Tenant context variables for request-scoped tenant isolation.

Uses Python's contextvars to pass tenant_id and member_id from
Starlette middleware to MCP tool functions within the same async task.

This ensures tenant context is framework-agnostic and properly scoped
to individual requests, even under concurrent async handling.
"""
from contextvars import ContextVar

# Set by ApiKeyMiddleware after DB validation, read by MCP tools.
# These are request-scoped: each async task gets its own copy.
tenant_id_var: ContextVar[str | None] = ContextVar("tenant_id", default=None)
member_id_var: ContextVar[str | None] = ContextVar("member_id", default=None)
auth_token_var: ContextVar[str | None] = ContextVar("auth_token", default=None)


def get_tenant_id() -> str:
    """Get the validated tenant_id for the current request.

    Returns:
        The tenant UUID string from middleware-validated context.

    Raises:
        RuntimeError: If called outside a request with tenant context.
    """
    tid = tenant_id_var.get()
    if tid is None:
        raise RuntimeError(
            "tenant_id not available in context. "
            "Ensure ApiKeyMiddleware has validated X-Tenant-Id header."
        )
    return tid


def get_member_id() -> str:
    """Get the validated member_id for the current request."""
    mid = member_id_var.get()
    if mid is None:
        raise RuntimeError(
            "member_id not available in context. "
            "Ensure ApiKeyMiddleware has validated X-Member-Id header."
        )
    return mid


def get_auth_token() -> str:
    """Get the forwarded bearer token for backend-authenticated tools."""
    token = auth_token_var.get()
    if token is None:
        raise RuntimeError(
            "Authorization token not available in context. "
            "Ensure the agents service forwards the authenticated bearer token."
        )
    return token
