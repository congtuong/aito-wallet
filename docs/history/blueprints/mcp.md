# MCP Server Blueprint

> Historical snapshot. Authority: `docs/architecture/agents-mcp.md`.

## System Overview

The `mcp/` subtree is the Badminton court-management **MCP server**: a
standalone Python 3.13 service that exposes court-management operations as MCP
tools to an LLM agent. It is deliberately isolated from the backend REST API —
it shares the database schema, not the code — so that a prompt-injected agent
cannot reach any endpoint the MCP server does not explicitly implement.

The service is a Starlette application wrapping a FastMCP `MCPServer`:

- `courtpay_mcp/main.py` builds the HTTP app, mounts the streamable-HTTP MCP
  transport at `/mcp`, adds the `/health` route, installs the API-key
  middleware, and registers the eleven tool domains by importing their register
  modules.
- `courtpay_mcp/middleware.py` validates `X-MCP-API-Key` and resolves the
  tenant/member context from headers or a JWT, publishing it in request-scoped
  context variables.
- `courtpay_mcp/tools/` holds the MCP surface: 56 tools across the activity,
  event, expense, member, note, notification, payment, recurring, report,
  settlement, and transfer domains, split into `_register_<domain>.py`
  (signature + docstring the model sees) and `<domain>_tools.py`
  (implementation).
- `courtpay_mcp/models/`, `repositories/`, `services/`, `schemas/`, and
  `utils/` provide the ORM, tenant-scoped data access, balance logic, request
  models, and pure helpers underneath.

The package is built with `uv`/hatchling and shipped as a Docker image that
runs `uvicorn courtpay_mcp.main:app` on port 8002.

## Subdirectories & System Boundaries

- `courtpay_mcp`: [Application package](./courtpay_mcp/EGM.md) — server assembly, authentication middleware, tenant context, and the six sub-packages below.
  - `models`: [ORM models](./courtpay_mcp/models/EGM.md) — SQLAlchemy tables shared with the backend schema.
  - `repositories`: [Data access](./courtpay_mcp/repositories/EGM.md) — tenant-scoped queries and mutations.
  - `services`: [Business logic](./courtpay_mcp/services/EGM.md) — member balance recomputation from the transfer ledger.
  - `schemas`: [Request models](./courtpay_mcp/schemas/EGM.md) — Pydantic payloads for the event tools.
  - `tools`: [MCP tool surface](./courtpay_mcp/tools/EGM.md) — the registered tools and their shared helpers.
  - `utils`: [Helpers](./courtpay_mcp/utils/EGM.md) — ISO-8601 datetime parsing.
- `tests`: pytest suite for the tools, middleware, and responses (test-only directory; no contract file).

Packaging and runtime files at this level:

- `pyproject.toml` — project metadata (`badminton-mcp-server`), runtime dependencies (`mcp`, `sqlalchemy[asyncio]`, `asyncpg`, `pydantic-settings`, `uvicorn`, `PyJWT`), and the pytest configuration (`asyncio_mode = "auto"`, `testpaths = ["tests"]`, `pythonpath = ["."]`).
- `Dockerfile` — `python:3.13-slim` image with `uv` copied in, dependencies synced via `uv sync --no-dev`, exposing port 8002 and running `uvicorn courtpay_mcp.main:app`.

## Global Invariants

- **Tenant isolation is enforced in code, not by convention.** No tool takes a `tenant_id` argument; the tenant comes from middleware-validated request context, so a prompt-injected model cannot address another tenant's data.
- **The API key is required on every route except `/health`.**
- **A tenant/member pair is accepted only when the member actually belongs to that tenant** — the check is a database lookup, not a header trust.
- **JWTs must verify under `settings.JWT_SECRET` with `HS256` and carry a `sub` claim**; anything else yields no tenant context.
- **Money is integer VND** throughout — no floats anywhere in the ledger.
- **Every tool returns the same envelope** — `{"success", "message", "data"}` — with `message` for the LLM and `data` for programmatic chaining. This is the tool-protocol twin of the REST envelope (`{"ok": bool, "data": …}` / `{"ok": false, "error": {…}}`); the key names differ on purpose — the agent prompt, the execution interceptor, the reflection layer and the MCP tests all read `success`, and no HTTP client parses an MCP result. Covered by `tests/test_tool_envelope_contract.py`. The single documented exception is `validate_cash_out`, the dry-run validator, which returns a flat validation report — `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` — so the model can read the verdict, the errors and the normalized draft directly (see `courtpay_mcp/tools/_register_expense.py`, "Returns").
- **Balances are derived, never incremented**: they are recomputed from the transfer ledger whenever a financial record changes.
- **Mutations are authorized** — creator, transfer party, or tenant `admin`/`owner`; otherwise the tool raises `ValueError`. A `ValueError` raised inside a tool is caught by the MCP SDK and returned to the client as a JSON-RPC result with `isError=true` over HTTP 200; the `value_error_handler`/`general_exception_handler` installed in `main.py` only see exceptions that escape tool dispatch (see `courtpay_mcp/EGM.md` → Invariants).
- **Creating an expense leaves balances untouched** — an `open` cash out has no ledger impact. Balances are *not* changed only on close/approve: `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` each call `services.balance.recalculate` for the affected members. The rule is "balances are derived and recomputed whenever a financial record is created, updated, cancelled or deleted", never incremented ad hoc.

## Global Side Effects

- **PostgreSQL is the single shared resource.** The server reads and writes the same tables as the backend REST API, including `tenant_members`, `cash_outs`, `transfers`, `settlement_batches`, `events`, `notifications`, and `tenants`.
- **A process-wide async engine and connection pool** are created at import time in `database.py`.
- **The `tenants.share_token` column is mutated** by the share-token tool, which invalidates the public iCal feed URL when rotated.
- **No outbound network calls are made** by the MCP server — VietQR/EMV QR payloads are generated locally and rendered by the frontend.
- **Import-time side effects** register the tool set on the shared server instance and build the database engine.
- **HTTP surface**: `/mcp` (MCP streamable HTTP), `/health` (unauthenticated liveness check), on port 8002 by default.

## System Verification

- Run: `cd mcp && uv run pytest`
