# Agents and MCP

## MCP server (`mcp/`)

- Starlette app wrapping FastMCP; `courtpay_mcp/main.py` mounts the
  streamable-HTTP transport at `/mcp`, `/health`, and the API-key middleware.
- **Isolation is the security boundary**: the server shares the database
  schema, not backend code. A prompt-injected agent can only do what a tool
  implements.
- Tenant/member context comes from middleware-validated headers/JWT, never from
  a tool argument. A tenant/member pair is accepted only after a DB lookup.
- Tools live in `courtpay_mcp/tools/`: `_register_<domain>.py` holds the
  signature/docstring the model sees; `<domain>_tools.py` the implementation.
  Domains: activity, event, expense, member, note, notification, payment,
  recurring, report, settlement, transfer.
- **Tool envelope is `{"success", "message", "data"}`** — not the REST
  `{ok,data}`. Prompts, interception and MCP tests read `success`; do not
  rename it. `validate_cash_out` is the documented flat-report exception.
- A `ValueError` raised inside a tool is returned by the MCP SDK as a JSON-RPC
  result with `isError=true` over HTTP 200.
- Mutations are authorized (creator, party, admin/owner) and balances are
  recomputed after any financial write. Money is integer VND.
- No outbound network calls: QR payloads are built locally.

## Agents service (`agents/`)

- Python assistant runtime: `courtpay_agents/agent/` (routing, skills,
  execution loop, reflection, LLM), `telegram_bot/`, `routers/` (AGUI streaming),
  and `tools/` (the MCP HTTP client).
- The router picks one module per message from keyword maps in
  `agent/routing.py`; a module's allowed tools and rules come from
  `agent/skills/<module>/SKILL.md` (frontmatter + body, loaded via agno
  `LocalSkills`).
- A `module-*` skill is inert until `MODULE_KEYWORDS`/`MODULE_PRIORITY` list
  it. Non-module skills (e.g. `notification-channels`) are references: no
  tools, no routing, no runtime authority.
- Skills must name tools that exist in the MCP registry and parameters the tool
  actually has — `agents/harness/rules.py` checks the prose against the tool
  catalogue (`scripts/run_harness.py check-rules`).
- Telegram bot and the assistant both act as the authenticated member; they
  cannot exceed backend/MCP authorization.

## Where the rules live

- Tool contract and invariants: [../domain/money.md](../domain/money.md),
  [../domain/events.md](../domain/events.md),
  [../domain/notifications.md](../domain/notifications.md).
- Skill contract: `agents/courtpay_agents/agent/skills/EGM.md`.
