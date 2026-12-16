# Agent Skills

## Overview
The operating rules and tool surface of each assistant module. A skill is a
folder with `SKILL.md`; the agent router reads its frontmatter for the allowed
tools and its body as the rules injected for that module. Skills are loaded by
directory (`LocalSkills`), so adding a folder is enough to register it with
agno — but the keyword router only reaches it when the module is listed in
`routing.py`.

## Interface
- `SKILL.md` frontmatter:
  - `name` — must match the folder and start with `module-` to be routed
    (non-`module-` skills are loaded but not keyword-routed).
  - `description` — retrieval hint, not user-facing copy.
  - `allowed-tools` — the exact MCP tool names the module may call.
- Body sections in use: state machine, routing rules, side effects, gotchas.
- `courtpay-conductor` — orchestration skill, not a routed module.
- `notification-channels` — developer/agent reference for notification
  delivery (in-app/Telegram/email, event RSVP links, troubleshooting). Loaded
  with the skills but **not** keyword-routed and exposes no tools, so it cannot
  change a member's read state.
- Modules: `module-event`, `module-expense`, `module-debt`, `module-member`,
  `module-recurring`, `module-reporting`.

## Invariants
- A tool name in `allowed-tools` must exist in the MCP registry
  (`mcp/courtpay_mcp/tools/`). A stale name silently removes the capability.
- A new `module-*` skill is inert until `MODULE_KEYWORDS` and
  `MODULE_PRIORITY` in `routing.py` name it; keep both in sync with the folder.
  Adding that wiring is a product change, not a docs edit.
- Every routed module body carries `## Số liệu (BẮT BUỘC)`: figures may only
  come from this turn's tool results, never from history, memory or arithmetic.
  The sole no-tool exception is a write-confirmation preview asking "Bạn xác
  nhận ... không?" with draft values for that write.
- No two modules may share a write tool (enforced by `tests/test_routing.py`);
  read tools may serve several modules.
- Reference skills (no `module-` prefix) document behavior only; they must not
  add tools or routing keywords.
- Rules describe behavior the code cannot express (ordering, confirmations,
  copy constraints), not a paraphrase of tool signatures.
- Never document a tool that does not exist — for events there is no
  update/cancel tool, so the rules must send the user to the app instead.

## Side Effects
- None at runtime: skills are read as text and cached by the router
  (`module_tools()` / `module_rules()` are `lru_cache`d per process).

## Verification
- Run: `cd agents && uv run pytest -q tests/test_routing.py`
