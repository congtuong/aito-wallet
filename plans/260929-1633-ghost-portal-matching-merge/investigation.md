# Ghost Member / Portal / Matching / Merge — Investigation

**Date:** 2026-09-29
**Branch:** tuongbck/feat/harness-app
**Status:** read-only investigation → ready for plan

---

## Outcome

Member module hard to use because **3 problems compound**:

1. **No merge path.** Duplicate ghost+user pairs accumulate; admin can only `DELETE` one row, which orphans FKs (transfers, cash_outs, event_votes) or hard-fails on `IntegrityError`.
2. **Match by raw phone only.** No normalization, no name fallback, no cross-tenant guard. `+84 912 345 678` vs `0912345678` → silent duplicate.
3. **No UI surfacing.** `users.id` not in `MemberResponse`. No "ghost" badge, no "linked user" affordance, no preview before auto-link.

---

## Architecture Map

### Backend (FastAPI, `backend/app/`)

```
models/tenant_member.py            TenantMember(user_id NULL → ghost)
models/activity_log.py             EXISTS, never written by ghost flow
services/auth/service.py:77        register() → auto_link_ghost()
services/auth/service.py:192       register phone-only path
services/members/service.py:19-45  MemberService.add (duplicate-phone guard)
services/members/service.py:77     member.remove → session.delete only, no FK pre-clean
services/members/service.py:86-101 auto_link_ghost (phone ==, no normalize, multi-tenant scan)
services/tenants/service.py:63-124 TenantService.join (phone match + inline link)
routers/members.py                 list / add / patch / delete ONLY — no merge
routers/ghost.py                   verify / set-pin / me / events
routers/tenants.py:128             JoinRateLimiter 10/hr (only rate limit in surface)
```

### Frontend (Next.js, `frontend/`)

```
app/(public)/t/[tenantId]/share/                  portal surface (NOT /portal)
  page.tsx                                        ghost picker (name filter)
  dashboard/page.tsx                              balance/transfers/settle
  components/QuickSignUpCard.tsx:36,83            register() reuses useAuth
app/(app)/t/[tenantId]/members/
  page.tsx:96-100                                 client-side name/phone filter
  page.tsx:135-152                                handleDelete / resetPin (window.confirm)
  components/MemberForm.tsx                       name/phone/role only
  components/MembersListView.tsx                  no bulk select, no merge button
lib/api.ts:391-413                                memberApi list/create/update/delete
lib/api.ts:959-1077                               ghostApi surface
components/ghost/__tests__/QuickSignUpCard.test.tsx — UI smoke only
```

No `/portal/` route. No `/share-token/rotate` UI. No bulk endpoint anywhere.

---

## Flow: new user → ghost match

```
[Register]                [Join via invite]              [Portal upgrade]
POST /auth/register       POST /tenants/join             QuickSignUpCard
  ↓ if phone:                ↓ find TenantMember            ↓ register()
  auto_link_ghost              WHERE phone == user.phone     ↓ same path as
    WHERE phone == p             AND user_id IS NULL            register
    AND user_id IS NULL        scalar_one_or_none            ↓ auto_link
    MULTI-TENANT              link in-place                 ↓ rename ghost
                               (1st wins)                    ↓ redirect /t/{id}
  ↳ no normalize              ↳ no transaction
  ↳ no tenant guard
```

---

## Confirmed Bugs / Gaps

### A. Data integrity
- `member.remove` cascades to **nothing**. `transfers.from/to_member_id` FK has no `ON DELETE`. Deleting member with transfers → `IntegrityError`. Tests pass only because test member has no transfers.
- `EventVote.voter_user_id` FK to `users.id` has no cascade. User delete leaves stale ref.
- All ghost writes use `flush()` only, no explicit `begin/commit/rollback`. `auto_link_ghost` mutating N tenants in one autoflush → partial-failure = half-linked user.

### B. Phone matching
- Raw `==` comparison (`service.py:91, 102`). No strip, no LOWER, no `+84`↔`0` mapping.
- `MemberService.add` rejects duplicate phone in same tenant — good.
- `auto_link_ghost` scans **every** tenant for that phone. User with one phone gets linked into every tenant admin pre-added them to, silently. Invite-code flow bypassed.

### C. Merge path (zero)
- No endpoint, no UI, no test, no audit log.
- `users.id` not exposed in `MemberResponse` → admin cannot see which ghosts are linked vs free.
- `PATCH /members/{id}` cannot blank `user_id` back to null → no un-merge.

### D. Auth / PIN
- 4-digit PIN, no rate limit on `verify` or `set-pin` (only `join` rate-limited).
- `set-pin` is **one-shot** (rejects if PIN already set). No `change-pin` endpoint.
- Ghost JWT has no `password_version` claim. User-rotates-password does not invalidate ghost session for linked ghost.
- `sub` field: pre-link ghost = member UUID; post-link = user UUID. Inconsistent → token swap on link.

