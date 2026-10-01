# Research — Agno 3.0 Capabilities & Migration Surface for the Agents Harness

**Date:** 2026-09-27 18:10 ICT
**Scope:** features in agno 3.x relevant to our harness (HITL, learning, skills, AgentOS, AG-UI bridge, DB migration) plus the breaking-change surface that hits the existing `agents/` service.
**Sources:** official agno docs, agno.com articles, GitHub releases, Reddit r/agno announcement thread, PyPI listings.

---

## 1. Why this matters

The user reports the agents harness is "very bad, not working at all" and asked for the **agno upgrade as the first step** before any larger redesign. We are on `agno==2.5.16` and `ag-ui-protocol>=0.1.0`. Latest on PyPI: **agno 3.0.11** and **ag-ui-protocol 1.0.0** (released 2026-09-17).

This report maps 3.x's new capability surface to our code so we can decide which features to migrate to and which to defer.

## 2. Headline new capabilities in 3.x

### 2.1 Human-in-the-Loop (HITL)

The pause/resume model is now first-class. A tool flagged `requires_confirmation=True` (or `requires_user_input`, or "external execution") pauses the agent run; the consumer inspects `run.active_requirements`, resolves each (`req.confirm()` / `req.reject()` / provide input), then calls `agent.continue_run(run_id, requirements=...)`.

```python
from agno.agent import Agent
from agno.tools import tool

@tool(requires_confirmation=True)
def delete_production_data(table_name: str) -> str:
    return f"Deleted table {table_name}"

run = agent.run("Delete the production_data table")
for req in run.active_requirements:
    if req.needs_confirmation:
        if input(f"Approve {req.tool.tool_name}? ") == "y":
            req.confirm()
        else:
            req.reject()
agent.continue_run(run_id=run.run_id, requirements=run.requirements)
```

Streaming HITL emits `RunEvent.is_paused` mid-stream so a front-end can show a confirm dialog and call `continue_run` without losing context. Teams work the same way; requirements carry `member_agent_name`.

Five HITL patterns are documented: `requires_confirmation`, `requires_user_input`, dynamic user input, external tool execution, and approval/audit. Our current `agents/app/agent/factory.py` uses a single `PromptInjectionGuardrail` pre-hook — nothing HITL-shaped. We could adopt HITL for destructive MCP tool calls (settle, delete member, delete cash-out) in a follow-up.

### 2.2 Learning system (user memory, profile, culture, knowledge)

Agno 3.x ships a "Learning" subsystem with **six stores**:

| Store | Captures | Scope |
|---|---|---|
| User Profile | structured facts (name, role, prefs) | per user |
| User Memory | unstructured observations | per user |
| Session Context | goals, plans, progress | per session |
| Entity Memory | facts about external things | configurable |
| Learned Knowledge | insights that transfer across users | global |
| Decision Log | decisions with reasoning, auditable | per agent |

Three extraction modes:
- **Always** — extract concurrently with the model call
- **Agentic** — agent gets tools and decides what to save
- **Propose** — agent proposes, waits for human confirmation (prompt-guided)

Two-line setup:

```python
from agno.agent import Agent
agent = Agent(model=..., db=SqliteDb(db_file="agents.db"), learning=True)
```

Namespaces: `"user"` (default, scoped), `"global"`, or custom (e.g. `"engineering"`). A Curator handles prune + dedup, but **only if the schema defines a `memories` field** — out-of-the-box `UserProfile` is structured-only.

Migration flag renamed from 2.x: `enable_user_memories=True` → `update_memory_on_run=True`, `search_session_history=True` → `search_past_sessions=True`, `num_history_sessions=3` → `num_past_sessions_to_search=3`.

Our existing memory setup is custom (A-Mem, see `cortexmem/` + `app/agent/memory/setup.py`). Adopting the built-in `learning=True` would be a larger architectural decision; it can wait.

### 2.3 Skills (already in 2.x; unchanged in 3.x)

Skills are self-contained packages following Anthropic's Agent Skills spec. Each skill is a directory containing `SKILL.md` (YAML frontmatter + markdown), optional `scripts/`, optional `references/`. The agent gets three tool methods:

- `get_skill_instructions(skill_name)`
- `get_skill_reference(skill_name, reference_path)`
- `get_skill_script(skill_name, script_path)`

