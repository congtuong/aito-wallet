# Members and Auth

Identity, membership, the PIN/ghost path, roles and email verification.

## Identities

- `users` — an account: canonical lowercase email, hashed password, verified
  email, notification preferences.
- `tenant_members` — membership in one tenant. `user_id IS NULL` = **ghost**
  (portal/PIN only); otherwise linked to a real account. Archiving is a soft
  delete (`archived_at`) and bumps `auth_version`.
- One user can belong to several tenants; each membership is a separate row and
  a separate role.

## Two session kinds

- **Account session** (JWT): verified email required for writes; refresh tokens
  carry scope and survive only while `auth_version` matches.
- **Ghost/PIN session**: the group share link plus a six-digit PIN. Ghost
  tokens are member-scoped and must not authenticate as a user; they never gain
  app powers beyond the portal.

## Rules

- PIN is returned once, stored bcrypt-only. Changing an existing PIN requires
  the current PIN; an account holder also confirms with an email code. A reset
  bumps `auth_version` and invalidates outstanding sessions. A malformed hash
  is a mismatch, never a 500.
- Ghost login is rate limited on three axes: `(member, ip)` window, per-member
  lockout, and a tenant-wide guess budget.
- Only admins can issue a PIN reset; admins cannot issue a PIN for a linked
  member's account.
- Account linking happens only through the person's own registration — admin
  payloads must not carry `user_id`. An admin may *merge* two existing ghost
  rows in the same tenant to resolve ambiguity (e.g. registration matching one
  row by phone and another by email); the stronger role carries to the
  survivor.
- A member who signed in with a PIN at the share link already has a row. The
  join takes that row over instead of creating a duplicate: by the account's
  phone/email, or by the exact row the PIN access token names (the only way to
  reach a ghost with neither contact). The handover clears the PIN and bumps
  `auth_version`, so the old ghost session stops working.
- Roles: `owner | admin | tenant_admin | member`. One owner per tenant; only the
  owner transfers ownership. `tenant_admin` counts as staff for management but
  is not a replacement owner.
- Leaving a tenant archives the membership; blocked while debt/credit remains
  or when the member is the last owner.
- Email verification code: SHA-256 stored, 15 min TTL (10 for PIN
  confirmation), claimed atomically; resends never touch an existing password.
  OAuth logins always end verified and converge on one `User`.
- Tenants: invite code never appears in list responses; a join PIN is required
  when set; join attempts are rate limited; only the owner deletes the tenant.

## Where the code lives

`backend/courtpay/services/{auth,members,tenants}/`, dependencies in
`backend/courtpay/dependencies.py` and `shared/dependencies.py`, PIN helpers in
`services/auth/pin_code.py`. Portal UI: `frontend/components/share/`. Frontend
auth client: `frontend/lib/api/auth.ts`.
