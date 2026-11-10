# courtpay/services/agents

## Overview

The agent-session surface: chat sessions a member opens inside a tenant,
backed by the `agent_sessions` table. A thin router + service pair — the
domain is small enough that no further mixin decomposition is warranted.

## Interface

### `routes.py` — router prefix `/api/t/{tenant_id}/agents`, tag `Agents`

- `GET /api/t/{tenant_id}/agents/sessions` → `AgentSessionListResponse` — list chat sessions for the current member in this tenant.
- `POST /api/t/{tenant_id}/agents/sessions` → `AgentSessionResponse` — create a new chat session.
- `GET /api/t/{tenant_id}/agents/sessions/{session_id}` → `AgentSessionResponse`.
- `PATCH /api/t/{tenant_id}/agents/sessions/{session_id}` → `AgentSessionResponse` — update the messages or the name.
- `DELETE /api/t/{tenant_id}/agents/sessions/{session_id}` — delete a chat session.

### `service.py`

- `AgentService`
  - `list_sessions(...)`
  - `create_session(...)`
  - `get_session(...)`
  - `update_session(...)`
  - `delete_session(...)`

## Invariants

- **Every session is scoped to a tenant *and* a member.** A session belongs
  to the tenant in its route and to the member that created it; a member
  cannot read, update or delete another member's session.
- A session's `external_session_key` links it to the provider-side
  conversation; it is stored on the session row, not derived.
- Deleting a session is a hard delete of the row — there is no soft-delete
  flag on `agent_sessions`.

## Side Effects

- Database reads and writes on `agent_sessions` (and the session's
  conversation payload).
- No outbound network calls: the agent provider is not invoked from this
  package.

## Verification

- Run: `cd backend && uv run pytest`
