# courtpay_mcp

## Overview

The Badminton MCP server package: a FastMCP/Starlette application that exposes
court-management operations as MCP tools with **code-enforced tenant isolation**.

The central design decision is that tenant identity is never a tool parameter.
Tools read the tenant and member from request-scoped context variables that the
middleware populates only after validating the caller against the database. An
LLM agent therefore cannot reach another tenant's data even through prompt
injection — the isolation is enforced by the code path, not by the model
behaving well.

Layering, from the bottom up:

1. `models/` — SQLAlchemy ORM tables shared with the backend.
2. `repositories/` — tenant-scoped data access.
3. `services/` — cross-cutting business logic (balance recomputation).
4. `utils/` and `schemas/` — small pure helpers and Pydantic request models.
5. `tools/` — the MCP tool surface: `_register_<domain>.py` owns each tool's
   signature and docstring, `<domain>_tools.py` owns the implementation.
6. The root modules — `config.py`, `database.py`, `server.py`,
   `tenant_context.py`, `middleware.py`, `main.py` — wire it all together.

## Interface

### Root modules

- `config.py` — `Settings` (pydantic-settings `BaseSettings`: `DATABASE_URL`, `MCP_PORT`, `MCP_API_KEY`, `JWT_SECRET`, `BACKEND_URL`) and the module-level `settings` instance; `Settings.is_production` reports whether the dev default secrets have been replaced.
- `database.py` — `engine` (async SQLAlchemy engine) and `async_session` (`async_sessionmaker` over `AsyncSession`, `expire_on_commit=False`).
- `server.py` — `mcp` (the shared `MCPServer` instance named `badminton-tools`), `session_factory`, `get_db()`, `current_db()`.
- `tenant_context.py` — `tenant_id_var`, `member_id_var`, `auth_token_var` (`ContextVar`s), `get_tenant_id()`, `get_member_id()`.
- `middleware.py` — `ApiKeyMiddleware` (Starlette `BaseHTTPMiddleware`) validating the API key and resolving tenant/member context.
- `main.py` — `app` (the composed Starlette application), `health_check`, `value_error_handler`, `general_exception_handler`; re-exports every registered tool function.
- `__init__.py` — `__version__`.

### Subdirectories

- `models/` — [ORM models](./models/EGM.md) — `Base` and `BaseMixin` are re-exported from the package root; the model classes (`Tenant`, `User`, `TenantMember`, `CashOut`, `CashOutLineItem`, `CashOutLineSplit`, `CashOutNote`, `Transfer`, `SettlementBatch`, `Event`, `EventVote`, `Notification`, `RecurringCashOut`, `BankConfig`, `ActivityLog`) live in their defining modules and are imported from there, not from the package root (see `models/__init__.py`).
- `repositories/` — [tenant-scoped data access](./repositories/EGM.md) — `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo` and `TransferRepo` are re-exported from the package root; `NotificationRepo`, `RecurringRepo` and `EventRepo` live in their defining modules and are imported from there (see `repositories/__init__.py`).
- `services/` — [shared business logic](./services/EGM.md) — `recalculate`.
- `schemas/` — [Pydantic request models](./schemas/EGM.md) — `EventCreate`, `EventConvertRequest`, `EventSplitType`.
- `tools/` — [the MCP tool surface](./tools/EGM.md) — 56 registered MCP tools across the activity, event, expense, member, note, notification, payment, recurring, report, settlement, and transfer domains.
- `utils/` — [pure helpers](./utils/EGM.md) — `parse_iso_datetime`.

## Invariants

- **Tenant isolation is structural.** `tenant_id` and `member_id` are never tool arguments; they are read from `tenant_context` context variables that only `ApiKeyMiddleware` sets, and only after a database-backed membership check.
- **`get_tenant_id()` and `get_member_id()` raise `RuntimeError`** when no request context is present, so a tool call outside a validated request fails loudly instead of running unscoped.
- **The API key check is mandatory** for every path except `/health`, which is intentionally unauthenticated.
- **Tenant context resolution has a fixed priority**: explicit `X-Tenant-Id` + `X-Member-Id` headers first, then an `Authorization: Bearer <jwt>` token; when neither is present the request proceeds with no tenant context and the tools themselves refuse to act.
- **A JWT is only accepted if it decodes under `JWT_SECRET` with `HS256` and carries a `sub` claim.** Expired or invalid tokens resolve to no context rather than to a default tenant.
- **A member id is only accepted for the tenant it belongs to** — `_validate_membership` looks the member up by `(id, tenant_id)` and rejects a mismatch.
- **Tools resolve their session at call time** through `current_db()`, which looks up `courtpay_mcp.main.get_db` via `sys.modules`. This deliberately avoids a static import of `main` and closes what would otherwise be an import cycle, while still letting tests swap the session by patching one function.
- **A fresh session is created per tool call** in production; the session factory is the single place sessions are opened.
- **A `ValueError` raised inside a tool never reaches the Starlette handlers**: the MCP SDK catches it and returns a JSON-RPC result with `isError=true` over HTTP 200 (asserted by `tests/test_error_handling.py`). The `value_error_handler`/`general_exception_handler` installed in `main.py` — HTTP 400 for a `ValueError`, HTTP 500 with a generic message plus the detail for anything else — apply only to exceptions raised outside tool dispatch (middleware, transport).
- **The `/health` route is registered first** in the router and returns `{"status": "healthy", "service": "badminton-mcp"}`.
- **Importing `main` registers all eleven tool domains** on the server — the import is the registration mechanism, which is why the register modules are imported for their side effect.

## Side Effects

- **Reads and writes the PostgreSQL database** through the module-level `engine` and `async_session`.
- **Decodes JWTs** with `PyJWT` using `settings.JWT_SECRET` and the `HS256` algorithm.
- **Reads configuration from the environment and the `.env` file** (`DATABASE_URL`, `MCP_PORT`, `MCP_API_KEY`, `JWT_SECRET`, `BACKEND_URL`).
- **Creates an async engine at import time** in `database.py` — the engine (and its connection pool) is a process-wide resource.
- **Publishes request-scoped context variables** (`tenant_id_var`, `member_id_var`, `auth_token_var`) that middleware sets per request.
- **Registers MCP tools on the shared server instance** as a side effect of importing the `_register_*` modules.
- **Logs warnings and exceptions** for invalid API keys, expired or malformed JWTs, unknown memberships, and membership-validation failures.
- **Serves HTTP** on `settings.MCP_PORT` (8002 by default) via uvicorn when run as `__main__`; the Docker image starts `courtpay_mcp.main:app` with uvicorn.

## Verification

- Run: `cd mcp && uv run pytest`
