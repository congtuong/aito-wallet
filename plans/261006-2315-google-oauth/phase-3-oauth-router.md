# Phase 3: OAuth router

## Goal

Two new endpoints on `backend/app/routers/auth.py`:
- `GET /api/auth/google/login` — mint state, persist share context in cookie, 302 to Google.
- `GET /api/auth/google/callback` — validate state, exchange code, run `register_or_login_oauth`, set tokens, 302 to frontend `/oauth-callback`.

## Files

- `backend/app/routers/auth.py` — append two endpoints.
- `backend/app/services/auth/service.py` — add `complete_oauth` thin wrapper if convenient (otherwise call `VerificationService` directly).

## Endpoints

### `GET /api/auth/google/login`

Query params (optional): `share_token`, `tenant_id`, `pin`. All flow through Google as long as state carries them.

Behavior:
1. 503 if `settings.GOOGLE_CLIENT_ID` is None (config missing).
2. Generate `state = secrets.token_urlsafe(32)`.
3. Encode payload `{"state": state, "share_token": ..., "tenant_id": ..., "pin": ...}` as URL-safe base64 JSON.
4. Set cookie `oauth_state=<payload>; SameSite=Lax; Path=/; Max-Age=600` (10-minute TTL).
5. 302 to `https://accounts.google.com/o/oauth2/v2/auth?response_type=code&client_id=...&redirect_uri=...&scope=openid+email+profile&state=<state>&access_type=online&prompt=select_account`.

### `GET /api/auth/google/callback`

Query params: `code`, `state`. Cookie: `oauth_state`.

Behavior:
1. 400 if `code` missing.
2. Read `oauth_state` cookie; 400 `oauth_state_missing` if absent.
3. Decode payload; 400 `oauth_state_invalid` if `payload["state"] != state`.
4. Exchange code: `POST https://oauth2.googleapis.com/token` with form-encoded `code`, `client_id`, `client_secret`, `redirect_uri`, `grant_type=authorization_code`. Use httpx `AsyncClient` (the repo already depends on it).
5. 400 `oauth_exchange_failed` on any httpx error or non-200.
6. Parse `id_token` payload (base64-url JSON between the dots) — extract `sub`, `email`, `name` (fallback `email` if `name` absent).
7. Build `AuthService` via the existing dependency. Call `service.complete_oauth(...)` (new thin method on AuthService mirroring `register_or_login_oauth` but no `register_or_login` framing — actually just call `register_or_login_oauth` directly with provider='google').
8. Mint token pair via the existing `_issue_token_pair(user)` helper at module scope (private — duplicate locally in this router file, or extract to a shared helper).
9. Set cookies:
   - `token=<access>; Path=/; SameSite=Lax; Max-Age=<JWT_EXPIRE_MINUTES>*60`
   - `refresh_token=<refresh>; Path=/; SameSite=Lax; Max-Age=<REFRESH_TOKEN_EXPIRE_MINUTES>*60`
10. 302 to `${settings.FRONTEND_URL}/oauth-callback?user_id=<uuid>&name=<name>&email=<email>&tenant_id=<tenant_uuid>&member_id=<member_uuid>`.
11. Clear `oauth_state` cookie on the way out (`Max-Age=0`).

### Error mapping

- `PinRequiredError` → 400 `pin_required` (mirrors `verify-code` router).
- Tenant join `ValueError("Invalid share token")` → 401 `invalid_share_token`.
- Other `ValueError` → 400 with message.

### `_issue_token_pair` reuse

The existing helper at `auth.py:73` is already accessible to the new endpoints in the same file. No need to extract.

## Steps

1. Append the two endpoints to `auth.py`.
2. Add httpx import + import for `VerificationService` / `PinRequiredError` / etc. already present at top of file.
3. Add `secrets` import if not present (verify; `auth.py` currently doesn't import `secrets`).
4. Run `python -c "from app.routers.auth import router; print(len(router.routes))"` to confirm registration.

## Validation

- `GET /api/auth/google/login` (curl) returns 302 with `Location: https://accounts.google.com/...` and sets `oauth_state` cookie.
- Missing `GOOGLE_CLIENT_ID` returns 503.
- `GET /api/auth/google/callback?code=x` without state cookie returns 400 `oauth_state_missing`.
- State mismatch returns 400 `oauth_state_invalid`.

## Risk

- `httpx.AsyncClient` instantiation per call is fine for low traffic but add `async with httpx.AsyncClient(timeout=10.0) as client:` inside the endpoint.
- The OAuth state payload could grow large if `pin` is fat — keep `pin` as 6 digits; if it's ever longer, switch to signed JWT.
- 10-minute cookie TTL is generous; keeps room for slow user clicks but means stale state sticks around. Acceptable.