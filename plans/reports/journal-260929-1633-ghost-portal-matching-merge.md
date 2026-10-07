# Journal — 260929-1633 Ghost Portal Matching Merge

## Plan created

10 phases, ~2-week effort. Solves 3 root problems:

1. No merge path (zero endpoint + UI).
2. Phone raw match (no E.164 normalize).
3. No ghost surfacing in UI.

Plus data-integrity fixes: FK `ON DELETE SET NULL`, soft-delete, audit log.

## Locked decisions

- Phone: E.164 column, no migration (prod empty).
- Merge: auto + manual.
- auto_link_ghost: global scope (one ghost can live in many tenants).
- Delete: soft-delete + FK fix + archive UI.

## Phase dependencies

```
01, 02, 04 ─── parallel (independent files)
        │
        ▼
    03 (merge endpoint)
        │
   ┌────┼────┬────┐
   ▼    ▼    ▼    ▼
  05   06   07   09
   (badge)(dialog)(archive)(audit)
        │
        ▼
       08 (search + detail)
        │
        ▼
       10 (tests + docs)
```

## Files written

- `plans/260929-1633-ghost-portal-matching-merge/plan.md` — index + frontmatter
- `plans/260929-1633-ghost-portal-matching-merge/investigation.md` — gap analysis
- `plans/260929-1633-ghost-portal-matching-merge/phase-01-phone-e164.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-02-soft-delete-and-fk.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-03-merge-endpoint.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-04-ghost-auth-extras.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-05-frontend-schema-badge.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-06-frontend-merge-ui.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-07-frontend-archive-ui.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-08-frontend-search-detail.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-09-audit-log-surface.md`
- `plans/260929-1633-ghost-portal-matching-merge/phase-10-tests-and-cleanup.md`

## Tasks hydrated

- Tasks #3–#12 (10 phase tasks) created with dependencies.
- Task #2 (formalize plan) completed.

## Open follow-ups

- `/share` → `/portal` rename: deferred.
- Ghost JWT `sub` inconsistency: fixed in Phase 03.
- Member detail page currently overlaps with `DebtListPanel` side-panel — consolidate in Phase 08.

## Recommended execution path

Kick off Phase 01 + 02 + 04 in parallel via `executor` agent (`model=opus`).
Then Phase 03 (merge endpoint — most logic).
Then Phase 05, 06, 07, 09 in parallel.
Then Phase 08.
Then Phase 10 (tests + docs).

## Next command

```bash
/ak:cook plans/260929-1633-ghost-portal-matching-merge/plan.md
```

(after user go-ahead)