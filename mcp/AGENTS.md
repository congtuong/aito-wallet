# MCP Server

Start with
[`docs/architecture/agents-mcp.md`](../docs/architecture/agents-mcp.md).

## Non-negotiables

- The server shares the database schema, never backend code; `mcp/` does not
  import `backend/`.
- Tenant/member context comes from validated middleware context, never a tool
  argument.
- Tool envelope is `{"success", "message", "data"}`; do not rename `success`.
- `_register_<domain>.py` defines the model-facing signature/docstring; the
  implementation lives in `<domain>_tools.py`.
- Balances are recomputed after any financial write; money is integer VND.
- No outbound network calls.

## Verify

`cd mcp && uv run pytest`.
