# Share Onboarding

End-to-end guide for the share-link onboarding flow: how a new member
joins a tenant via the admin's share link, and the contracts the
backend and frontend honor along the way.

## Audience

- **Admins** who want to invite a friend into a tenant — both for
  full account creation and for the lightweight ghost-portal PIN
  login.
- **Engineers** working on the register endpoint, share landing, the
  ghost-portal route, or the post-registration Telegram-link nudge.

## Why share-onboarding

Members can take two paths through the same share landing:

- **Real-user path** — a 2-step email-verified wizard; the user is
  created and the membership is attached in a single atomic
  transaction.
- **Ghost path** — a PIN-only login backed by
  `tenant_members.pin_hash`. Ghost auth is the light, fast option for
  casual players; the security model (rate limit + lockout + audit)
  lives in `backend/courtpay/services/auth/ghost_login.py`.

The two paths share the same share landing, the same tenant scope,
and the same member list. Linked rows can use the ghost portal as an
alternate auth — `POST /api/auth/ghost-login` accepts both.

## End-to-end flow

```
Admin: Settings → Members → Copy share link
        ↓
Recipient opens /t/<id>/share?share_token=…&name=…
        ↓
Share landing validates share_token, shows brand panel + CTAs
        ↓
  ┌────────────────────────────────┬─────────────────────────────────┐
  │ Real-user path                 │ Ghost path                       │
  └────────────────────────────────┴─────────────────────────────────┘
Tap "Join this group"            Tap "Open PIN"
        ↓                                ↓
/register?share_token=…&tenant_id=…  /t/<id>/share/pin?share_token=…&member_id=…
        ↓                                ↓
Step 1: form (name / email /      Enter the member_id + 6-digit PIN
password [/ PIN if tenant         shared out-of-band by admin
requires one])
        ↓                                ↓
POST /api/auth/send-code                   ↓
(200 → step 2)                  POST /api/auth/ghost-login
        ↓                       { share_token, member_id, pin }
Step 2: six single-digit          ↓
code boxes                       Backend:
        ↓                         - 5/15min rate limit per
POST /api/auth/verify-code         (member_id, ip) → 429
{ code, …, share_token,           - 10/24h lockout per member_id → 423
tenant_id, pin }                   + pin_disabled_at
        ↓                         - bcrypt cost-12 verify
Backend atomic transaction:        - audit row ghost_login
  - create User                    - mint tenant JWT (sub=user_id
  - if share_token + tenant_id      when linked; member_id always)
    → attach TenantMember          - bump auth_version invalidates
  - if matching ghost row on         outstanding tokens
    same phone → atomic merge
    (set user_id, clear pin_hash,
    bump auth_version)            ↓
  - if tenant has invite PIN and  Frontend push: /t/<id>/dashboard
    none provided → 400
    pin_required                       ↓
  - on any failure → rollback  User optionally connects
                              Telegram via LinkTelegramStep
        ↓
Response carries access_token +
refresh_token + tenant_id +
member_id
        ↓
Frontend push: /t/<id>/telegram-link   (if share context) | /t/new (if direct)
        ↓
Tap "Open dashboard" → /t/<id>/dashboard
```

## Routes and contracts

| Route | Type | Purpose |
|---|---|---|
| `/t/[tenantId]/share` | public | Brand panel + dual CTA (real-user + ghost). Validates the share token. |
| `/t/[tenantId]/share/pin` | public | Ghost-portal PIN form. `member_id` may come from the URL or be entered manually; falls back to `getShareToken(tenantId)` if the URL omits `share_token`. |
| `/register` | public | 2-step wizard. Reads `?share_token=&tenant_id=` from query. Performs the phone-match merge when applicable. |
| `/t/[tenantId]/telegram-link` | auth | Wraps `LinkTelegramStep`; skip or done → dashboard. |
| `/t/new` | auth | "Create your first group" form. Direct-signup destination. |
| `/oauth-callback` | public | Consumes Google OAuth code → backend exchange → session. |

## API contracts

### POST `/api/auth/ghost-login`

Body:
```json
{
  "share_token": "...",
  "member_id": "uuid",
  "pin": "123456"
}
```

Returns: `AuthResponse` carrying `tenant_id`, `member_id`,
`access_token`, and `refresh_token`. The JWT's `sub` is `user_id`
when the row is linked and `member_id` when the row is a true ghost.
Either way the token carries `ghost: true` and is **member-scoped**:
main-app endpoints resolve it as that one membership, account-wide
routes (`/api/auth/me/webhook-secret`, bank account, notifications
across tenants) reject it, and `POST /api/auth/refresh` re-mints the
same scope instead of widening it. A linked row's own password/OAuth
session is the only way to act as the account.

