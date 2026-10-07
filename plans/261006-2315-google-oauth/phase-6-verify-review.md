# Phase 6: Verify + review

## Goal

Run pre-commit hooks, full backend test suite, full frontend build + lint, code-reviewer pass.

## Steps

1. `cd backend && pre-commit run --all-files` — fixes any ruff/bandit/secrets issues.
2. `cd backend && pytest -x` — full suite, no regressions.
3. `cd frontend && bun run lint && bun run build` — passes.
4. Code-reviewer agent on the diff:
   - `git diff main...HEAD -- backend/app/services/auth backend/app/routers/auth.py backend/app/config.py backend/tests/test_oauth.py`
   - `git diff main...HEAD -- frontend/app frontend/components frontend/lib/i18n`
   - Look for: CSRF (state cookie validation), open-redirect on `FRONTEND_URL` (must be locked), secret leakage (`# pragma: allowlist secret` on test fixtures), XSS in `/oauth-callback` redirect target (locked `${FRONTEND_URL}` only).
5. `git status` — confirm uncommitted work matches the plan files only.

## Validation gates

- pre-commit clean
- backend tests green
- frontend build green
- reviewer findings resolved (no CRITICAL/HIGH)

## Risk

- If code-reviewer flags `email_verified_at = existing.email_verified_at or _now()` in the auto-link path: this preserves the original verification timestamp when verified, sets to NOW() when unverified — that's the right behavior. Reviewer should accept.
- If pre-commit flags new test fixture literals (password, hash), add `# pragma: allowlist secret` inline comments + re-run.