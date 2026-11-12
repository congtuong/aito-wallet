"""API key and tenant authentication middleware for MCP server.

Accepts tenant context via two methods:
1. X-Tenant-Id + X-Member-Id headers (from agents chat API, verified server-side)
2. Authorization: Bearer <jwt> header (from AGUI, validated here)

Security flow:
1. Validate X-MCP-API-Key for service authentication
2. Extract tenant context from headers OR JWT
3. Verify tenant exists in database
4. Store validated IDs in context vars for tool access
"""
import logging
import uuid
import jwt

from sqlalchemy import select, text
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from courtpay_mcp.config import settings
from courtpay_mcp.database import async_session
from courtpay_mcp.tenant_context import tenant_id_var, member_id_var, auth_token_var

logger = logging.getLogger(__name__)


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """Validate API key and tenant/member context for MCP requests.

    - /health endpoint bypasses all auth
    - All other endpoints require X-MCP-API-Key
    - MCP endpoints require tenant context via headers OR JWT
    - Validated IDs are stored in request-scoped context vars
    """

    async def dispatch(self, request: Request, call_next):
        # Skip auth for health endpoint
        if request.url.path == "/health":
            return await call_next(request)

        # Validate service auth (API key)
        if not self._has_valid_api_key(request):
            logger.warning(
                "Rejected request with a missing or invalid MCP API key: %s %s",
                request.method,
                request.url.path,
            )
            return JSONResponse(status_code=401, content={"error": "Unauthorized"})

        # For MCP endpoints, resolve tenant context if available.
        # Tenant context is OPTIONAL here — the initial AGUI connection
        # won't have it. Tools enforce isolation via get_tenant_id()
        # which raises if no context is set.
        if request.url.path.startswith("/mcp"):
            await self._apply_tenant_context(request)

        return await call_next(request)

    @staticmethod
    def _has_valid_api_key(request: Request) -> bool:
        """Return True when the request carries the configured MCP API key."""
        api_key = request.headers.get("X-MCP-API-Key")
        return bool(api_key) and api_key == settings.MCP_API_KEY

    async def _apply_tenant_context(self, request: Request) -> None:
        """Resolve and publish tenant/member context vars for an MCP request."""
        tenant_id, member_id = await self._resolve_tenant_context(request)
        auth_header = request.headers.get("Authorization", "")

        # Store validated IDs if resolved (may be None for initial connections)
        if tenant_id is not None:
            tenant_id_var.set(tenant_id)
            member_id_var.set(member_id)
        if auth_header.startswith("Bearer "):
            auth_token_var.set(auth_header[7:])

    async def _resolve_tenant_context(
        self, request: Request
    ) -> tuple[str | None, str | None]:
        """Resolve tenant context from headers or JWT.

        Priority:
        1. X-Tenant-Id + X-Member-Id headers (from agents chat API)
        2. Authorization: Bearer <jwt> header (from AGUI)

        Returns:
            Tuple of (tenant_id, member_id) or (None, None) on failure.
        """
        # Method 1: Explicit tenant/member headers (from chat API)
        tenant_id = request.headers.get("X-Tenant-Id")
        member_id = request.headers.get("X-Member-Id")

        if tenant_id and member_id:
            return await self._resolve_from_headers(tenant_id, member_id)

        # Method 2: JWT token (from AGUI)
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            return await self._resolve_from_jwt(token)

        # No tenant context provided
        return None, None

    async def _resolve_from_headers(
        self, tenant_id: str, member_id: str
    ) -> tuple[str | None, str | None]:
        """Validate explicit tenant/member headers against the database."""
        validated_tenant, validated_member = await self._validate_membership(tenant_id, member_id)
        if validated_tenant and validated_member:
            return validated_tenant, validated_member
        return None, None

    @staticmethod
    async def _resolve_from_jwt(token: str) -> tuple[str | None, str | None]:
        """Decode JWT, look up user's tenant membership.

        For AGUI users who may belong to multiple tenants, uses the
        first active membership.
        """
        user_id = ApiKeyMiddleware._decode_jwt_subject(token)
        if user_id is None:
            return None, None
        return await ApiKeyMiddleware._lookup_user_membership(user_id)

    @staticmethod
    def _decode_jwt_subject(token: str) -> str | None:
        """Decode a JWT token and return its 'sub' claim, or None on failure.

        A PIN ("ghost") session is member-scoped and must not be treated as
        an account session here: resolving its ``sub`` (the linked user id)
        would hand it whichever membership is found first.
        """
        try:

            logger.debug("Processing JWT token")
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
            if payload.get("ghost"):
                logger.warning("Rejected a member-scoped (ghost) token")
                return None
            user_id = payload.get("sub")
            if not user_id:
                logger.warning("JWT missing 'sub' claim")
                return None
            return user_id
        except jwt.ExpiredSignatureError:
            logger.warning("JWT token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid JWT: %s", e)
            return None

    @staticmethod
    async def _lookup_user_membership(user_id: str) -> tuple[str | None, str | None]:
        """Look up the first *active* tenant membership row for a user id."""
        # Look up user's tenant membership in database using raw SQL
        # (user_id column exists in DB but not in the MCP ORM model).
        try:
            async with async_session() as db:
                result = await db.execute(
                    text(
                        "SELECT id, tenant_id FROM tenant_members "
                        "WHERE user_id = :uid AND archived_at IS NULL "
                        "ORDER BY created_at LIMIT 1"
                    ),
                    {"uid": str(user_id)},
                )
                row = result.fetchone()
                if row is None:
                    logger.warning("No tenant membership found for user %s", user_id)
                    return None, None
                return str(row[1]), str(row[0])
        except Exception:
            logger.exception("Error resolving tenant from JWT for user %s", user_id)
            return None, None

    @staticmethod
    async def _validate_membership(tenant_id: str, member_id: str) -> tuple[str | None, str | None]:
        """Verify that member_id exists and belongs to tenant_id."""
        try:
            tenant_uuid = uuid.UUID(tenant_id)
            member_uuid = uuid.UUID(member_id)
        except ValueError:
            logger.warning("Invalid UUID format: tenant=%s, member=%s", tenant_id, member_id)
            return None, None

        try:
            async with async_session() as db:
                from courtpay_mcp.models.tenant_member import TenantMember

                stmt = select(TenantMember).where(
                    TenantMember.id == member_uuid,
                    TenantMember.tenant_id == tenant_uuid,
                    TenantMember.archived_at.is_(None),
                )
                result = await db.execute(stmt)
                member = result.scalar_one_or_none()
                if member is None:
                    logger.warning(
                        "Membership validation failed: member %s not in tenant %s",
                        member_id,
                        tenant_id,
                    )
                    return None, None
                return str(member.tenant_id), str(member.id)
        except Exception:
            logger.exception("Error validating membership: tenant=%s, member=%s", tenant_id, member_id)
            return None, None