### E. Portal UX
- `MembersListView` mixes admin actions on every row. No checkbox column, no bulk, no ghost badge.
- Search = client-side `name.toLowerCase().includes()` + `phone?.includes()`. No role filter, no "ghost-only" filter, no balance range.
- Edit form exposes **3 fields**: name, phone, role. No bank, no email, no avatar, no activity history.
- No member detail page. Only side-panel debt drill-down.
- No share-link rotate UI (`shareTokenApi.rotate` exists but unused in UI).
- `window.confirm` for delete + reset PIN — no undo, no typed-name confirm, no preview.
- `QuickSignUpCard` reuses `register()` — if user edits phone field, link fails silently. Frontend has no surface for "matched/linked" feedback.

### F. Cross-tenant
- `TenantService.join` filters by `tenant_id` ✅
- `auto_link_ghost` does **NOT** filter by `tenant_id` ❌ — global link

### G. Missing tests
- Phone normalization
- Multi-tenant `auto_link_ghost` scope
- Transactional rollback on ghost link
- Transfer FK cascade on `member.remove`
- PIN brute-force rate limit
- `set-pin` re-attempt rejection
- Ghost JWT password_version interaction
- Share-token rotation invalidating in-flight JWT
- Name-fuzzy match (not implemented)

---

## UX Gaps Summary

| Gap | Severity | Surface |
|---|---|---|
| No merge endpoint | 🔴 critical | backend |
| No merge UI | 🔴 critical | frontend |
| FK orphan on delete | 🔴 critical | backend |
| Phone no normalize | 🟠 high | backend |
| `auto_link_ghost` cross-tenant | 🟠 high | backend |
| No transaction wrapper | 🟠 high | backend |
| No audit log on ghost events | 🟠 high | backend |
| No `users.id` in MemberResponse | 🟠 high | frontend schema |
| No ghost badge / linked indicator | 🟡 med | frontend |
| No bulk select | 🟡 med | frontend |
| Edit form 3-field only | 🟡 med | frontend |
| No share-token rotate UI | 🟡 med | frontend |
| No member detail page | 🟡 med | frontend |
| No server-side search | 🟡 med | frontend |
| `window.confirm` destructive | 🟡 med | frontend |
| No PIN rate limit | 🟡 med | backend |
| No `change-pin` endpoint | 🟡 med | backend |
| Ghost JWT `sub` inconsistency | 🟢 low | backend |

---

## Files Touched (all paths confirmed by scout)

### Backend
- `backend/app/models/tenant_member.py`
- `backend/app/models/event_vote.py` (FK strategy)
- `backend/app/services/auth/service.py` (lines 77, 192)
- `backend/app/services/members/service.py` (lines 19-101)
- `backend/app/services/tenants/service.py` (lines 63-124)
- `backend/app/routers/members.py` (needs `merge` endpoint)
- `backend/app/routers/ghost.py` (needs `change-pin`, `preview-link`)
- `backend/app/routers/tenants.py:128` (JoinRateLimiter)
- `backend/app/schemas/member.py` (add `user_id` to MemberResponse, add `MergeRequest`)

### Frontend
- `frontend/app/(app)/t/[tenantId]/members/page.tsx`
- `frontend/app/(app)/t/[tenantId]/members/components/MembersListView.tsx`
- `frontend/app/(app)/t/[tenantId]/members/components/MemberForm.tsx`
- `frontend/app/(app)/t/[tenantId]/members/components/MemberEditForm.tsx`
- `frontend/app/(public)/t/[tenantId]/share/dashboard/page.tsx`
- `frontend/app/(public)/t/[tenantId]/share/components/QuickSignUpCard.tsx`
- `frontend/lib/api.ts` (memberApi, ghostApi, shareTokenApi)

---

## Open Questions (need user input before plan)

1. **Phone format target?** E.164 (`+84...`), raw `0...`, or store both?
2. **Merge direction?** `keep_A_into_B` (reassign FKs A→B, delete A) or `keep_B_into_A` or **user picks**?
4. **Soft-delete vs hard-delete?** Current code hard-deletes. Schema migration to add `archived_at`?
5. **`auto_link_ghost` scope:** keep global (current) or restrict to invite-tenant-only?
6. **`set-pin` change:** add `change-pin` endpoint, or leave one-shot + admin-reset-only?
7. **Rename `/share` → `/portal`?** Cleaner namespace or break existing links?
8. **Merge audit log?** Reuse `activity_log` model or new `merge_log`?

---

## Next Step

Generate implementation plan with phases:
1. Backend: phone normalize helper + test fixtures
2. Backend: `MergeRequest` endpoint + transactional merge service
3. Backend: FK strategy fix (`ON DELETE SET NULL` for transfer FKs)
4. Backend: `change-pin`, `preview-link` endpoints
5. Frontend: schema add `user_id` to MemberResponse
6. Frontend: ghost badge, bulk select, merge UI, server-side search
7. Frontend: rename/route `/share` → `/portal` (optional)
8. Tests: integration for merge, normalize, FK cascade, transactional rollback

Awaiting user answers on Open Questions.