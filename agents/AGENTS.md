# Agents Service

Start with
[`docs/architecture/agents-mcp.md`](../docs/architecture/agents-mcp.md) and the
skill contract at
[`courtpay_agents/agent/skills/EGM.md`](./courtpay_agents/agent/skills/EGM.md).

## Non-negotiables

- The router's module map (`courtpay_agents/agent/routing.py`) decides which
  skills/tools a message sees; a new `module-*` skill is inert until it is
  listed there.
- Skills must name real MCP tools and parameters; `harness/rules.py` +
  `scripts/run_harness.py check-rules` enforce the prose/catalogue match.
- Non-module skills are references: no tools, no routing, no runtime authority.
- The assistant acts as the authenticated member; it never exceeds backend/MCP
  authorization.

## Verify

`cd agents && uv run pytest`.