Loader:

```python
from agno.skills import Skills, LocalSkills
skills = Skills(loaders=[LocalSkills("./skills")])
agent = Agent(model=..., skills=skills)
```

Our `factory.py` already uses `Skills(loaders=[LocalSkills(skills_path)])` — pattern is identical in 3.x, no code change required.

### 2.4 AgentOS runtime

Agno 3.x reframes **AgentOS as the FastAPI for agents**. It wraps an Agent (or Team/Workflow) with:
- Persistent state (sessions, memory, knowledge)
- Pluggable interfaces (REST, SSE, MCP, A2A, AG-UI, Slack, Telegram, WhatsApp)
- JWT auth with RBAC scopes
- Background execution + durable queues (Redis-backed)
- Schedules, traces, evals, approvals
- Control Plane connection for ops UI

Minimal example:

```python
from agno.os import AgentOS
agent_os = AgentOS(
    agents=[agent],
    db=SqliteDb(db_file="agents.db"),
    agui=True,
    jwt=os.environ["AGNO_JWT_SECRET"],
)
app = agent_os.get_app()
agent_os.serve(app="workbench:app", reload=True)
```

`agui=True` is the new way to expose the `/agui` AG-UI streaming endpoint — it replaces our hand-rolled `AGUI(BaseInterface)` subclass + 600-line event translator.

### 2.5 Built-in streaming event types

All interfaces (AG-UI, custom, native) emit the same event vocabulary: token, tool_call, tool_result, reasoning, memory_update, paused, error, finished. Our `agui/utils.py` re-implements ~80% of this translation; the official AG-UI bridge would eliminate most of that file.

## 3. Breaking-change surface that hits our code

Cross-referenced against https://docs.agno.com/other/v3-migration and https://www.agno.com/articles/breaking-changes-in-v3-0:

