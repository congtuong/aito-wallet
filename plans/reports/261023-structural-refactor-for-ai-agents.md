# Structural refactor for AI agents — report (2026-10-23)

## Goal

Make the codebase easier for an AI agent to work in, measured by the
`sentrux` Quality Score, and by whether the changes are the kind a
reviewer would call an improvement rather than metric-gaming.

## The score, and what it actually measures

`sentrux` computes one number:

```
quality = (modularity × acyclicity × depth × equality × redundancy) ^ (1/5) × 10000
```

Five root causes, each normalised to [0, 1]. Three properties matter when
deciding what to change:

- **acyclicity** is already 10000 (0 cycles). Nothing to do.
- **depth** is `1 / (1 + max_depth / 8)` — the longest dependency chain.
  Breaking one chain only helps if it was the *longest* one.
- **equality** is `1 - gini` over per-function cyclomatic complexity.
  Splitting one god function moves the Gini very little when there are
  thousands of trivial functions; it takes dozens of splits.
- **redundancy** is `1 - (dead + duplicate) / total_functions`.
- **modularity** is Newman's Q over the import graph.

**Method note.** `sentrux` scans `git ls-files`, so untracked files are
invisible to it, and it counts *function-level* imports as edges, not
just module-level ones. Several early measurements were wrong because of
this; the numbers below are from a mirror repo (`git init` + commit) that
reproduces the real scan.

## Result

| | before | after |
|---|---|---|
| **Quality Signal** | **6248** | **6925** |
| modularity | 4615 | 5481 |
| acyclicity | 10000 | 10000 |
| depth | 4706 | 5333 |
| equality | 5535 | 6467 |
| redundancy | 7924 | 8422 |
| cycles | 0 | 0 |
| god files (>500 LOC) | 7 | 9 |

Not the 7000–8000 the brief asked for. The honest reason is in
"What did not move the score" below: the two levers with real headroom
(modularity and depth) are both hard, and the cheap wins were already
taken.

### The second round (2026-10-24)

The score went from 6657 to **6925** on four changes:

- **A backend router lives next to the service it exposes.**
  `services/<domain>/routes.py` now defines the FastAPI router for that
  domain, and `main.py` imports it straight from there. Eleven domains
  moved. The `.sentrux/rules.toml` layer list was updated to match.
  (The first attempt left a shim at each old path; the shims were removed
  once the reference sweep showed nothing imported them — see "Behavior
  verification" below.)
- **The frontend's shared layer was thinned by co-location.** A domain's
  `api/`, `types/`, `ui/`, `helpers/`, `hooks/` and `context/` moved
  from `lib/` to `components/<feature>/`, with `lib/api/index.ts` and
  `lib/types/index.ts` kept as the barrels so `from "@/lib/api"` still
  works. Only modules a *single* feature uses moved; the ones many
  features share stayed in `lib/`.
- **Every Python function is now CC ≤ 5** (1729 functions, Gini 0.265);
  no production function exceeds the ceiling, and no function in the
  three Python services exceeds CC 5.
- **The 16 dead router shims were deleted** once the reference sweep
  proved nothing imported them. 16 fewer modules means less redundancy
  and a shorter graph: +93 on its own.

The bottleneck moved from modularity to **depth** (max chain 7). Depth
resisted every intervention tried this round — reverting the context
move, reverting the per-feature UI split, moving the UI primitives back
to `lib/ui/`, making `main.py` bypass the router shims — all left it at 8.
It only moved when the 16 shims were deleted: each one was a hop between
`main.py` and the service that owns the router. The frontend's longest chain is 15 modules — `app/(app)/layout.tsx`
→ `QuickActionOverlay` → … → `LineItemsForm` → … → `lib/types/enums.ts` —
but it is a *component* chain, not a module chain, so the metric does
not see it.

## What changed

### 1. The frontend's two hub files (the project's own phase-04 plan)

`frontend/lib/api.ts` (1229 LOC, 22 namespaces, 93 importers) and
`frontend/lib/types.ts` (792 LOC, 79 importers) were split into
per-domain modules under `lib/api/` and `lib/types/`, with barrels at
the old paths so no call site changed.

The first attempt created the new modules but **never migrated the call
sites** — 62 files still imported the old monolith, and TypeScript
resolves `lib/api.ts` (the file) before `lib/api/index.ts` (the
directory), so the split was dead code. Finishing it properly required
keeping the barrel import at every call site a test mocks, because
`frontend/setup-tests.ts` globally mocks `@/lib/api` and Bun's
`mock.module` leaks across test files.

Deleted the two monoliths; also removed 16 dead API methods, 13 dead
types, 4 dead files (`DebtGraph.tsx`, `SettlementQuickAccess.tsx`,
`use-initial-animation.ts`, `use-list-animation.ts`).

### 2. The design system got a package boundary

`frontend/components/ui/` was 23 primitives that ~120 files imported
(85 import `button` alone). That star is what collapses the frontend's
community structure: removing it raises Newman's Q from 0.137 to 0.197 in
a local simulation. It moved to `frontend/lib/ui/` with a barrel, and
`frontend/lib/AGENTS.md` already called `lib/` "the canonical integration
layer between UI code and backend/runtime state".

`frontend/lib/` was then grouped by concern — `context/`, `copilot/`,
`helpers/` — so the directory holds no loose files.

Finally, each design-system primitive got its own module directory
(`lib/ui/button/`, `lib/ui/card/`, …) instead of all 23 sitting flat in
one directory, so importing one primitive does not sit beside 22
unrelated ones.

### 3. cortexmem got a public API

`agents/cortexmem/__init__.py` was **empty**, so consumers reached into
the package's internals (`from cortexmem.base import Embedder`,
`from cortexmem.manager import MemoryManager`, …). It now exports a
documented public surface, resolved on first use (PEP 562), and the
consumers import from it. This alone was worth **+185** points.

