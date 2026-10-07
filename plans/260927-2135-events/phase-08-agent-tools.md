---
phase: 08
title: Agent tools — copilot event management
depends_on:
  - phase-03-backend-routers-tests
files_added:
  - agents/app/agent/tools/events.py
files_edited:
  - agents/app/agent/factory.py
---

# Phase 08 — Agent tools

## Goal

Expose four copilot tools so the badminton assistant can manage events via chat. Mirror existing tool wrappers (e.g. `agents/app/agent/tools/cash_outs.py` if present, else inspect factory.py for the registration pattern).

## File-by-file

### `agents/app/agent/tools/events.py` (NEW)

Four tool functions. Each delegates to the backend HTTP client already used by other tools (likely `httpx.AsyncClient` with the user's JWT forwarded, OR a thin service-layer wrapper). Inspect `agents/app/agent/tools/` to match the existing pattern.

```python
# Pseudocode — match actual pattern from existing tools
async def event_create(*, title: str, description: str | None = None, event_date: str | None = None, location: str | None = None) -> dict:
    """Create a new event in the current tenant."""
    ...

async def event_list(*, status_filter: str | None = None) -> list[dict]:
    """List events in the current tenant, optionally filtered by status."""
    ...

async def event_vote(*, event_id: str) -> dict:
    """Cast the current user's vote on an event."""
    ...

async def event_convert(*, event_id: str, paid_by_member_id: str, total_amount: int, split_type: str, custom_amounts: dict[str, int] | None = None, percentages: dict[str, int] | None = None) -> dict:
    """Convert a closed event to a CashOut."""
    ...
```

Each tool:

- Validates inputs (enum checks on `split_type`, positive `total_amount`)
- Fetches the user's `tenant_id` + `member_id` from the agent context (how `cash_out_create` does it)
- Calls the backend via existing HTTP client pattern
- Returns a compact dict (event_id, vote_count, cash_out_id) for the LLM to format
- Raises clear error on backend failure (propagated to the agent as tool error)

### `agents/app/agent/factory.py` (EDIT)

Add the four tools to the badminton-agent tool list. Pattern: locate the existing tool registration block (likely `tools = [...]` or `Agent(tools=[...])`) and append:

```python
from app.agent.tools.events import event_create, event_list, event_vote, event_convert
...
tools=[
    ...,
    event_create,
    event_list,
    event_vote,
    event_convert,
]
```

Re-export from `agents/app/agent/tools/__init__.py` if that module exists.

## Acceptance

- [ ] `cd agents && uv lock && uv sync` clean
- [ ] `cd agents && uv run python -c "from app.agent.tools.events import event_create; print('ok')"` exits 0
- [ ] `cd agents && uv run pytest -x --tb=short` exits 0
- [ ] `cd agents && uv run ruff check .` exits 0
- [ ] Manual chat test: "List open events in my tenant" → returns list; "Vote on event X" → returns vote_count.
- [ ] `docker compose build agents` succeeds; container starts; AG-UI round-trip completes; tool calls appear in trace.
