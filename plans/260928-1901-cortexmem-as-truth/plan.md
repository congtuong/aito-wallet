# Cortexmem as Single Source of Truth — Migration Plan

**Outcome**: Every per-user memory read or write — explicit preferences the user toggled, learned preferences the agent inferred, episodic / semantic memory, lessons, notes, patterns, counters — flows through `cortexmem/profile_store` and `cortexmem/manager`. The typed scalar columns on `user_skill_profiles` become a thin compatibility shim for one release, then drop.

**Constraint**: Production data in `user_skill_profiles` rows cannot be lost. Migration must backfill existing typed scalars into cortexmem `MemoryNote(kind="preference")` entries before the typed columns are removed. Schema-only changes apply on next container restart (`Base.metadata.create_all`).

**Non-goals**: Agno Learning subsystem stays on (`learning=True, learning_mode="agentic"`). cortexmem owns structured typed memory; agno Learning owns free-form episodic facts the agent self-curates. No change to Qdrant collections, embedder, or skill extractor.

**Acceptance criteria**:
1. `preferences_api` PATCH writes a `MemoryNote(kind="preference", user_id_supplied=True)` and the API GET reads back from cortexmem.
2. Reflection's bank-config + auto-settle counter writes go to cortexmem notes only; typed scalar columns are no longer touched on the hot path.
3. `_render_memory_context` reads only from `profile_store`; no direct typed-column fetch.
4. Existing rows (typed scalars populated pre-migration) are backfilled into cortexmem as preference notes; subsequent reads see the same values.
5. `uv run pytest` — 219+ tests pass (no regressions, including the 7 preferences API tests).
6. `ruff check app/` — 0 new findings from this migration.

---

## Trade-offs

**Trade-off**: Drop typed scalar columns vs. keep as projection cache.
- Assumption: Cortexmem reads are fast enough (1 Postgres row + Python filter on a list < 100 entries per user) for a turn-budget hot path.
- Failure condition: A user with 1000+ notes per kind forces full-list filter on every render. Mitigation: cap `notes` per user at 200 (already enforced in reflection) and add a Postgres GIN index on `profile` JSONB if it ever shows up in profiling.
- Recommendation: Drop typed scalars after one release of dual-write verification. Keeping them forever reintroduces the dual-write race CM3 fixed.

**Trade-off**: Migration without Alembic means no down-migration story.
- Assumption: `Base.metadata.create_all` is the deployment model — schema-only additions run on container restart. Column drops are not reversible without a manual `ALTER TABLE`.
- Failure condition: Need to roll back typed-column removal because a downstream reader (BI / audit) depends on them. Mitigation: keep typed columns read-only for one release; emit `DeprecationWarning` on writes.

---

## Phase Map

| # | Phase | File | Verification |
|---|---|---|---|
| 01 | Backfill cortexmem from typed scalars | `scripts/backfill_cortexmem_prefs.py` (new) | Dry-run counts match; rerun produces idempotent output |
| 02 | Move typed scalar write paths to cortexmem | `reflection.py` (rewrite), `store.py` (rewrite) | 219+ tests pass |
| 03 | API surface: PATCH/GET via cortexmem | `routers/preferences.py` (no change), `store.py` (get/patch rewritten) | 7/7 prefs API tests pass |
| 04 | Render layer reads cortexmem only | `loop.py:_render_memory_context` (rewrite) | Test renders correctly |
| 05 | Drop typed scalar columns | `user_skill_profile.py` (columns removed) | Tests + boot smoke |
| 06 | Deprecate + clean | Type hints, SKILL.md notes, lint | 0 new ruff findings |

---

## Verification Strategy

Each phase ends with:
- `cd agents && ruff check app/ scripts/` (lint)
- `cd agents && uv run pytest -q --no-cov` (unit + integration)
- Per-phase manual check: docker compose up agents, hit `/health`, hit `/api/v1/preferences` GET/PATCH, observe cortexmem profile row updated via Postgres query.

Final gate: 24h staging soak with `learning=True` enabled; verify `cortex_episodic` + `cortex_semantic` collections grow; verify `learned_lessons` cap respected; verify no typed-column writes in slow query log.

---

## Open Questions

1. **PII**: cortexmem notes can carry user-typed values (bank config UUID, full names). Should `upsert_note` redact known PII patterns before persisting? Defer to phase 06 — current typed scalars carry the same data so this is no regression.
2. **Cache invalidation**: With typed columns gone, every render hits Postgres once for the profile. Acceptable for current scale; revisit if profiling shows regression.
3. **Multi-replica race**: cortexmem note updates are read-modify-write on the JSONB blob. Concurrent writes from reflection + API could clobber each other. Mitigation: `profile_store.patch()` already does read-then-write; add Postgres row-level lock in phase 02 if integration tests show races.

---

## Next Step

Run `/ak:cook` with `--plan 260928-1901-cortexmem-as-truth` to start phase 01.