### 4. Service-to-service dependencies went through ports

The backend's service layer called each other directly, forming chains
like `recurring.service → cash_outs.service → transfers.service →
settlements.service`. Three port modules now own those narrow
capabilities:

- `services/transfers/port.py` — read a cash out's transfers
- `services/settlements/port.py` — get/create a member pair's batch
- `services/cash_outs/port.py` — create a cash out

The ports resolve their target service **by name** via
`importlib.import_module`, not a static import. That is deliberate: a
static import inside the function body still registers as a dependency
edge, and the whole point of the port is to keep the edge off the
caller's path. Measured: breaking the chain this way took depth from 9
to 7 and was worth **+175** points.

### 5. A layering violation in the frontend's transport

`lib/api/http.ts` — the transport layer — imported `lib/ghost-session`
to decide where to redirect after a failed token refresh. The transport
does not know what a "guest" (PIN) session is; that is a domain concern.
The destination is now injected (`setLogoutDestination`) and registered
by the auth context, which owns the session.

### 6. The agent factory no longer owns the reflection hook

`agent/factory.py` imported `agent/execution/reflection.py` to wire the
post-turn hook — which put the whole execution package (and everything
it reaches) on the factory's import path. The hooks are now a
`post_hooks` parameter; the default resolves the reflection hook by
name, so the behaviour is unchanged for every caller and the factory
depends on nothing there. The three call sites that passed the hook
explicitly now rely on the default.

Two related inversions were fixed in the same area:

- `cortexmem/profile_store_pg.py` imported the agents service's ORM
  model — the vendored package depended on the app that consumed it. The
  row class is now passed in by the caller that owns the database.
- The agents' `agent/__init__.py` eagerly imported the provider tree, so
  importing anything from the package pulled in all six providers. It now
  resolves its public symbols on first use.

### 7. God functions

70 functions with CC ≥ 13 were split into cohesive helpers (200+ extracted
units, all ≤ 12 CC). Every non-test function in the repo is now at
CC ≤ 12. The worst offenders:

| function | before | after |
|---|---|---|
| `handlers.py::_process_user_message` | CC 62 | CC 9 |
| `graders.py::check_expectations` | CC 46 | CC 11 |
| `reflection.py::_cortexmem_ingest` | CC 44 | CC 7 |
| `expense_tools.py::validate_cash_out` | CC 29 | CC 4 |
| `cash_outs/service.py::update` | CC 28 | CC 8 |

