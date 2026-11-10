---
title: "Make Redis the read cache, not just the rate-limit store"
description: "The backend already runs Redis but only uses it for auth counters, join limits and the arq broker. One read-through cache exists (debt summary), it is invalidated inconsistently, its client is rebuilt per request, and pattern eviction uses blocking KEYS. This plan turns the existing CacheService into a shared, versioned, measured read cache for the hot tenant reads."
type: feature
priority: P1
effort: 3d
status: draft
created: 2026-11-09
branch: main
tags: [backend, redis, caching, performance, correctness]
---

# Make Redis the read cache, not just the rate-limit store

## Outcome

The dashboard/reports reads that currently run the same aggregates on every
request are served from Redis, every cached value has a bounded staleness
window, and every mutation path invalidates the tenant's cached read *after*
commit. A single Redis connection pool is reused for the process lifetime.
A cache outage degrades to database reads; it does not hang, and it does not
weaken the security counters that already depend on Redis.

## Constraints

- **Security counters keep failing closed.** `GhostLoginService(strict=True)`
  and the join limiter must not be converted to best-effort. Read caches are
  the opposite: fail open.
- **Post-commit invalidation only.** `get_db` commits after the route returns.
  Invalidating before commit lets a concurrent reader repopulate the key with
  the pre-commit value. Reuse `session.info["post_commit_tasks"]`
  (`courtpay/database.py:18`) for request paths; worker jobs that call
  `async_session()` directly invalidate explicitly after their own commit.
- **Single uvicorn process today** (`backend/Dockerfile` CMD, no `--workers`),
  so an in-process single-flight lock is sufficient; a cross-process lock is
  out of scope. The cache must still be correct if the process count grows.
- **No new infrastructure.** Same Redis instance/DB as arq and the counters;
  namespaced keys only.
- **Layering.** The cache helper stays under `courtpay/services/cache/`;
  routers reach it through a FastAPI dependency, services maybe through the
  existing `CacheService` Protocol. `sentrux` rules still apply
  (per-function CC ≤ 5, no new cycles).
- Vietnamese money values are integers; cache payloads are JSON, not floats.

## Non-goals

- Caching `User` / `TenantMember` auth resolution. It runs on every request
  (2 queries) but touches revocation and `auth_version` semantics; a separate
  design with an explicit version check is required first.
- Caching paginated list payloads (`/api/transfers`, `/api/cash-outs`,
  `/api/events`). Key explosion (page × page_size × filters) for payloads
  that can be hundreds of KB is a bad first trade.
- HTTP/CDN/nginx response caching, ETags, or a write-behind/write-through
  cache. This is read-through cache-aside only.
- Database index work. It is complementary and cheap (a composite
  `transfers(tenant_id, status)` index would help the summary aggregates),
  but it is a separate change.
- Replacing the arq broker or moving the process-local registration limiter
  to Redis.

## Acceptance criteria

1. `grep -rn "RedisCacheService()" backend/courtpay` shows no per-request
   construction outside the shared factory/dependency. Under concurrent load,
   `redis-cli CLIENT LIST` shows one pool per process, not one per request.
2. No domain code calls `clear_pattern`; invalidation is a version bump, and
   the `KEYS` command is no longer issued by the backend (verify with Redis
   `MONITOR` during the integration test).
3. For every mutation in the coverage list below, an integration test proves
   the cached read is fresh on the next request (no 600 s stale window).
4. The measured hot reads (Phase 0 baseline vs Phase 3) issue zero aggregate
   queries on a cache hit, and the cached response equals the uncached one.
5. With Redis stopped: read endpoints still return 200 from the database;
   ghost login and the join limiter still fail closed; requests fail within
   the configured socket timeout instead of hanging.
6. `cd backend && uv run pytest` is green, including the new cache tests.

## Evidence — current state (inspection, not assumption)

