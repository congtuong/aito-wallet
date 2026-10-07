# Phase 2: OAuth service implementation

## Goal

Replace `VerificationService.register_or_login_oauth` stub with real 3-path logic. Add a `OAuthEmailConflictError` (raised only if a verified email already belongs to a *different* `auth_provider` row — auto-link handles this case anyway, but the error stays for clarity).

## Files

- `backend/app/services/auth/verification_service.py` — rewrite the stub body.
- `backend/app/services/auth/errors.py` — possibly no new error (auto-link handles all paths).

## Logic

```text
async def register_or_login_oauth(*, provider, subject, email, name, share_token=None, tenant_id=None, pin=None):
    # 1. Look up by (auth_provider, provider_subject)
    user = await self._user_repo.get_all(auth_provider=provider, provider_subject=subject)
    if user:  # existing identity — log in
        return await _complete_oauth_login(user, share_token, tenant_id, pin)

    # 2. Look up by email
    existing = await self._user_by_email(email)
    if existing:
        # Auto-link: set provider_subject + auth_provider, mark verified if not yet
        await self._db.execute(
            update(User)
            .where(User.id == existing.id)
            .values(
                auth_provider=provider,
                provider_subject=subject,
                email_verified_at=existing.email_verified_at or _now(),
                email_verification_code_hash=None,
                email_verification_expires_at=None,
            )
            .execution_options(synchronize_session=False)
        )
        await self._db.flush()
        # Re-fetch the row to pick up updated columns
        existing = (await self._user_repo.get_all(id=existing.id))[0]
        return await _complete_oauth_login(existing, share_token, tenant_id, pin)

    # 3. Brand-new user: insert password_hash=NULL row
    try:
        user = await self._user_repo.create(
            email=email,
            password_hash=None,
            name=name,
            auth_provider=provider,
            provider_subject=subject,
            email_verified_at=_now(),
            webhook_secret=secrets.token_urlsafe(24),
        )
    except IntegrityError:
        # Unique-constraint race on (provider, subject) — re-fetch + log in
        user = (await self._user_repo.get_all(auth_provider=provider, provider_subject=subject))[0]
        return await _complete_oauth_login(user, share_token, tenant_id, pin)

    return await _complete_oauth_login(user, share_token, tenant_id, pin)
```

`_complete_oauth_login(user, share_token, tenant_id, pin)` wraps the optional `TenantService.join(...)` in a savepoint (mirrors `verify_code` lines 234-290 of the existing file) and returns `(user, RegisterJoinResult(...))`.

Key invariants:
- `email_verified_at` set on first OAuth login for any row (link path + new user path).
- `email_verification_code_hash` + `email_verification_expires_at` cleared when auto-linking so the cleanup cron doesn't drop a now-OAuth-verified user.
- The login path (case 1) preserves existing `email_verified_at` — no overwrite.
- `webhook_secret` generated for new users (mirrors `register` flow).

## Steps

1. Replace the stub body in `verification_service.py` lines 371-395.
2. Add `_complete_oauth_login` helper as a private method on `VerificationService`.
4. Keep `AuthService.register_or_login_oauth` wrapper untouched (it already delegates to `VerificationService`).

## Validation

- Module imports: `python -c "from app.services.auth.verification_service import VerificationService"`.
- Existing `test_oauth_stub_raises_not_implemented` will now fail — flip it in Phase 5.

## Risk

- The repo's `SQLAlchemyRepository.get_all` filter signature uses keyword args. Verify both `auth_provider=` and `provider_subject=` filters work (alembic 036 already added both columns with the right types). If repo signature differs, use raw `select` instead.
- `synchronize_session=False` on the auto-link update avoids the tz-mismatch trap from `verify_code`; mirrors that pattern.