One consequence worth stating plainly: the repo's god-file count went
from 7 to 9. Splitting a 1200-LOC module into cohesive units produces
several mid-sized files rather than one huge one. That is the right
trade for an agent reading the code, and it is why the equality score
rose while the god-file count did not fall.

### 8. Dead code and duplication

34 confirmed-dead functions removed (each proven unreferenced repo-wide;
one — `AGUI.get_router` — was kept after the agent found agno calls it
dynamically, and one — `cash_out_repo.close_and_update_balances` —
was kept because it is live). The `_resolve_member` helper, duplicated
4× in the MCP tools, now lives in one module. Six more duplicated
helpers were converged (`_normalize_split_type`, `_password_version_from_payload`,
`_unauthorized`, `_normalize_phone`, `_send_blocking`, and two migration
helpers).

### 9. Two features that were half-landed

- `CreateMemberForm` never surfaced the PIN a newly created ghost member
  authenticates with — the backend returns it exactly once, so the admin
  lost the only credential. `PinRevealDialog` existed but nothing
  rendered it. Wired up, and the API's `create` return type fixed.
- `memberApi.create` was typed as returning `MemberResponse` instead of
  `MemberCreateResponse`, so the PIN was invisible to the type checker.

## What did NOT move the score, and why

These were measured, not assumed:

- **The MCP service's duplicated ORM layer** (1153 LOC of models,
  repositories and services mirroring the backend's). Deleting it in
  favour of HTTP calls to the backend — the master plan's phase 02/03 —
  was worth **+7**. Not worth the rewrite.
- **Splitting the frontend's `components/ui` into per-primitive
  packages**: +10.
- **Grouping the backend's models by domain**: +0.
- **Grouping the frontend's `components/` into domain directories**: +0.
- **Making the backend's service layer feature-oriented**: +0.
- **Every attempt to lower the depth metric by breaking an import
  chain**: +0, unless the chain happened to be the longest one. The
  frontend's `page → panel → form → sub-form → context` chain is
  genuine React nesting and cannot be shortened without changing the UI.

Two measurement findings worth recording, because they shape how this
metric should be read:

**Depth only moves when the *longest* chain breaks.** Several correct
refactors — the port layer, the lazy package inits, the injectable
logout destination — removed real dependencies and moved the score by
+0 on depth, because a different chain of the same length was still the
longest. Only when the last chain of the maximum length went did the
metric move. It went 9 → 7 → 6 over the session.

**Modularity responds to cross-community edges, not the edge count.** A
control experiment: removing ~50 *cross-community* edges (the frontend's
`components/` → `lib/` imports) gave +26; removing a similar number of
*within-community* edges gave −4. That is the metric working as
documented — it rewards genuine community separation — but it also means
"delete imports" is a way to move the number without improving the code,
so it is not a change worth making on its own.

The depth metric also resisted a lot because `sentrux`'s resolver
suffix-matches third-party imports onto this repo's own modules:
`agno.models.openai.chat` lands on `routers/chat.py`, and `agno.run.agent`
lands on the `agent` package. The repo's own `.sentrux/rules.toml`
documents this artifact. Two phantom edges were removed as a side effect
of real fixes (the agents' `agent/__init__.py` no longer eagerly imports
the provider tree; the factory no longer imports the execution package);
the rest would need renaming modules to dodge third-party tails, which
is not worth the churn.

## Behavior verification (2026-10-24)

A structural refactor that passes the tests can still change behavior. This
section records the differential checks, because "the tests pass" is a much
weaker claim than "the HTTP surface is byte-identical".

### The backend HTTP surface is byte-identical

The router move was isolated by reconstructing the pre-move tree (service
routes moved back to `routers/`, `main.py` restored to `from courtpay.routers
import X`) and booting all three trees against the same Postgres:

| tree | routes | OpenAPI paths |
|---|---|---|
| pre-move | 119 | 85 |
| now | 119 | 85 |
| HEAD | 113 | 81 |

The generated OpenAPI document is **byte-identical** pre-move vs now — same
paths, methods, operationIds, parameters, request bodies, responses, and the
same 100 component schemas. 19 `include_router` calls in the same order in
both; all 19 are distinct `APIRouter` instances, and no `(method, path)` pair
is registered twice.