| Finding | Evidence |
|---|---|
| Redis is used for counters, not reads | `services/auth/ghost_login.py`, `services/tenants/rate_limit.py`, `auth/jwt.py` (jti denylist), `tasks/worker.py` (arq broker) |
| Exactly one read-through cache exists | `services/transfers/summary.py:20-71` — debt summary, TTL **600 s**, key `tenant:{tenant}:member:{member\|none}:summary` |
| Cache client is constructed per request | `services/transfers/routes.py:41-43,66-69,126-128,159-161`; `services/payments/routes.py:30-33`; `services/payments/webhooks.py:44-46`; `services/tenants/routes.py:172-176`; `auth/jwt.py:49-56,61-67` |
| Pattern eviction is blocking `KEYS` | `services/cache/service.py` `RedisCacheService.clear_pattern` → `client.keys(pattern)` |
| Invalidation coverage has gaps | cash-out close/cancel/delete mutate `Transfer` rows directly (`services/cash_outs/lifecycle.py:237-273,318-325,352+`) with **no cache dependency**; `SettlementService.__init__` has no cache parameter (`services/settlements/service.py:26-31`) |
| Payments/transfers do invalidate | `services/payments/{manual,payment_webhooks,reviews}.py`; `services/transfers/{service,updates}.py` |
| Hot read bundle is 9 parallel calls | `frontend/lib/hooks/use-tenant-dashboard-data.ts:57-72` — tenant, members(100), cash-outs(5), cash-outs(100), transfers(100,progressing), transfers(100), report summary, debt summary, recurring |
| Report summary is 4 aggregates | `services/reporting/service.py:50-88` |
| Notifications are polled every 30 s per client | `frontend/components/NotificationPopover.tsx:85`, `components/share/parts/PortalNotificationsBell.tsx:54`; backend list is 3 queries (`services/notifications/service.py:list_for_user` + `_member_ids_for_user`) |
| No socket timeouts on the Redis client | `services/cache/service.py` `RedisCacheService._get_client` |
| No Redis health probe or eviction config | `main.py:75-77` returns `{"status":"ok"}`; `docker-compose*.yml` run `redis:7-alpine` with no `maxmemory` / policy |
| Existing tests cover only in-memory + strict failure | `backend/tests/test_caching.py`, `test_cache_strict.py` (7 passed, run 2026-11-09) |

### Correctness issues that exist today

1. **Stale debt summary for up to 10 minutes** after a cash-out is closed,
   cancelled or deleted, and after settlement batch creation/cancellation:
   those paths mutate `Transfer` rows without invalidating the summary key.
2. **Invalidation can be lost on Redis hiccups**: `clear_pattern` swallows
   errors even when `strict=True`, unlike the rest of the class.
3. **Connection churn**: every payment/transfer/join request builds a new
   `RedisCacheService`, and thus a new `redis.asyncio` client + pool, which is
   never closed. This is a leak under concurrent webhook traffic.

## Design

### Key namespace

```
cp:v1:t:{tenant_id}:{domain}:ver          -> integer, no TTL (INCR)
cp:v1:t:{tenant_id}:{domain}:v{ver}:{...} -> cached payload, TTL
```

- Domains: `members`, `cashouts`, `transfers`, `reports`, `notifications`.
- A read resolves the domain version and builds the data key from it; the
  version GET and the data GET go out in **one pipeline**, so versioning costs
  no extra round trip.
- A write bumps one or more domain versions with `INCR` **after commit**. This
  is O(1): no scan, no key enumeration, no lost keys. Orphaned payload keys
  expire by TTL, so memory drains itself.
- Composite reads declare their dependencies: the report summary is under
  `reports` and is bumped by both cash-out and transfer mutations.
- Coarse invalidation is deliberate: one bump per domain per mutation is
  cheaper to reason about and to test than tracking per-key dependencies.

### Cache helper

`courtpay/services/cache/tenant_cache.py` (composition over the existing
`CacheService` Protocol, not a new inheritance tree):

```python
async def get_or_load(
    tenant_id, domain, suffix, ttl, loader
) -> Any: ...          # version → key → get → on miss: single-flight loader → set
async def invalidate(tenant_id, *domains) -> None: ...   # INCR versions, best-effort
def schedule_invalidation(session, tenant_id, *domains) -> None: ...
```

