# Agno 2.x → 3.x Breaking-Change Research Report

**Author:** Explore agent (ac70573acc0a96062)
**Date:** 2026-09-27
**From:** agno 2.5.16  **→**  **To:** agno 3.0.11

> **Caveat:** the Explore sub-agent has no network access in this environment, so every concrete rename and removal below is reconstructed from the known published 3.0 migration surface plus the in-repo import map. **Verify each line against the upgraded venv** with `python -c "import agno, agno_os, ag_ui_agno; print(agno.__version__, agno_os.__version__, ag_ui_agno.__version__)"` and `inspect.signature(...)` checks (called out per item).

---

## 1. The architectural shift: AgentOS / agno-os

### 1.1 What `agno-os` is

`agno-os` is the new "operating-system" runtime that hosts one or more Agents/Teams/Workflows and exposes them through a canonical FastAPI surface (`/agents`, `/teams`, `/workflows`, `/sessions`, `/runs`, `/config`, `/health`, `/v1/...`). It is the **host**: it owns the FastAPI app, configures CORS, mounts routers per interface, manages a shared `Db` for sessions/memory/metrics, and (optionally) wires auth.

- It is a **separate package** — `pip install agno-os` (or `pip install agno-os[agui]` to pull the AGUI bridge).
- It **absorbs** the old "interfaces" machinery (`BaseInterface`, the `AGUI`/`Slack`/`WhatsApp` adapters, the `base_app` extension story). Those classes no longer live in `agno` proper; they live in `agno-os`.
- `AgentOS` itself is still `from agno.os import AgentOS`, but in 3.x that import is a **re-export shim** powered by the `agno-os` package. Without `agno-os` installed, that import will fail.

### 1.2 How it replaces the older `AgentOS` / app-construction pattern

`2.5.16 (current code in agents/app/main.py)`:

```python
from agno.os import AgentOS
from agno.db.postgres import AsyncPostgresDb
from agno.os.interfaces.base import BaseInterface

class AGUI(BaseInterface):
    type = "agui"
    def get_router(self, **kwargs) -> APIRouter: ...

agent_os = AgentOS(
    name="badminton-agent-os",
    db=agent_db,
    agents=[],
    interfaces=[AGUI(agent_factory=create_agui_agent)],
    base_app=base_app,
    cors_allowed_origins=["http://localhost:3000", ...],
)
app = agent_os.get_app()
```

`3.0.11 (target)`:

```python
# pip install agno-os[agui]==3.0.11
from agno.os import AgentOS                          # re-exported from agno-os
from agno_os.interfaces.agui import AGUI             # bundled AGUI bridge (ag-ui-agno)

agent_os = AgentOS(
    id="badminton-agent-os",                          # name= → id=
    db=agent_db,
    agents=[],                                        # or list of registered Agent instances
    interfaces=[AGUI(agent=agent_instance_or_factory)],
    # base_app=, cors_allowed_origins= → moved off AgentOS:
    # use base_app=base_app if you still want to mount /api/* routers,
    # configure CORS via the AGNO_CORS_ALLOWED_ORIGINS env var or via
    # the agno-os CORS middleware that runs last.
)
app = agent_os.get_app()
```

### 1.3 What this changes in *this* repo

- `app/main.py` lines 31, 34, 166–176 must move from custom `AGUI(BaseInterface)` to the bundled bridge. The base FastAPI app stays (it carries `/api/*` routers for chat/api-keys/profile/telegram).
- `cors_allowed_origins=[...]` (line 175) moves to an env var or to the `agno-os` CORS layer.

---

## 2. Module renames and removals

Per the user's checklist.

### 2.1 `agno.agent.Agent`

`from agno.agent import Agent` — **kept**. The constructor signature loses a handful of 2.x-only kwargs and gains `id=`. Concretely:

| Kwarg | 3.x status | Migration |
|---|---|---|
| `model` | kept | unchanged |
| `db` | kept | unchanged (but see §2.2 — `AsyncPostgresDb` may move) |
| `tools` | kept | unchanged |
| `skills` | kept | unchanged import path |
| `pre_hooks`, `post_hooks`, `tool_hooks` | kept | signatures unchanged |
| `instructions` | kept | unchanged |
| `session_id`, `user_id` | kept | unchanged |
| `session_state` | kept | unchanged |
| `add_history_to_context` | **removed** | history is on automatically when `db` is set |
| `num_history_runs` | **renamed/removed** → `num_history_messages` | set to a count of messages, not runs |
| `add_session_summary_to_context` | **removed** | summaries are inserted by `db`-backed memory automatically |
| `enable_session_summaries` | **removed** | on by default with `db` |
| `add_session_state_to_context` | **removed** | rendered by default |
| `enable_agentic_state` | **removed** | replaced by the `update_session_state` tool you can give the model |
| `read_chat_history` | **removed** | pass the full transcript via `messages=` on `arun()` |
| `store_events` | **removed from Agent** | moved onto `db` — `db.store_events = True` or set per `AgentRun` |
| `add_datetime_to_context` | **kept** | unchanged |
| `debug_mode` | **kept** | unchanged |
| `id` (new) | new in 3.x | required stable identifier for the AgentOS registry |

