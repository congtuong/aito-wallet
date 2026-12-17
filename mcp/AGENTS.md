# MCP Server

Start with
[`docs/architecture/agents-mcp.md`](../docs/architecture/agents-mcp.md).

## Non-negotiables

- MCP is a pure HTTP adapter: no ORM, no schema, no SQLAlchemy/DB access;
  `mcp/` calls the backend through `courtpay_mcp/backend.py` and never imports
  `backend/`.
- Tenant/member context comes from middleware-published `X-Tenant-Id` /
  `X-Member-Id` headers, never a tool argument; the backend validates the
  acting member on every call.
- Tool envelope is `{"success", "message", "data"}`; do not rename `success`.
- `_register_<domain>.py` defines the model-facing signature/docstring; the
  implementation lives in `<domain>_tools.py`.
- Authorization, ledger mutation and notifications are backend-owned; money is
  integer VND.
- The only outbound HTTP calls target the configured backend URL; bank QR
  payloads are generated locally.

## Verify

`cd mcp && uv run pytest`.