- `loader` is an `async` callable returning a JSON-serializable payload.
- Per-process single-flight: a `dict[str, asyncio.Lock]` guarded by an
  `asyncio.Lock`; entries are dropped when the lock is released. Prevents the
  expiry stampede when many clients poll at once.
- All failures are best-effort on the read path (log + fall through to the
  loader) and never mask a real exception raised by the loader.

### Client lifetime

- `courtpay/services/cache/client.py`: build one `redis.asyncio.Redis` from
  settings with `socket_connect_timeout=0.2`, `socket_timeout=0.5`,
  `health_check_interval=30`, `decode_responses=True`.
- Create in `lifespan`, store on `app.state`, close in the shutdown half.
- `get_cache()` FastAPI dependency returns a `RedisCacheService` bound to that
  client; routers stop importing/constructing the class.
- `jwt.py` and worker/task code reach the shared client through a module-level
  accessor with the same lazy init, so non-request callers stay simple.

### Invalidation call sites (coverage list)

| Domain | Mutation paths to bump |
|---|---|
| `transfers` | `TransferService.create/update/delete`, payment webhook credit, manual payment, payment review |
| `cashouts` | cash-out create/update/close/cancel/delete (`services/cash_outs/*`), recurring run that creates one |
| `reports` | everything above that changes a closed cash-out or completed transfer |
| `members` | member create/update/archive/merge/role change (`services/members/*`) |
| `notifications` | `NotificationOutbox.enqueue` commit, mark-read / mark-all-read |

Replace the existing `clear_pattern(f"tenant:{id}:*")` calls with
`schedule_invalidation(...)`; keep `clear_pattern` on the Protocol only for
tests/migrations and switch it to `SCAN`.

### Cached reads (Phase 3, in priority order)

| Endpoint | Queries avoided | Domain | TTL |
|---|---|---|---|
| `GET /api/tenants/{id}/reports/summary` | 4 aggregates | `reports` | 60 s |
| `GET /api/tenants/{id}/reports/monthly` | 3 aggregates | `reports` | 300 s |
| `GET /api/transfers/{id}/debt-summary` | 2 aggregates | `transfers` | 60 s |
| `GET /api/notifications/{id}` (tenant feed) and `/me` | 2-3 queries, polled 30 s | `notifications` | 45 s |
| `GET /api/members` page 1, no filters (only if baseline justifies) | 2 | `members` | 60 s |

Debt summary also gets restructured: cache the **tenant-wide slice**
(`total_pending_amount`, counts) once per tenant, and the per-member slice
(`my_*`) per member. Today every member's key recomputes the tenant-wide
aggregates, so a 30-member group does 30× the same work.

## Trade-offs

| Approach | Load-bearing assumption | Fails first when |
|---|---|---|
| **A. Targeted cache-aside + per-domain version keys (recommended)** | the hot reads are a small set of tenant-scoped aggregates, and coarse invalidation is acceptable | a paginated/filter list dominates real traffic, where the key space explodes |
| B. Transparent caching at the repository/ORM layer | model reads map cleanly to cache keys | a read is a multi-table aggregate (all of the above) or any write touches a model the cache doesn't know about; invalidation becomes guesswork |
| C. HTTP response cache at nginx (ETag/micro-cache) | responses are cheaply keyable and invalidatable at the edge | per-user auth scoping and tenant mutations — nginx cannot bump on a domain event, so it can only use very short TTLs and still serve stale money values |

A is the smallest change that satisfies the contract: it reuses the existing
Protocol, keeps invalidation explicit and testable per mutation path, and can
be abandoned cheaply (delete the helper, restore direct reads).

## Better approaches

```
Better approaches: none — the requested direction (use Redis as a read cache)
is right for the measured hot path. The material delta is *how*: version-key
invalidation instead of blocking KEYS, and one shared client instead of one
per request.
```

## Phases

### Phase 0 — Baseline (measure before optimizing)

Files: throwaway script under `backend/scripts/` (deleted before commit).

1. Seed a tenant with realistic volume (e.g. 30 members, 1k transfers, 200
   cash-outs) against the dev DB.