Error discriminators:

| Status | Body `detail` | Meaning |
|---|---|---|
| 401 | `invalid_pin` | Wrong PIN. Increment failure counter. |
| 401 | `invalid_share_token` | Share token does not match. Abort. |
| 401 | `member_not_found` | `member_id` does not exist in the tenant. |
| 423 | `locked` | 10 wrong PINs / 24h. Member's `pin_disabled_at` is set; admin must run **Reset PIN**. |
| 429 | `too_many_requests` | 5 wrong PINs / 15min from same IP. Back off. |

### POST `/api/tenants/{tid}/members/{mid}/reset-pin`

Admin-only. Generates a fresh 6-digit PIN, bumps `auth_version`
(invalidating outstanding ghost JWTs for the member), clears
`pin_disabled_at`, and writes a `pin_reset` audit row. The plaintext
PIN is returned **once** in the response body. Source of truth for
authorization is the backend (403 if caller is not `owner`/`admin`).
A member linked to a real account is refused with 409: only that
person can set their own PIN (`POST /me/pin`).

### POST `/api/auth/send-code`

Body: `{ email, name }`. Returns 200. The code is emailed, 6 digits,
~5-minute TTL. Rate-limited per email; over-quota returns 429.

### POST `/api/auth/verify-code`

Body:
```json
{
  "email": "...",
  "code": "123456",
  "password": "...",
  "confirm_password": "...",
  "name": "...",
  "share_token": "...",     // optional
  "tenant_id": "...",       // optional, uuid
  "pin": "..."              // optional, only if tenant has invite_pin
}
```

Returns: `AuthResponse` with optional `tenant_id` + `member_id` when
the share context is present and the join succeeded.

Error discriminators:

| Status | Body `detail` | Meaning |
|---|---|---|
| 400 | `pin_required` | Tenant has invite PIN and none was provided. Reveal PIN field on form. |
| 401 | `code_invalid` | Wrong code. Clear the boxes. |
| 401 | `code_expired` | Code TTL passed. Re-send silently. |
| 401 | `invalid_share_token` | Share token does not match. Abort join. |
| 429 | `too_many_requests` | Back off; show resend cooldown. |

## PIN handling

- If the tenant has `invite_pin`, the field is **always shown** when
  the URL carries `share_token + tenant_id`. Pre-fill it client-side;
  validate it server-side.
- Backend: `join()` raises `PinRequiredError` (in
  `app/services/auth/errors.py`) when PIN is required and missing.
  Routers map it to `HTTPException(400, "pin_required")`.

## Ghost-portal security model

- 5 wrong PINs / 15 min per `(member_id, ip)` → 429
- 10 wrong PINs / 24 h per `member_id` → 423; member's
  `pin_disabled_at` is set; admin runs **Reset PIN** to clear
- bcrypt cost 12 for `pin_hash`
- Every attempt (success + failure variant) writes a `ghost_login`
  audit row
- JWT carries `tenant_id`, `member_id`, `member_auth_version`, and
  either `sub=user_id` (linked) or a ghost `sub`; the dep verifies
  the trio on every member-scoped request
- `auth_version` bumps on PIN change / clear / merge; the dep
  rejects a mismatch as 401 "Member session invalidated"
- Phone-match merge on `verify-code` clears `pin_hash` and bumps
  `auth_version` so any outstanding ghost JWT for the merged row is
  invalidated on the next request

## Atomicity guarantee

The register+join operation runs inside a single SQLAlchemy
transaction. Any failure — invalid share token, mismatched PIN, FK
violation, etc. — rolls back the user creation. There is no orphan
User row. The test `backend/tests/test_register_join_atomic.py`
exercises happy path, PIN-required, retry-with-PIN, mismatched token,
direct signup, and join-failure-rolls-back-user.

When a real user registers via the share portal with a phone that
matches a ghost row in the same tenant, the merge runs inside the
same atomic transaction as the user creation. There is no orphan
ghost row left behind. The test
`backend/tests/test_register_ghost_merge.py` exercises the merge,
the rollback path, and the JWT-invalidation consequence.

## Email verification

The 2-step wizard keeps the recipient in-flow even when the code
expires: `code_expired` re-sends silently and re-focuses the first
box. The form fields and the code boxes are in the same component
tree (no separate `verify-email` page) so a half-filled name/email
survives across the resend.

## Related files

- `backend/courtpay/services/auth/service.py` — `register()` returns
  `(User, RegisterJoinResult)` after the atomic transaction.
- `backend/courtpay/services/auth/errors.py` — `PinRequiredError`.
- `backend/courtpay/services/auth/verification_service.py` — code
  generation, storage, and expiry; performs the phone-match merge
  inside the same atomic transaction.
