---
name: Share-page ghost onboarding (routed to /onboard)
description: Extend /t/[id]/share so existing ghost members (no User yet) are routed into /onboard after PIN setup, where the existing wizard handles email/password/telegram/claim. Single onboarding path, no race.
date: 2026-10-01
type: brainstorm
---

# Share-page ghost onboarding (routed to /onboard)

## Brainstorm contract

### Outcome
When a user with a valid share token picks a **ghost member** (`user_id IS NULL`, `is_linked === false`) on `/t/<id>/share`, the wizard now:

1. collects phone + PIN (only when the member has no PIN yet — existing branch),
2. verifies the PIN via the existing `/api/ghost/verify`,
3. **redirects to `/onboard?t=<shareToken>&tid=<tenantId>&mid=<memberId>&return=/t/<id>/share/dashboard`**,
4. `/onboard` detects `mid`, skips phone / tenant-picker / pin steps, jumps straight to **`confirm → email → telegram → claim`**, lands on the share dashboard.

Ghosts who are **already linked** (`is_linked === true`) keep the current behaviour: PIN verify → ghost-token dashboard. No redirect.

### Constraints
- **One onboarding path.** `/onboard` owns email/password/telegram/claim. The share page does NOT render those steps. Eliminates the race between two claim implementations on the same `member_id`.
- `share_token` still gates every call. The new URL param `mid` is share-tenant-scoped — to misuse it, an attacker already has the share link.
- Reuse `<QrConfirmStep>`, `<QrEmailStep>`, `<LinkTelegramStep>` as-is. No new wizard components.
- `JOIN_CLAIM_LIMIT` (5/hr per `member_id`) covers the new path. `JOIN_PIN_VERIFY_LIMIT` does NOT fire on the share-page branch (we use `/api/ghost/verify`, not `/api/join/verify-pin`); the user re-enters the PIN on the email step, which then calls `/api/join/claim` (with `pin` field) — the claim endpoint re-validates server-side.
- `PhoneStr` silent + register limiter stay.

### Non-goals
- Not adding new onboarding screens on the share page.
- Not changing `/api/ghost/verify` or `/api/join/claim`.
- Not adding new endpoints (no `/api/ghost/members/<id>` etc.).
- Not changing the QR-onboard wizard's existing flows.
- Not touching `find_ghost_matches` / `check_phone` (`is_linked` already shipped in `809825f`).

### Acceptance criteria
- Ghost with `user_id IS NULL, has_pin = false` → share page collects phone + sets PIN + verifies → `/onboard` jumps to `confirm` → user confirms → email step (PIN re-entered as defense-in-depth) → telegram → claim 201 → `/t/<id>/share/dashboard`.
- Ghost with `user_id IS NULL, has_pin = true` → share page collects PIN + verifies → `/onboard` jumps to `confirm` → email → telegram → claim.
- Linked member (`user_id IS NOT NULL`) → share page collects PIN + verifies → `/t/<id>/share/dashboard` (unchanged).
- `/api/join/claim` is called exactly once, from `/onboard`. The share page never calls claim.
- Tests: `tests/test_join_qr.py::TestSharePageOnboarding::test_ghost_routed_to_onboard_claims_via_join` — share-page PIN verify → `/onboard` mid-loaded → claim → 201 → `tenant_member.user_id` linked.

## Current state (evidence)

- `frontend/app/(public)/t/[tenantId]/share/page.tsx:121-166` — `handleVerify` calls `ghostApi.setPin` (if needed) then `ghostApi.verify`, then `setTokens(res.access_token)` and `window.location.href = '/t/<id>/share/dashboard'`.
- `frontend/app/(public)/onboard/page.tsx:87` — `qrStep` state. Steps: `phone → tenant → pin → confirm → email → linked`.
- `frontend/app/(public)/onboard/page.tsx:74-75` — `tenantIdParam` and `returnParam` already read from URL.
- `frontend/lib/types.ts:674-686` — `JoinGhostMatch` shape; `selected` in `/onboard` is one of these.
- `frontend/components/join/qr/QrEmailStep.tsx:43` — `pinNeeded = requiresPin || pinVerified`. The share-page flow lands with `requiresPin=selected.has_pin, pinVerified=false` → `pinNeeded = requiresPin` → user re-types PIN on the email step.
- `backend/app/routers/join.py:35-50` — `JoinClaimRequest` schema, `pin: str | None = None`. Server re-validates `pin` against `member.pin` when present.
- `PublicMemberResponse.is_linked` shipped in `809825f`.

## Option exploration

Two shapes for "where does onboarding happen".