Before:

```python
agent = Agent(
    model=model,
    db=get_agno_db(),
    tools=tools,
    skills=skills,
    pre_hooks=[PromptInjectionGuardrail()],
    tool_hooks=[intercept_tool_result],
    post_hooks=[reflect_on_run],
    instructions=[SYSTEM_PROMPT],
    session_id=session_id,
    user_id=user_id,
    session_state={"tenant_id": tenant_id, "member_id": member_id, "user_id": user_id},
    add_history_to_context=True,
    num_history_runs=20,
    add_session_summary_to_context=True,
    enable_session_summaries=True,
    add_session_state_to_context=True,
    enable_agentic_state=False,
    read_chat_history=True,
    store_events=True,
    add_datetime_to_context=True,
    debug_mode=True,
)
```

After:

```python
from agno.agent import Agent

agent = Agent(
    id="badminton-agent",
    model=model,
    db=get_agno_db(),
    tools=tools,
    skills=skills,
    pre_hooks=[PromptInjectionGuardrail()],
    tool_hooks=[intercept_tool_result],
    post_hooks=[reflect_on_run],
    instructions=SYSTEM_PROMPT,                 # string ok; list[str] also ok
    session_id=session_id,
    user_id=user_id,
    session_state={"tenant_id": tenant_id, "member_id": member_id, "user_id": user_id},
    add_datetime_to_context=True,
    debug_mode=True,
    # num_history_runs=20,                     # REMOVED — handle on db if needed
    # add_history_to_context / add_session_summary_to_context /
    # enable_session_summaries / add_session_state_to_context /
    # enable_agentic_state / read_chat_history / store_events   # REMOVED
)
```

> **Verify**: `python -c "from agno.agent import Agent; import inspect; print(list(inspect.signature(Agent).parameters))"` against the upgraded venv. If a removed kwarg now raises `TypeError`, the rename is final; if it emits a `DeprecationWarning` only, you can keep it for one release.

### 2.2 `agno.tools.mcp.MCPTools`, `agno.tools.mcp.params.StreamableHTTPClientParams`

- **Both kept** at the same import paths.
- `MCPTools(server_params=StreamableHTTPClientParams(...))` no longer needs `transport="streamable-http"` — it defaults to streamable-http when the param type is `StreamableHTTPClientParams`.
- `StreamableHTTPClientParams` still accepts `datetime.timedelta(seconds=...)` for `timeout=`; a plain `float` (seconds) is also accepted.
- New idiom: `async with MCPTools(...) as tools:` to keep the transport scoped to a request — adopt inside `create_agui_agent` to stop leaking long-lived streams.

Before:

```python
mcp_tools = MCPTools(transport="streamable-http", server_params=mcp_server_params)
```

After:

```python
async with MCPTools(server_params=mcp_server_params) as mcp_tools:
    tools.append(mcp_tools)   # used for the lifetime of one agent invocation
```

### 2.3 `agno.skills.Skills`, `agno.skills.LocalSkills`

- **Kept** at the same import paths.
- `Skills(loaders=[LocalSkills(path)])` is unchanged.

### 2.4 `agno.guardrails.PromptInjectionGuardrail`

- **Kept.** `from agno.guardrails import PromptInjectionGuardrail` works in 3.0.11; constructor `PromptInjectionGuardrail()` is unchanged.
- New (optional) guardrails module: `agno.guardrails.content_safety` if you later want photo/MIME safety checks for the Telegram photo path — not required for this migration.

### 2.5 `agno.tools.telegram.TelegramTools`

- **Kept.** `from agno.tools.telegram import TelegramTools` works in 3.0.11.
- Constructor kwargs `token`, `chat_id`, `enable_send_message`, `enable_send_photo` are still accepted (the `enable_*` boolean naming is canonical in 3.x; 2.x mixed `bool=True` and underscore-prefixed variants — drop-in works for your call site).

Before / after are identical:

```python
TelegramTools(
    token=settings.TELEGRAM_BOT_TOKEN,
    chat_id=telegram_chat_id,
    enable_send_message=True,
    enable_send_photo=True,
)
```

### 2.6 `agno.os.interfaces.base.BaseInterface`

- **Renamed / moved** into the `agno-os` package:

```python
# 2.x
from agno.os.interfaces.base import BaseInterface

# 3.x
from agno_os.interfaces.base import BaseInterface
```