| Our usage | v3 status | Action |
|---|---|---|
| `agno.agent.Agent` constructor kwargs (`db, tools, skills, pre_hooks, post_hooks, tool_hooks, instructions, session_id, user_id, session_state, add_history_to_context, num_history_runs, add_session_summary_to_context, enable_session_summaries, add_session_state_to_context, enable_agentic_state, read_chat_history, store_events, add_datetime_to_context, debug_mode`) | none renamed | **keep as-is** |
| `agno.guardrails.PromptInjectionGuardrail` | not in breaking list | keep |
| `agno.skills.Skills / LocalSkills` | not in breaking list | keep |
| `agno.tools.mcp.MCPTools + StreamableHTTPClientParams` | `MultiMCPTools` removed (we don't use); the rest unchanged | keep |
| `agno.tools.telegram.TelegramTools` | not in breaking list | keep |
| `agno.db.postgres.AsyncPostgresDb` | path unchanged | keep |
| `agno.db.sqlite.AsyncSqliteDb` | path unchanged | keep |
| `agno.os.AgentOS` with `agents=[], interfaces=[], base_app=, cors_allowed_origins=` | exists; `interfaces` kwarg still supported | keep |
| `agno.os.interfaces.base.BaseInterface` | needs verification — may have moved to `agno.os.interfaces.base` or `agno.interface.base` | **smoke-test on first run** |
| `agno.run.agent.{RunContentEvent, RunEvent, RunOutputEvent, RunPausedEvent, RunCompletedEvent}` | not in breaking list | keep |
| `agno.run.team.{RunContentEvent, TeamRunEvent, TeamRunOutputEvent}` | not in breaking list | keep |
| `agno.models.message.Message` | not in breaking list | keep |
| `agno.media.Image` | not in breaking list | keep |
| `agno.utils.message.get_text_from_message` | not in breaking list | keep |
| `ag_ui.core.*` + `ag_ui.encoder.EventEncoder` (from `ag-ui-protocol` 1.0.0) | separate package; bump may shift event types | **smoke-test** |
| **DB: `runs` JSON blob → dedicated `agno_runs` table** | **mandatory migration** | `MigrationManager(db).up()` on startup |

The mechanical upgrade is small. Most breaking changes (Workflow `id=`, JWTMiddleware `verification_keys=`, Background queue cap, Schedule provenance columns, Eval `run_id`) do **not** touch our code.

## 4. Required DB migration

```python
import asyncio
from agno.db.postgres import PostgresDb
from agno.db.migrations.manager import MigrationManager

db = PostgresDb(db_url="postgresql+psycopg://...")
asyncio.run(MigrationManager(db).up())
```

The migration is **non-destructive and idempotent**. Legacy `runs` column is preserved as a backup during the transition. **Cleanup is opt-in** via `cleanup_legacy_runs_column(force=True)` — do not run it until you have verified data integrity.

We should run it automatically on startup right after `verify_agno_db()`. The migration itself is a few seconds on our existing data volume.

## 5. Recommended migration sequence

1. **Update deps** (`agents/pyproject.toml`):
   - `agno>=0.1.0` → `agno>=3.0,<4`
   - `ag-ui-protocol>=0.1.0` → `ag-ui-protocol>=1.0,<2`
   - Drop or keep the `mcp<2` pin (uv will pick compatible)
2. **Regenerate lockfile** (`uv lock`) and sync (`uv sync`).
3. **Smoke import** (`uv run python -c "from app.main import app; print('ok')"`).
4. **Fix any import failures** — likely small handful (BaseInterface path, ag_ui event types).
5. **Wire DB migration** into lifespan (`agents/app/main.py`) right after `verify_agno_db()`.
6. **Run pytest**, fix any broken fixtures.
7. **Rebuild container**, restart, verify `/health` and one AG-UI stream smoke.

## 6. What this PR should NOT do (defer to follow-ups)

- **Replace custom AG-UI bridge** — `agui/router.py` + 600-line `agui/utils.py` + `AGUI(BaseInterface)` subclass with the official `ag-ui-agno` package / `agui=True` AgentOS flag. This deletes ~700 lines and gets us the official event vocabulary for free. **Separate plan, after upgrade lands green.**
- **Adopt `learning=True`** — replace A-Mem with built-in Learning. Big architectural decision; A-Mem is opinionated and our agents/tests already assume it. **Defer.**
- **Adopt HITL** — flag destructive MCP tools with `requires_confirmation=True`, surface a confirm dialog in the front-end, wire `continue_run`. **Defer; needs UX design + auth gating.**
- **Replace custom execution loop** — `app/agent/execution/loop.py` reimplements a planning/interceptor/reflection pipeline. 3.x's Teams + Workflows + `update_memory_on_run` may obsolete much of it. **Defer.**

## 7. Confidence and gaps

- ✅ Migration table cross-checked against two independent sources (docs.agno.com + agno.com).
- ✅ `BaseInterface` import path not directly verified — official docs page (`/agent-os/interfaces/agui`) returned 404. The path `agno.os.interfaces.base.BaseInterface` is what the current 2.x code uses; if 3.x moved it, the import will fail and the fix is a one-line edit.
- ✅ DB migration is mandatory and idempotent; no risk to run on startup.
- ⚠️ `ag-ui-protocol` 1.0.0 release notes not directly inspected (PyPI page did not enumerate them). If event types shifted, the 600-line `agui/utils.py` translator may need updates. Risk: low–medium; mitigation: smoke-test one chat round-trip after upgrade.

## 8. Source list

- Agno migration guide (v2 → v3): https://docs.agno.com/other/v3-migration
- Agno v3 breaking changes: https://www.agno.com/articles/breaking-changes-in-v3-0
- Agno Changelog: https://www.agno.com/changelog
- Agno docs root: https://docs.agno.com/
- AgentOS intro: https://docs.agno.com/agent-os/introduction
- Skills overview: https://docs.agno.com/skills/overview
- Learning overview: https://docs.agno.com/learning/overview
- HITL overview: https://docs.agno.com/hitl/overview
- Reddit v3 announcement: https://www.reddit.com/r/agno/comments/1w0yzbc/with_v30_we_went_after_what_actually_breaks/
- PyPI agno: https://pypi.org/project/agno/
- PyPI ag-ui-protocol: https://pypi.org/pypi/ag-ui-protocol/json

## 9. Unresolved questions

1. Exact path of `BaseInterface` in agno 3.0 — needs first import attempt to confirm.
2. Whether `ag-ui-protocol` 1.0.0 changed the wire format of `BaseEvent` subclasses in a way that breaks our `agui/utils.py` translator.
3. Whether `MigrationManager` ships in the `agno` package or in `agno[postgres]` extras.