- `backend/courtpay/services/auth/ghost_login.py` — PIN verify, rate
  limit, lockout, audit, JWT mint.
- `backend/courtpay/services/auth/pin_reset.py` — admin-only PIN reset;
  bumps `auth_version` and clears `pin_disabled_at`.
- `backend/courtpay/services/auth/oauth_client.py` — Google OAuth exchange.
- `backend/courtpay/routers/auth.py` — `send-code`, `verify-code`,
  `register`, `ghost-login` routes; maps `PinRequiredError` to 400.
- `backend/courtpay/routers/members.py` — admin `reset-pin` endpoint.
- `backend/courtpay/shared/dependencies.py` — `get_member_or_user` dep;
  verifies `tenant_id` + `member_auth_version` on every member-scoped
  request.
- `frontend/app/(auth)/register/page.tsx` — 2-step wizard.
- `frontend/app/(public)/t/[tenantId]/share/page.tsx` — share landing.
- `frontend/app/(public)/t/[tenantId]/share/pin/page.tsx` — ghost-portal
  PIN form.
- `frontend/app/(app)/t/[tenantId]/telegram-link/page.tsx` —
  post-registration Telegram-link nudge.
- `frontend/lib/context/auth.tsx` — `sendCode` + `verifyCode` calls.
- `frontend/lib/api.ts` — `authApi.sendCode` / `authApi.verifyCode` /
  `authApi.ghostLogin`; `memberApi.resetPin`.

## Atomicity guarantee

The register+join operation runs inside a single SQLAlchemy
transaction. Any failure — invalid share token, mismatched PIN, FK
violation, etc. — rolls back the user creation. There is no orphan
User row. The test `backend/tests/test_register_join_atomic.py`
exercises happy path, PIN-required, retry-with-PIN, mismatched token,
direct signup, and join-failure-rolls-back-user.

## Email verification

The 2-step wizard keeps the recipient in-flow even when the code
expires: `code_expired` re-sends silently and re-focuses the first
box. The form fields and the code boxes are in the same component
tree (no separate `verify-email` page) so a half-filled name/email
survives across the resend.

## UX notes (frontend only)

- The share landing, PIN portal, and Telegram-link steps render inside
  the same `PublicSplitLayout` (2-column grid: brand aside on the
  left, content on the right) so per-page files only own their actual
  content.
- The share landing adapts its primary CTA based on session state:
  - **New visitor** → "Join this group" runs the register flow.
  - **Returning member** (signed in + last-visited tenant matches the
    share URL) → "Open dashboard" jumps straight to `/t/<id>/dashboard`
    and hides the PIN fallback.
- The share landing shows a "Saved on this device" hint whenever a
  share token is mirrored to `localStorage` (see
  `frontend/lib/helpers/share-token.ts`) so the recipient knows they don't
  need to keep the link handy.
- The PIN form uses a real 6-cell OTP input (`OtpInput`) with
  auto-advance, paste, and arrow-key support. When the backend
  returns 423, the form surfaces an inline `LockoutCountdown` with a
  live `MM:SS` clock and a "Contact your admin" CTA pointing to the
  tenant's preferred channel — replacing the bare toast with a
  persistent recovery path.

## Related files

- `backend/courtpay/services/auth/service.py` — `register()` returns
  `(User, RegisterJoinResult)` after the atomic transaction.
- `backend/courtpay/services/auth/errors.py` — `PinRequiredError`.
- `backend/courtpay/services/auth/verification_service.py` — code
  generation, storage, and expiry.
- `backend/courtpay/services/auth/oauth_client.py` — Google OAuth exchange.
- `backend/courtpay/routers/auth.py` — `send-code`, `verify-code`,
  `register` routes; maps `PinRequiredError` to 400.
- `frontend/app/(auth)/register/page.tsx` — 2-step wizard.
- `frontend/app/(public)/t/[tenantId]/share/page.tsx` — share landing.
- `frontend/app/(app)/t/[tenantId]/telegram-link/page.tsx` —
  post-registration Telegram-link nudge.
- `frontend/components/layouts/PublicSplitLayout.tsx` — shared
  2-column chrome for the public surfaces.
- `frontend/lib/ui/otp-input.tsx` — 6-cell OTP base primitive.
- `frontend/components/share/LockoutCountdown.tsx` — 423 lockout
  notice + contact-admin CTA.
- `frontend/lib/context/auth.tsx` — `sendCode` + `verifyCode` calls.
- `frontend/lib/api.ts` — `authApi.sendCode` / `authApi.verifyCode`.
- `frontend/lib/helpers/share-token.ts` — share-token localStorage mirror
  consumed by the share landing to detect "returning member" state.