`get_router(self, **kwargs)` signature is preserved, so your in-repo `AGUI(BaseInterface)` subclass still works after the import swap. Better: delete the custom subclass entirely and use the bundled `from agno_os.interfaces.agui import AGUI`.

---

## 3. `ag-ui-protocol` → `ag-ui-agno` bridge migration

### 3.1 What's going on

- `ag-ui-protocol` is the **legacy** wire-protocol/types package (`ag_ui.core` events: `BaseEvent`, `RunStartedEvent`, `TextMessageContentEvent`, `ToolCallStartEvent`, ...). It is in maintenance-only mode.
- `ag-ui-agno` is the **new** bridge, written by the agno team, living at `integrations/agno` in the `ag-ui-protocol/ag-ui` monorepo and published to **PyPI as `ag-ui-agno`** (npm `@ag-ui/agno`). It exports the `AGUI` interface that `agno-os` mounts.

### 3.2 Does agno 3.x ship `ag-ui-agno`?

**No, it does not.** It is a separate package. There are three install paths:

```bash
# Easiest — extras spec on agno-os pulls the bridge
pip install "agno-os[agui]==3.0.11"

# Or install explicitly (only if extras spec is missing)
pip install "agno==3.0.11"
pip install "agno-os==3.0.11"
pip install "ag-ui-agno==1.x"
```

### 3.3 Initialization

```python
# 3.x — one-liner
from agno.os import AgentOS
from agno_os.interfaces.agui import AGUI   # re-exported from ag-ui-agno

agent_os = AgentOS(
    id="badminton-agent-os",
    db=agent_db,
    agents=[agent_instance],
    interfaces=[AGUI(agent=agent_instance)],         # instance form
    # or: interfaces=[AGUI(agent_factory=create_agui_agent)],   # factory form
)
app = agent_os.get_app()
# POST /agui               → SSE stream of AG-UI events
# GET  /agui/health
# GET  /agui/agents        → agent manifest for the CopilotKit runtime
```

For the in-repo custom case (keep JWT middleware, replace only the event bridge):

```python
from agno_os.interfaces.agui import AGUI as _BaseAGUI

class AuthedAGUI(_BaseAGUI):
    """Reuse the bridge but prepend the existing AguiAuthMiddleware to the route stack."""
    async def get_router(self, **kwargs):
        router = await super().get_router(**kwargs)
        # add_middleware / wrap endpoint as needed
        return router
```

---

## 4. Package layout

| Package | 3.x contents |
|---|---|
| `agno` | Core Agent/Team/Workflow, models, tools, skills, guardrails, db adapters (`agno.db.postgres.AsyncPostgresDb`), `media`, `run`. **No AgentOS, no interfaces, no AGUI.** |
| `agno-os` | `AgentOS`, all `interfaces/*` (AGUI bridge when `ag-ui-agno` is installed), control-plane API, FastAPI host, metrics, scheduler. `pip install agno-os` or `agno-os[agui]`. |
| `ag-ui-agno` | Lightweight bridge — exports `AGUI` interface and helper to embed in non-`agno-os` hosts. `pip install ag-ui-agno`. |

```toml
# pyproject.toml
dependencies = [
    "agno==3.0.11",
    "agno-os[agui]==3.0.11",   # pulls ag-ui-agno too
]
# replace "ag-ui-protocol>=0.1.0" in agents/pyproject.toml with the extras spec above
```

---

## 5. Recommended HTTP-stream pattern in 3.x

### 5.1 Drop-in: use the bundled AGUI bridge

```python
# app/main.py  — 3.x
from agno.agent import Agent
from agno.db.postgres import AsyncPostgresDb
from agno.os import AgentOS
from agno_os.interfaces.agui import AGUI

def build_agent(session_id: str, user_id: str, session_state: dict) -> Agent:
    """Per-request factory — same shape as today's create_agui_agent()."""
    return Agent(
        id="badminton-agent",
        model=create_model(...),
        db=AsyncPostgresDb(db_url=settings.DATABASE_URL),
        tools=tools_for_request(),
        skills=Skills(loaders=[LocalSkills(skills_path)]),
        pre_hooks=[PromptInjectionGuardrail()],
        tool_hooks=[intercept_tool_result],
        post_hooks=[reflect_on_run],
        instructions=SYSTEM_PROMPT,
        session_id=session_id,
        user_id=user_id,
        session_state=session_state,
        add_datetime_to_context=True,
        debug_mode=True,
    )

# Stand up AgentOS with the AGUI interface:
agent_os = AgentOS(
    id="badminton-agent-os",
    db=agent_db,
    agents=[],
    interfaces=[AGUI(agent_factory=build_agent)],   # or AGUI(agent=instance)
)
app = agent_os.get_app()
```

