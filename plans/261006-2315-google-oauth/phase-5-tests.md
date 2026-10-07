# Phase 5: Tests

## Goal

Add backend unit tests for the OAuth service + router. Flip the existing `test_oauth_stub_raises_not_implemented` to assert the real impl. Frontend tests are deferred — no component test for the button yet (the OAuth button is a static `<a>`; behavior is best covered by E2E later).

## Files

- `backend/tests/test_oauth.py` — **new**.
- `backend/tests/test_email_verification.py` — flip `test_oauth_stub_raises_not_implemented` to `test_oauth_existing_subject_logs_in` (or delete + recreate in `test_oauth.py`).

## Test matrix

| Test | Asserts |
|---|---|
| `test_register_or_login_oauth_existing_subject_returns_user` | Pre-seed `(provider='google', subject='sub-1')` row; service returns same row, `email_verified_at` unchanged. |
| `test_register_or_login_oauth_existing_unverified_email_links_provider` | Pre-seed unverified email row; service links `auth_provider='google'`, `provider_subject='sub-2'`, sets `email_verified_at`. |
| `test_register_or_login_oauth_existing_verified_email_auto_links` | Pre-seed verified email row; service links provider_subject without un-verifying. |
| `test_register_or_login_oauth_new_user_creates_password_null_row` | Brand-new; row inserted with `password_hash=NULL`, `auth_provider='google'`, `provider_subject='sub-3'`, `email_verified_at` populated. |
| `test_register_or_login_oauth_share_token_joins_tenant` | Pre-seed tenant with share_token; service joins and returns `(user, RegisterJoinResult(member_id, tenant_id))`. |
| `test_register_or_login_oauth_share_token_bad_pin_rolls_back` | Wrong pin → user still created, no member row, `PinRequiredError` raised. |
| `test_oauth_login_redirect_constructs_google_authorize_url` | GET `/api/auth/google/login` → 302 + `Location` contains `accounts.google.com`, `client_id`, `state`, `scope`. Asserts `oauth_state` cookie set with share_token+tenant_id+pin payload. |
| `test_oauth_login_missing_client_id_returns_503` | With `GOOGLE_CLIENT_ID=None`, endpoint returns 503. |
| `test_oauth_callback_validates_state` | Callback without state cookie → 400 `oauth_state_missing`. Mismatched state → 400 `oauth_state_invalid`. |
| `test_oauth_callback_invalid_grant_returns_400` | Mock httpx to return 400 from Google token endpoint; callback returns 400 `oauth_exchange_failed`. |
| `test_oauth_callback_exchanges_code_and_returns_302` | Mock httpx to return 200 with valid `id_token` (signed forger); callback redirects to `${FRONTEND_URL}/oauth-callback?user_id=...&name=...&email=...`, sets `token` + `refresh_token` cookies. |
| `test_oauth_callback_share_context_propagates_through_join` | With `oauth_state` carrying share_token/tenant_id/pin, callback redirects with `tenant_id` + `member_id` in query. |

## Mocking strategy

- **httpx transport mock**: build an `httpx.MockTransport` that handles `POST https://oauth2.googleapis.com/token`. Inject via monkeypatch on the router module's httpx import, OR construct a thin `OAuthClient` wrapper in `app/services/auth/oauth_client.py` whose `_http` attribute is monkeypatchable. Prefer the wrapper for testability.
- **JWT signature**: instead of forging a real Google-signed `id_token`, intercept `id_token` parsing with a `monkeypatch` on the parser helper. The split/JSON-decode is trivial; mock the parser to return the desired claims.

## Frontend build/lint

- `bun run build` succeeds.
- `bun run lint` succeeds.

## Steps

1. Create `app/services/auth/oauth_client.py` with `GoogleOAuthClient` class — handles `authorize_url()` + `exchange_code()`. Lets tests mock easily.
2. Wire router to use `GoogleOAuthClient`.
3. Write the test matrix.
4. Run `cd backend && pytest tests/test_oauth.py -x`.
5. Run `cd frontend && bun run build`.

## Validation

- All 12+ new tests pass.
- Existing test suite still passes (no regressions).
- Frontend build green.

## Risk

- Forging a JWT in test fixture for `id_token` is brittle. Mock the parser instead — clean.
- httpx mock injection site needs care; `httpx.AsyncClient(transport=MockTransport(...))` works but must be done inside the router endpoint. Mock by monkeypatching the `GoogleOAuthClient` class methods.