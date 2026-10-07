# Phase 05 — Red-Team, Validation, Full Test Pass

**Priority:** P1
**Status:** Pending
**Description:** Adversarial review (4-persona), validation questions to user, full backend + frontend test pass, migration dry-run. Final go/no-go gate before `/ak:cook`.

## Context Links

- All prior phases: [`./plan.md`](./plan.md)
- Workflow: [`ak-plan/references/red-team-workflow.md`](../../.claude/skills/ak-plan/references/red-team-workflow.md), [`ak-plan/references/validate-workflow.md`](../../.claude/skills/ak-plan/references/validate-workflow.md)
- Verification roles: `ak-plan/references/verification-roles.md` (Standard tier — 4 phases, 10 claims/phase)

## Key Insights

- --hard mode requires red-team + validation gates.
- 4 phases → Standard tier (Fact Checker + Contract Verifier × 10 claims/phase).
- Whole-plan consistency sweep at the end ensures no stale claims survive.

## Requirements

### Functional — Red-Team Review (4 personas)

Spawn 4 parallel `code-reviewer` subagents with hostile lenses. Apply findings with evidence filter (`file:line` required).

| # | Lens | Question |
|---|---|---|
| 1 | Security Adversary | Can an attacker verify an email they don't own? Bypass the 6-digit code? Enumerate registered emails? Bypass write-guards by forging JWT? |
| 2 | Assumption Destroyer | Are any of the locked decisions load-bearing in a way that breaks if a different path is taken? Specifically the open-code, the rate-limit reset in tests, the banner auto-navigation, and the SMTP-disabled fallback. |
| 3 | Failure Mode Analyst | What happens when SMTP is misconfigured at deploy? When the migration runs against a DB with 100k users? When two parallel verify-code requests race? When the rate-limit `limiter` is reset between tests but a previous bucket state lingers? |
| 4 | Scope & Complexity Critic | Is the ABC refactor of `email_service.py` justified? Are all 4 phases minimal? Is the open-code (pre-create user row without password) the right call vs. a separate `EmailVerificationCode` table? |

Each reviewer returns findings capped at 15 total, ranked Critical→High→Low.

### Functional — Validation Questions

Run via `ask_user capability` (3-8 questions, per plan context `questions=3-8`). Topics:

1. ~~Open-code trade-off~~ — RESOLVED. Hard-delete via ARQ cron, 24h retention. Phase 02 owns the cron registration.
2. **Banner dismissibility**: banner stays until verified (recommended) vs. dismissable for the session. Which?
3. **Resend cooldown UI text**: "Resend in 47s" countdown vs. disabled button. The plan has both — confirm.
4. **`/verify-email` page vs. modal**: page-based vs. modal-on-banner-click. Plan has page-based — confirm.
5. **Auto-redirect on first login for unverified user**: yes (annoying but clear) vs. no (just show banner). Pick one.
6. **Test framework consistency for frontend**: stay with `bun:test` + jest-compat mocks vs. migrate to Vitest. Stay (no plan change).
7. **Migration policy for prod backfill**: prod has ~N existing users (need to estimate; for CourtPay likely < 1k pre-launch) — confirm NULL-backfill + re-verify on next login is OK.
8. **CSP / email-content policy**: any HTML email allowed (currently plaintext) vs. force plaintext only. Plan has plaintext — confirm.

### Functional — Verification Pass (Standard Tier)

For each phase, sample 10 claims and verify against the codebase. Claims include:
- "OTPField exists in @base-ui/react" (verify package.json + node_modules).
- "`@pytest_asyncio.fixture` provides `db_session`" (verify conftest.py).
- "`session.info['post_commit_tasks']` is appended to for deferred send" (verify forgot-password flow).
- "`@base-ui/react/otp-field` exposes `OTPField.Root` + `OTPField.Input`" (verify type defs).
- "`register` is called from these 3 frontend pages" — etc.

Tier output: claims checked / verified / failed / unverified.

### Functional — Whole-Plan Consistency Sweep

After applying red-team + validation:
- Re-read `plan.md` + `contract.md` + every `phase-NN.md`.
- Update any stale references (e.g. legacy `/register` mentioned anywhere outside the "removed" section).
- Reconcile phase summaries with final decisions.

## Related Code Files

None new. This phase modifies `plan.md` (add §Validation Log + ## Red Team Review sections).

## Implementation Steps

### Red-Team

1. Spawn 4 `code-reviewer` subagents in parallel. Each gets:
   - The plan directory path.
   - The lens assignment above.
   - "HOSTILE — try to destroy the plan. Cite file:line evidence."
2. Collect findings; dedupe; rank.
3. Apply evidence filter; reject evidence-free findings.
4. Adjudicate each: Accept / Reject.
5. Present to user via `ask_user capability`: "Looks good, apply accepted findings" / "Let me review each one" / "Reject all".
6. Apply accepted findings to phase files; add `## Red Team Review` to `plan.md`.

### Validation

7. Read all plan files.
8. Run Standard-tier verification (10 claims × 4 phases = 40 claims).
9. Generate 3-8 interview questions from detected topics.
10. Interview user via `ask_user capability`.
11. Apply answers to phase files; add `## Validation Log` to `plan.md`.

### Whole-Plan Sweep

12. Re-read all plan files.
13. Reconcile dependencies, file lists, success criteria.
14. Append `### Whole-Plan Consistency Sweep` to `## Validation Log`.

### Final Test Pass

15. Run backend: `cd backend && ruff check . && pytest -x --tb=short`.
16. Run frontend: `cd frontend && bun run lint && bun test`.
17. Run migration dry-run: `cd backend && alembic upgrade head --sql > /tmp/up.sql && alembic downgrade base --sql > /tmp/down.sql && diff <(grep -v '^--' /tmp/up.sql) <(grep -v '^--' /tmp/down.sql) | head -50` — expect zero diff ignoring direction (up adds, down drops).
18. If any step fails, return to the owning phase and fix.

## Success Criteria

- Red-team completed: total findings, accepted vs rejected count, files modified.
- Validation completed: questions asked, answers, phase propagation done.
- Whole-plan sweep: no unresolved contradictions.
- `ruff check backend/` → 0 errors.
- `pytest backend/tests/ -x` → all green.
- `bun run lint` (frontend) → 0 errors.
- `bun test` (frontend) → all green.
- Migration up/down SQL is symmetric (additive only).
- Plan ready for `/ak:cook`.

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Red-team spawn fails | Fallback to manual inline review using the same lens questions. |
| Validation questions rejected by user | Plan stays pending; user must answer to proceed. |
| Test pass reveals real bug | Return to owning phase, fix, re-run. |
| Migration asymmetry detected | Add a not-null `server_default` clause to the additive migration; verify with `alembic check`. |

## Security Considerations

The red-team lens 1 (Security Adversary) must explicitly address:
- 6-digit code entropy (1M space, 15-min ttl, 5/hr cap → ~50k attempts before lockout, infeasible).
- Hash storage (sha256, no plaintext).
- Race on atomic claim (single UPDATE claim).
- Banner information disclosure (only own session).
- Resend rate-limit bypass (separate bucket).
- JWT replay after verify (existing refresh-token rotation handles this).

## Next Steps

After green: `/ak:cook /media/congtuong/D/personal/badminton_management/plans/261006-1403-email-verification-register/plan.md`.