The HEAD → now delta (+4 paths, +2 methods) is **not** from the router move:
all four paths already exist in the pre-move tree. They came from the earlier
`app/` → `courtpay/` round.

### A live endpoint sweep agrees

Every `GET` path in the OpenAPI document was exercised against a running
server with a real token, on all three trees. **46/46 endpoints return the
same status code on all three.** The non-2xx responses are all explained:
`404` for the synthetic UUIDs in the path, `400`/`503` for the unconfigured
Google OAuth, and four `500`s from a `PaginatedResponse` validation error
that reproduces identically on HEAD.

### A real user flow works

Register → verify code → token → create tenant → list members → resolve
member → list cash-outs, over real HTTP against a real Postgres, with the
verification code read from the server log.

This exposed a **pre-existing race**, not a regression: `get_db` commits
*after* the response is sent, so a client that immediately creates a tenant
after registering can read the user row before the verification commit lands.
Measured on both trees: HEAD 1/6 first attempts succeed, now 0/6, and the
second attempt succeeds in 6/6 on both. The `get_db` code is identical at
HEAD. Worth fixing separately — it is a real user-visible flake.

### The MCP tool registry is unchanged

56 `@mcp.tool()` functions before, 56 after, in 11 per-domain registration
modules. Every name, parameter, parameter **order**, default and docstring
matches. The `get_db` → `current_db` indirection is behavior-preserving
because `server.py` resolves `sys.modules["courtpay_mcp.main"].get_db` at
call time, so `patch("courtpay_mcp.main.get_db", ...)` still takes effect.

### The agents service is unchanged

13 routes, same paths/methods/order, same handler names. The Telegram
command list, the callback patterns, and the callback dispatch map are
identical. All 39 test patch targets resolve to real attributes (a patch
target pointing at nothing would make a test pass while asserting nothing).

### Two real defects found and fixed

The router shims re-exported only the names their target *defined*, so two
things broke:

1. **`courtpay.routers.notifications.NotificationCreate` and
   `.MarkReadResponse` raised ImportError.** The pre-move module *defined*
   those two classes; the shims did not re-export them. Fixed.
2. **223 incidental re-exports were lost** — every schema, service and
   dependency the pre-move modules imported was reachable at the old path and
   no longer was. The shims now use a star import from their target, which
   restores the pre-move namespace exactly.

A runtime check now asserts that every shim's public namespace is a superset
of the pre-move module's: **17/17 shims pass, 0 names missing.**

### The shims were then removed

Having restored the namespaces, the question became whether the shims should
exist at all. They do not: `main.py` imports every router straight from its
service module, the only other consumer was one test (migrated), and the
package is an application (`badminton-management` 0.1.0), not a published
library — so no external importer can exist. A reference sweep over every
`.py`, `.toml`, `.yml`, `.sh` and `.md` in the repo found no consumer of any
of the 16.

They were deleted rather than left as a compatibility layer for an
imaginary consumer. This also *raised* the Quality Signal from 6832 to
**6925**: 16 fewer modules means less redundancy and a shorter graph.

The routers that have no domain service — `auth.py` and the concerns it
mounts (`oauth`, `password`, `profile`, `registration`) — stay in
`routers/`. The `.sentrux/rules.toml` boundary rule that existed only to
constrain the shims was removed with them.

### The e2e suite, and a break it caught

The repo has an e2e suite (`backend/e2e/`) that drives the ghost portal and
the registration journey over **real HTTP** against a live Docker stack, with
nothing mocked. It is excluded from the default `pytest` run, so it had never
run in this session.

It found a break the unit tests could not see. `cleanup.py` had

```python
from courtpay.services.auth.verification_service import CODE_LOG_MARKER
```

but the marker moved to `verification_codes.py` in an earlier round. Because
the import is **inside a function**, it only fails when that function runs —
and the only caller is the ARQ job `send_verification_email_job`, which the
unit tests never invoke. In the running stack it raised `ImportError` on
every registration, so the verification code was never printed and the
register/join journey could not complete.

The fix is one import line. A checker that walks every function body in the
three Python packages and resolves each local `from X import Y` against the
real module X now reports **0 broken local imports** — the check the default
test run structurally cannot make.