### A. Share page renders the email/password/telegram steps inline (original plan)
- Inline cards inside the existing share-page `<Card>`. Reuses `saveSession` but introduces a second claim UI tree.
- **Race risk:** two claim flows exist for the same `member_id`. If a user lands on share-page AND `/onboard` (e.g. via open tabs), the `JOIN_CLAIM_LIMIT` budget is split, and the two implementations drift over releases.
- **Worst case:** someone fixes a bug in `/onboard` claim but not in share-page claim. Inconsistent UX.

### B. Share page redirects to `/onboard` after PIN (this plan)
- Share page collects phone + PIN, verifies, hands off. `/onboard` does the rest.
- **No race** — single claim flow. `mid` is just a hand-off token, not a second claim path.
- **Worst case:** `mid` is dropped or stale → `/onboard` falls back to phone lookup (existing behavior). Safe.

**Better approaches:** none — B is the smallest viable path AND the only one without a race. Recommended direction is B.

## Recommended approach

**Phase 1 — share page branches on `is_linked`**
- `PublicMemberResponse.is_linked` (shipped in `809825f`) drives the branch.
- `is_linked === false` → after `/api/ghost/verify` returns 200, build URL params `{ t, tid, mid: selectedMember.id }` + `return=/t/<id>/share/dashboard`, `router.push`.
- `is_linked === true` → existing flow, redirect to dashboard.

**Phase 2 — `/onboard` accepts `mid`**
- Read `params.get("mid")`.
- On mount, if `mid` + `shareToken` + `tenantIdParam` are all set, call a tiny lookup. Two sub-options:
    - **B1**: extend `/api/join/check-phone` to accept `?member_id=` and return one match.
    - **B2**: use existing `PublicMemberResponse` from `/api/ghost/tenants/<id>/members` (share-token gated) and filter to `id === mid`.
- **B2 is smaller** — no new endpoint. `/onboard` already has the share token via `shareToken` param.
- Seed `selected` with a synthetic `JoinGhostMatch` (id, name, tenant_id, tenant_name, has_pin, is_linked=false). Set `pinVerified=false` (user re-types PIN on email step). Set `qrStep = "confirm"`.

**Phase 3 — `confirm` step honors the hand-off**
- `QrConfirmStep` already shows "Is this you? Yes / No". No changes.
- "Yes" → `qrStep = "email"`.
- "No" → back to phone step (existing `onCancel`).

**Phase 4 — claim + post-claim routing**
- `handleQrClaim` already calls `saveSession` and posts success toast.
- After saveSession, `router.replace(postJoinTarget(tenantIdParam))` — already handled by `postJoinTarget(tenantId)`.

**Phase 5 — tests**
- One new test: `tests/test_join_qr.py::TestSharePageOnboarding::test_ghost_routed_to_onboard_claims_via_join`.
- Seed tenant + ghost (no user, has_pin=true). Drive share-page `/api/ghost/verify` → assert 200 + ghost token. Simulate `/onboard` with `mid=<ghost.id>` mounted state, drive `joinApi.claim` → assert 201 + `tenant_member.user_id IS NOT NULL`.
- Regression: full backend suite 510 passed, 1 skipped.

## Risks

- **Mid drop on slow connections**: if `/onboard` lands but `mid` parse fails (URL encoding edge case), user falls back to phone step. Existing `check_phone` already returns the ghost (with `is_linked=false`), so the user picks the same member and proceeds. Safe.
- **Duplicate PIN entry** (once on share page, once on email step). Matches QR wizard defense-in-depth. Documented as a security choice, not a bug.
- **Cross-tab race**: if user opens share-page in two tabs and completes PIN verify in one, the second tab still has stale `selectedMember`. Mitigated by the existing redirect — second tab either refreshes or is closed.
- **Phone display**: share page collects phone for `setPin`, but `/onboard` doesn't reprompt for phone (PIN already verified). `JoinClaimRequest` doesn't require phone (only `member_id, email, password, name`). No leak.

## Open questions

- None for this contract. The mid-passing mechanism (B2 — reuse `/api/ghost/tenants/<id>/members`) is settled by "smallest change".

## Handoff

→ `/ak:cook` with this contract. Authorised scope:
1. Share-page `handleVerify` branches on `is_linked`; on `false`, redirect to `/onboard?...&mid=<selectedMember.id>`.
2. `/onboard` reads `mid`; on mount with `mid` present, fetches tenant members via existing share-gated endpoint, filters to `id===mid`, seeds `qrStep="confirm"` and `selected`.
3. No backend changes.
4. One new test in `tests/test_join_qr.py::TestSharePageOnboarding`.

Single onboarding path. No race.