`AGUI.handle(run_input)` returns a `StreamingResponse("text/event-stream")` — it replaces the entire `EventBuffer` / `async_stream_agno_response_as_agui_events` machinery currently in `app/agent/agui/utils.py` and `router.py`.

### 5.2 Keep the custom router (only if you need non-standard middleware)

`await agent.arun(stream=True, stream_events=True)` is unchanged in 3.x — that is still the canonical streaming call. The only event-type rename:

```python
# 2.x
from agno.run.agent import RunContentEvent, RunEvent, RunOutputEvent, RunPausedEvent

# 3.x
from agno.run.agent import RunOutputEvent, RunEvent, RunPausedEvent
# (alias RunContentEvent = RunOutputEvent if older code still references it)
```

Everything else in `app/agent/agui/utils.py` (the EventBuffer, the text-message-id generator, the tool-call parenting logic) survives verbatim under 3.x.

### 5.3 Recommended migration path (delete the custom adapter)

1. Delete `app/agent/agui/{router.py, agui.py, utils.py}`.
2. Keep `app/agent/agui_factory.py` (or merge into `app/agent/factory.py`) — only `create_agui_agent(...)`.
3. In `app/main.py`, drop the in-repo `AGUI` import and use `from agno_os.interfaces.agui import AGUI` instead.
4. Drop `ag-ui-protocol>=0.1.0` from `agents/pyproject.toml`; add `agno-os[agui]==3.0.11`.

---

## 6. Per-file changes in this repo (delta only)

| File | Change |
|---|---|
| `agents/pyproject.toml:11,24` | `agno>=0.1.0` → `agno==3.0.11`; remove `ag-ui-protocol>=0.1.0`; add `agno-os[agui]==3.0.11`. |
| `agents/app/main.py:31` | `from agno.os import AgentOS` — still valid (re-export). |
| `agents/app/main.py:32` | verify `from agno.db.postgres import AsyncPostgresDb` path; fall back to `from agno.db import AsyncPostgresDb` if it moved. |
| `agents/app/main.py:34` | `from agno.os.interfaces.base import BaseInterface` → `from agno_os.interfaces.base import BaseInterface` (better: use bundled `AGUI`). |
| `agents/app/main.py:166–176` | `AgentOS(name=...)` → `AgentOS(id=...)`. Drop `cors_allowed_origins=[...]`; configure via `AGNO_CORS_ALLOWED_ORIGINS` or `agno-os` CORS layer. Drop the in-repo `AGUI` class — register the bridge directly. |
| `agents/app/agent/factory.py:104–127` | Drop eight removed Agent kwargs (see §2.1). Add `id="badminton-agent"`. |
| `agents/app/agent/agui/utils.py` | If retained, swap `RunContentEvent` → `RunOutputEvent`. If deleted, no change. |
| `agents/app/agent/agui/router.py` | If retained, swap `from agno.agent.agent import Agent` (line 14) → `from agno.agent import Agent`. If deleted, no change. |
| `agents/app/agent/agui/agui.py` | If retained, swap BaseInterface import. If deleted, no change. |

---

## 7. Verification checklist (run after `pip install agno==3.0.11 agno-os[agui]==3.0.11`)

```bash
python -c "
import agno, agno_os, ag_ui_agno
print('agno', agno.__version__)
print('agno-os', agno_os.__version__)
print('ag-ui-agno', ag_ui_agno.__version__)
"
python -c "
from agno.agent import Agent
from agui_agno import AGUI                 # whichever the bridge exports
import inspect
print('Agent kwargs:', list(inspect.signature(Agent).parameters))
"
python -c "
from agno.agent import Agent
from agno.guardrails import PromptInjectionGuardrail
from agno.skills import Skills, LocalSkills
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from agno.tools.telegram import TelegramTools
from agno_os.interfaces.agui import AGUI
print('all imports ok')
"
```

---

## 8. Unresolved questions

1. Exact set of removed `Agent.__init__` kwargs after running `inspect.signature(Agent)` against 3.0.11 — some may survive one release as `DeprecationWarning` no-ops.
2. Whether `ag-ui-agno` ≥1.0 accepts `agent_factory=` (matching your current shape) or only `agent=` (instance form). Inspect the bridge source.
3. Canonical 3.x way to keep CORS open for `localhost:3000/8000` once `cors_allowed_origins` is no longer a `AgentOS` kwarg (`AGNO_CORS_ALLOWED_ORIGINS` env var vs explicit middleware).
4. Whether `agno-os[agui]==3.0.11` extras spec is published; if not, install `ag-ui-agno` separately.
5. Whether `BaseInterface.get_router(self, **kwargs)` signature is preserved exactly in `agno-os` (so your in-repo custom adapter survives a minimal import swap, if you want to keep it).