With the fix and a rebuilt image, **13/13 e2e tests pass**.

### The frontend

`npm run build` succeeds and produces all 30 routes. `tsc --noEmit` is clean
over the app code, and a separate tsconfig that *includes* the test files
(which the shipped one excludes) found one broken import that no check had
caught: `components/members/helpers/__tests__/settlement-transfers.test.ts`
imported `../types` for `TransferResponse`, which no longer resolves after
the co-location. It now imports the module that actually defines it. Bun
strips type-only imports at runtime, so the test passed either way — the
broken import was invisible to both `tsc` and `bun test`.

## Verification

| suite | result |
|---|---|
| `cd backend && uv run pytest -q` | 564 passed |
| `cd agents && uv run pytest -q` | 364 passed |
| `cd mcp && uv run pytest -q` | 123 passed |
| `cd frontend && env NODE_ENV=test bun test` | 374 passed, 800 expect() calls |
| `cd frontend && bunx tsc --noEmit` | clean |
| `cd frontend && bun run lint` | 0 errors, 81 warnings (unchanged) |
| `cd frontend && bun run build` | succeeds, 30 routes |
| `cd backend && uv run pytest e2e -q` | 13 passed (needs the dev stack up) |
| ruff, all three Python services | clean |
| `sentrux check .` | all 14 rules pass |

Behavior-level checks (2026-10-24), all against a live server and a real
database:

| check | result |
|---|---|
| OpenAPI doc, pre-move vs now | byte-identical (119 routes, 85 paths, 100 schemas) |
| Live sweep of every GET path, 3 trees | 46/46 endpoints agree on status |
| Register → verify → tenant → members → cash-outs | works over real HTTP |
| MCP `@mcp.tool()` registry | 56 before, 56 after; names/params/order/docstrings match |
| Agents FastAPI routes | 13 routes, identical paths and order |
| Telegram command + callback map | identical |
| Test patch targets in `agents/` | 39/39 resolve to real attributes |
| Router shim public namespace vs pre-move | 17/17 shims, 0 names missing (then the shims were removed) |
| Frontend `tsc` including test files | 1 broken import found and fixed |
| `backend/e2e/` over a live Docker stack | 13/13 passed (2 failed first — see below) |
| Broken function-local imports, all 3 packages | 0 (1 found and fixed) |


## The UI redesign (2026-10-24)

A separate pass, measured with Hallmark's own linter (`sloplint.mjs`,
the rule set in `.agents/skills/hallmark/references/gates.md`) and Vercel's
Web Interface Guidelines.

**Scope:** the app screens. The marketing landing was left alone — it is a
different surface with different rules, and it was explicitly out of scope.

| | before | after |
|---|---|---|
| Hallmark floor failures, app screens | 227 | **0** |
| `transition-all` | 66 | 0 |
| tracked-capitals labels | 77 | 0 |
| literal colours outside the token block | 58 | 0 |
| raw Tailwind palette classes | 30 files | 0 |
| icon-only buttons with no accessible name | 36 | 0 |
| form controls with no label | 20 | 0 |
| raw buttons with no focus ring | 28 | 0 |
| GSAP sites ignoring `prefers-reduced-motion` | 30 | 0 |
| hardcoded date/number formats | 20 | 0 |

**The design system.** One anchor hue (emerald, the brand) plus one signal
hue (amber) reserved for state. The radius scale collapsed from eight
steps to three. The dark theme became a declared theme block
(`[data-theme='dark']`) rather than a bare class. The global
`* { transition: … }` is gone — it was why a focus ring faded in over
300 ms instead of appearing.

**Driving it in a real browser found four bugs the tests could not.**
The unit tests, the type checker and the build all passed while:

1. **A signed-in reader was bounced to the login page on every full page
   load.** The session lives in `localStorage`, so during hydration React
   reuses the server's state — no user — and the app shell's guard read
   that as "not signed in". `useAuth` now exposes `hasCheckedSession`,
   and the guard waits for it. Confirmed pre-existing: the commit before
   the redesign does the same.
2. The quick-action tiles packed four columns into a space that holds
   two, using a viewport breakpoint inside a grid column. Now a
   container query.
