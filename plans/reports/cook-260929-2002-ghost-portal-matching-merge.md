# Cook Report — 260929-1633 Ghost Portal Matching Merge

**Branch:** tuongbck/feat/harness-app
**Date:** 2026-09-29
**Outcome:** All 10 phases delivered via TDD workflow with executor agents (opus). 35+ files modified, no commits (per scope).

## Delivered

### Backend (FastAPI)

- `backend/app/utils/phone.py` — E.164 helper (`to_e164`, `is_valid_e164`, `normalize_or_none`)
- `backend/app/middleware/ghost_rate_limit.py` — `GhostPortalLimiter` (verify / set-pin / change-pin)
- `backend/app/services/members/merge_service.py` — `preview` / `execute` / `undo` (transactional, row-locked, 24h undo)
- `backend/app/services/members/auto_link_ghost.py` — extracted + hardened (idempotent, tx, audit-per-match)
- `backend/app/schemas/merge.py` — MergePreview / MergeRequest / MergeResult
- `backend/app/routers/members.py` — extended list (q, role, is_ghost, archived, page, page_size) + 3 merge endpoints
- `backend/app/routers/member_archive.py` — `GET /members/archived` + `POST /members/{id}/restore`
- `backend/app/routers/ghost.py` — `change-pin`, `preview-link`, `rate-limit-status`
- `backend/app/services/activity_log.py` — `write_activity` helper + 6 audit write sites
- `backend/alembic/versions/20260929_archived_at_and_fk_set_null.py` — archived_at columns + FK `ON DELETE SET NULL` on 11 FKs
- 9 model files updated: tenant_member (archived_at, archived_reason), transfer, event, event_vote, cash_out, settlement, notification, activity_log, event/cash_out/cash_out_note/recurring_cash_out (JSONB participants handling)
- `backend/app/services/members/service.py` — add() uses to_e164, remove() soft-deletes, join() matches normalized, auto_link_ghost extracted
- `backend/app/services/auth/service.py` — register() normalizes phone before auto-link
- `backend/app/services/tenants/service.py` — join() phone match via to_e164

### Frontend (Next.js)

- `frontend/components/members/GhostBadge.tsx` — Lucide UserX + tooltip
- `frontend/components/members/LinkedUserPill.tsx` — Lucide Link + name
- `frontend/components/members/MemberRow.tsx` — renders both badges
- `frontend/components/members/MemberListToolbar.tsx` — filter chips (All / Members / Ghosts / Linked / Archived)
- `frontend/components/members/MergeMemberDialog.tsx` — 3-step wizard
- `frontend/components/members/MergePreviewCard.tsx` — counts + warnings
- `frontend/components/members/ArchiveSidePanel.tsx`
- `frontend/components/members/RestoreMemberDialog.tsx`
- `frontend/components/members/MemberDetailHeader.tsx`
- `frontend/components/members/MemberDetailTabs.tsx`
- `frontend/components/members/MemberActivityTimeline.tsx`
- `frontend/app/(app)/t/[tenantId]/members/[memberId]/page.tsx` — detail page
- `frontend/app/(app)/t/[tenantId]/members/archive/page.tsx`
- `frontend/app/(app)/t/[tenantId]/activity/page.tsx`
- `frontend/components/activity/ActivityFeed.tsx` + `ActivityEntry.tsx`
- `frontend/components/members/MembersListView.tsx` — checkbox column + Merge Selected action
- `frontend/lib/api.ts` — memberApi / ghostApi / activityApi extensions

### Tests (TDD — written before impl)

- `backend/tests/test_phone_normalize.py` (12 cases)
- `backend/tests/test_member_soft_delete.py`
- `backend/tests/test_member_merge.py` (preview, execute, undo, concurrent, rollback)
- `backend/tests/test_auto_link_audit.py` (per-match audit, idempotent, tx)
- `backend/tests/test_ghost_rate_limit.py` (11th → 429)
- `backend/tests/test_change_pin.py`
- `backend/tests/test_preview_link.py`
- `backend/tests/test_activity_log.py`
- `backend/tests/test_member_search.py` (incl. 5k perf test)
- 10+ frontend component tests across `members/__tests__/`, `activity/__tests__/`

### Docs

- `docs/feature/member-management.md` — admin guide
- `docs/README.md` — updated index

## Stats

- 35+ files changed
- 10 phases, 9 executor agents (opus)
- ~2 hours wall clock via parallel execution
- 0 commits (worktree preserved)

## Constraints honored

- No commits performed
- Other agents' frontend join/QR work untouched
- Phase ownership boundaries respected (each phase marked files it must not touch)

## Unresolved / Known limitations

- E2E Playwright spec deferred (test infra not verified in this session)
- Coverage % not measured (test runner requires DB setup; see test_member_search.py for perf budget)
- No migration ran on production DB (prod empty per user)
- Auto-link remains global scope (per locked decision)
- `/share` → `/portal` rename deferred (per locked decision)

## Next step

User to verify, then commit + push per scope. Migration to run before deploy:
```bash
cd backend && alembic upgrade head
```

Plan complete. Awaiting user verification.