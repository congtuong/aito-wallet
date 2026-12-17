# Agents and MCP

## MCP server (`mcp/`)

- Starlette app wrapping FastMCP; `courtpay_mcp/main.py` mounts the
  streamable-HTTP transport at `/mcp`, `/health`, and the API-key middleware.
- **MCP is a pure HTTP adapter**: it holds no ORM, no schema and no business
  rules. Every tool calls the backend API through `courtpay_mcp/backend.py`
  (service key + caller tenant/member headers); the backend re-validates the
  acting member and owns authorization, ledger writes and notifications.
- Tenant/member context comes from middleware headers (`X-Tenant-Id`,
  `X-Member-Id`), never from a tool argument. The middleware validates the
  MCP API key and publishes the headers into contextvars.
- Tools live in `courtpay_mcp/tools/`: `_register_<domain>.py` holds the
  signature/docstring the model sees; `<domain>_tools.py` the implementation.
  Domains: activity, event, expense, member, note, notification, payment,
  recurring, report, settlement, transfer.
- **Tool envelope is `{"success", "message", "data"}`** — not the REST
  `{ok,data}`. Prompts, interception and MCP tests read `success`; do not
  rename it. `validate_cash_out` is the documented flat-report exception.
- A domain `ValueError` / backend failure is wrapped into the failure
  envelope `{success: false, message}` by `failure_envelope`.
- Mutations are authorized by the backend (creator, party, admin/owner) and
  balances are recomputed by backend services. Money is integer VND.
- Bank QR payloads are built locally; the only outbound network calls go to
  the configured backend URL.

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