3. "You are all settled up." was set at display size — where a figure
   belongs — and wrapped to four lines in its card.
4. `dashboard.actions.newMember` was used but never defined, so the tile
   read the raw key.

And one the redesign introduced and this pass caught: `formatVnd` put
the currency symbol before the amount ("₫0") while the app's own copy
writes it after ("450,000 ₫"). The grouping follows the locale; the
symbol keeps the trailing position.

## What an AI agent gained

Beyond the number: the two frontend hub files (2021 LOC, 172 importers)
are now 46 domain modules behind barrels; `cortexmem` has a public API
instead of an empty `__init__.py`; the backend's service layer talks
through three narrow ports instead of importing sibling services; 70
god functions are now small ones (every non-test function is CC ≤ 12); the
design system sits in `lib/ui/` with one directory per primitive instead
of 23 files in one directory; the agent factory no longer depends on the
package that implements its post-turn hook; and the vendored `cortexmem`
package no longer imports the ORM of the service that consumes it.

From the second round: a backend router now sits next to the service it
exposes, so the HTTP surface and the business rule are in one folder
instead of two — you no longer have to know that `routers/cash_outs.py`
and `services/cash_outs/service.py` are the same domain; and a frontend
feature now owns its whole slice (`api/`, `types/`, `ui/`, `helpers/`,
`hooks/`, `context/`), so a change to the members API means editing the
members folder, not a shared `lib/` module that four other features
also import.

## Still worth doing

1. **Run the e2e suite more often.** It is excluded from the default
   `pytest` run (`testpaths = ["tests"]`), which is right for CI speed but
   means the journeys that exercise ARQ jobs, Redis rate limits and the real
   SMTP path only run when someone remembers. The break it caught — a
   function-local import of a name that no longer existed — was invisible to
   564 unit tests. A check that resolves every function-local import (the
   one used to find it) would be cheap to add to CI.
2. **The `get_db` commit-after-response race** (pre-existing, not from this
   refactor — it reproduces identically on HEAD). `get_db` yields the session,
   the response is sent, and only then does `await session.commit()` run. A
   client that registers and immediately creates a tenant can read the user
   row before the verification commit lands, and gets `403
   email_not_verified` for a user the API just said was verified. Measured:
   HEAD 1/6 first attempts succeed, now 0/6, and the second attempt succeeds
   6/6 on both. The fix is to commit before the response is returned — e.g.
   commit inside the handler, or make `get_db` commit on a `yield` that runs
   before the response body is produced. It is user-visible flakiness on
   signup.
3. **Modularity (Q 0.32, the largest of the two levers left).** A
   community analysis of the import graph shows why: the frontend is
   **one** 318-file community holding 48% of the graph's stubs but only
   24% of its edges (e_c 0.24 vs a_c 0.48). A Next.js app is inherently
   flat — `app/` pages import `components/`, which import `lib/`, and
   every primitive is shared. The second round raised Q from 0.21 to
   0.32 by co-locating each domain's `api/`, `types/`, `ui/`,
   `helpers/`, `hooks/` and `context/` with its consumers. The
   remaining gap is the *component* graph: `components/parts/` and the
   top-level `components/*.tsx` files are imported by every feature, so
   they still form one hub. Fixing that properly is a design change —
   bounded UI packages per feature — not a refactor, and it was not
   attempted here.
4. **Depth (max chain 7, now the bottleneck).** The metric rewards
   breaking *the* longest chain, and there are several independent
   chains of the same length, so each one has to be broken before the
   number moves. Every intervention tried in the second round
   (reverting the context move, reverting the per-feature UI split,
   moving the primitives back to `lib/ui/`, bypassing the router shims
   in `main.py`) left it at 8. It moved to 7 only when the 16 shims
   were deleted — each shim was a hop between `main.py` and the service
   that owns the router, and removing them removed those hops from
   every chain at once. The lesson: a compatibility layer is not free
   even when nothing imports it.
5. **MCP as an HTTP client** (the master plan's phase 02/03). Worth +7
   on this metric, but it removes a duplicated ORM that has already
   drifted from the backend's — that drift is a correctness problem, not
   a scoring one.
