# Docs

Start here. This tree is the authority for **why** and **where**; the code owns
**what** and **how**. Pick the row that matches the task and follow it — no
need to read the tree.

| I need to… | Read |
|---|---|
| understand what the system is and how the services fit | [architecture/overview.md](architecture/overview.md) |
| touch the REST API, routers, worker, auth boundary | [architecture/backend.md](architecture/backend.md) |
| touch routes, components, `lib/api`, design primitives | [architecture/frontend.md](architecture/frontend.md) |
| change the MCP server or the assistant's tools/skills | [architecture/agents-mcp.md](architecture/agents-mcp.md) |
| add a table, migration or derived field | [architecture/data-model.md](architecture/data-model.md) |
| change balances, expenses, transfers, settlements, payments | [domain/money.md](domain/money.md) |
| change events, RSVP, event notifications | [domain/events.md](domain/events.md) |
| change the outbox, channels, action links, delivery | [domain/notifications.md](domain/notifications.md) |
| change identity, PIN/ghost access, roles, emails | [domain/members-auth.md](domain/members-auth.md) |
| run, test, deploy or debug the stack | [operations/setup.md](operations/setup.md), [testing.md](operations/testing.md), [deploy.md](operations/deploy.md), [troubleshooting.md](operations/troubleshooting.md) |
| explain a product flow to a user/admin | [features/](features/), [guides/tutorial.md](guides/tutorial.md) |
| decode a domain term | [glossary.md](glossary.md) |
| read a past audit/plan (stateful evidence) | [history/](history/) |

## Conventions

- One claim, one owner. A per-directory `EGM.md` only carries invariants and
  gotchas for that directory, then points here; it never repeats a domain rule.
- Paths, commands, env keys and tool names must be checked against the source
  before they are written here.
- No dates, issue ids or phase labels in this tree; stateful material lives in
  `history/` and `plans/`.
- `plans/` is stateful and outside this authority path.