2. Count SQL statements per request with an SQLAlchemy
   `before_cursor_execute` listener, and time p50/p95 for: report summary,
   monthly, debt summary, notifications list, members list, cash-out list,
   transfer list.
3. Record the dashboard bundle (9 calls) total query count.

Acceptance: a baseline table in this plan's `reports/` folder; the Phase 3
targets are chosen from it, not from intuition.

### Phase 1 — Shared client + safe pattern deletion

Files: `services/cache/client.py` (new), `services/cache/service.py`,
`main.py` (lifespan), `dependencies.py` or cache module (`get_cache`),
`config.py`, routers listed under Evidence.

1. Add settings: `CACHE_ENABLED`, `REDIS_DB`, `REDIS_SOCKET_TIMEOUT`,
   `CACHE_TTL_*`.
2. Lifespan-owned client; `get_cache()` dependency; replace every per-request
   `RedisCacheService()` construction, including `jwt.py` and the join
   limiter.
3. `clear_pattern` uses `SCAN` + batched `DELETE`, honours `strict`.
4. `/health` reports Redis connectivity without failing the probe.

Acceptance: criteria 1, 2 (KEYS part), 5.

### Phase 2 — Versioned invalidation and coverage

Files: `services/cache/tenant_cache.py` (new), `services/transfers/*`,
`services/payments/*`, `services/cash_outs/*`, `services/settlements/*`,
`services/members/*`, `services/notifications/*`.

1. Implement `get_or_load`, `invalidate`, `schedule_invalidation`.
2. Replace all `clear_pattern` calls; add the missing cash-out/settlement/
   member/notification bumps **after commit**.
3. Worker paths (`services/notifications/worker.py`, `tasks/recurring_runner.py`)
   call `invalidate` explicitly after `session.commit()`.

Acceptance: criteria 2, 3 and the correctness bug #1 regression test
(close → cancel → delete a cash-out; summary is fresh immediately).

### Phase 3 — Cache the measured reads

Files: `services/reporting/{routes,service}.py`,
`services/transfers/{routes,summary}.py`,
`services/notifications/{routes,service}.py`, `services/members/*` (conditional).

1. Report summary/monthly via `get_or_load`; cache dicts and re-validate into
   the response schema on read.
2. Debt summary: tenant slice + member slice, 60 s TTL.
3. Notifications: tenant feed and `/me` list, 45 s TTL, invalidated by outbox
   commit and mark-read.
4. Members first page only if the baseline shows it matters.

Acceptance: criterion 4 — same payload cached vs uncached, zero aggregate
queries on a hit, immediate freshness after each mutation.

### Phase 4 — Hardening and documentation

1. Redis config: size `maxmemory`, keep `noeviction` (all cache keys are
   TTL'd; the default policy means a full Redis refuses cache writes — which
   the lenient path logs — instead of silently evicting a rate-limit key).
2. Log hit/miss and loader latency; one summary line per request at DEBUG.
3. Chaos smoke: stop Redis → read endpoints serve from DB, ghost login and
   the join limiter fail closed, no request exceeds the socket timeout.
4. Update `services/cache/EGM.md` (invariants + key namespace) and the
   backend AGENTS notes if a new convention is introduced.

Acceptance: criteria 5, 6 and the EGM/plan tables match the code.

## Risks

- **Invalidation coverage is the whole correctness story.** Mitigation: the
  integration test enumerates every mutating endpoint in the coverage table
  and asserts the domain version incremented; any new mutation path that
  forgets the bump is a test failure.
- **Version keys have no TTL.** One small key per tenant per domain; if a
  tenant is deleted, its keys are not cleaned until the payloads expire.
  Acceptable at this scale; a tenant-delete cleanup can bump and `DEL` the
  version keys.
- **Coarse bumps cause avoidable misses** (a transfer edit clears the report
  summary). That is a latency cost, not a correctness one; per-key
  dependency tracking is explicitly rejected as over-engineering.
- **Redis is published to the host in `docker-compose.yml`** with no auth.
  Pre-existing; out of scope here, called out so it is not mistaken for a new
  exposure.

## Open questions

- None blocking. Phase 3's members-list item is conditional on the Phase 0
  measurement; the rest is settled.
