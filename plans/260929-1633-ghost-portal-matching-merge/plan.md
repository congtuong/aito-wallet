---
title: "Ghost Member / Portal / Matching / Merge"
description: "Close the 3 compound gaps (no merge path, raw phone match, no UI surfacing) and add soft-delete + FK strategy + audit log for the member module."
status: pending
priority: P1
effort: 5w
branch: tuongbck/feat/harness-app
tags: [backend, frontend, feature, auth]
blockedBy: []
blocks: []
created: 2026-09-29
---

# Ghost Member / Portal / Matching / Merge

## Overview

Member module is hard to use because **3 problems compound**:

1. No merge path — duplicate ghost+user pairs accumulate; admin can only DELETE one row, which orphans FKs (transfers, cash_outs, event_votes) or hard-fails on `IntegrityError`.
2. Phone raw match — no normalization, no name fallback, no per-tenant guard. `+84 912 345 678` vs `0912345678` → silent duplicate.
3. No UI surfacing — `users.id` not in `MemberResponse`. No ghost badge, no linked-user affordance, no preview before auto-link.

Outcome: admins can merge duplicates in <3 clicks with FK preview, phone is normalized globally, soft-delete preserves FK history with restore, ghost→user link writes audit entries, server-side search scales to 5k+ members.

## Locked Decisions

| Topic | Decision |
|---|---|
| Phone format | E.164 single column. No migration (prod empty). |
| Merge UX | Auto-merge on phone match **and** manual merge UI |
| `auto_link_ghost` scope | Global (1 ghost can live in N tenants → link all) |
| Delete strategy | Soft-delete (`archived_at`) + `ON DELETE SET NULL` on FKs + archive UI |
| `/share` rename | defer |
| `set-pin` change | add `change-pin` endpoint |
| Audit log | reuse `activity_log` model |

## Phases

| Phase | Name | Status |
|-------|------|--------|
| 01 | [Phone E.164 normalization](./phase-01-phone-e164.md) | Pending |
| 02 | [Soft-delete + FK strategy](./phase-02-soft-delete-and-fk.md) | Pending |
| 03 | [Merge endpoint (preview + execute + undo)](./phase-03-merge-endpoint.md) | Pending |
| 04 | [Change-PIN + rate limit + preview-link](./phase-04-ghost-auth-extras.md) | Pending |
| 05 | [Frontend schema + ghost badge](./phase-05-frontend-schema-badge.md) | Pending |
| 06 | [Frontend merge dialog](./phase-06-frontend-merge-ui.md) | Pending |
| 07 | [Frontend archive UI + restore](./phase-07-frontend-archive-ui.md) | Pending |
| 08 | [Frontend server-side search + detail page](./phase-08-frontend-search-detail.md) | Pending |
| 09 | [Activity log + audit surface](./phase-09-audit-log-surface.md) | Pending |
| 10 | [Tests + cleanup](./phase-10-tests-and-cleanup.md) | Pending |

## Dependencies

- Phase 01, 02, 04 are parallel-safe (different files).
- Phase 03 depends on 01 + 02 (phone normalize + soft-delete models).
- Phase 05 depends on 03 (MemberResponse shape includes `user_id`, `archived_at`).
- Phase 06 depends on 03 + 05 (merge API + UI).
- Phase 07 depends on 02 (archive list endpoint).
- Phase 09 depends on 03 (merge writes audit).
- Phase 10 depends on all prior.

## References

- [Investigation report](./investigation.md) — full file:line map + gap matrix