# Phase 10 — Tests + Cleanup

## Overview

- Priority: P1
- Status: Pending
- Effort: 2d
- Depends on: 01–09

Integration tests for all new endpoints + behaviors. Component tests for new UI. Final lint + typecheck + build pass. Documentation update.

## Architecture

```
backend/tests/
  test_phone_normalize.py        (Phase 01)
  test_member_soft_delete.py     (Phase 02)
  test_member_merge.py           (Phase 03)
  test_auto_link_audit.py        (Phase 03)
  test_ghost_rate_limit.py       (Phase 04)
  test_change_pin.py             (Phase 04)
  test_preview_link.py           (Phase 04)
  test_activity_log.py           (Phase 09)
  test_member_search.py         (Phase 08)

frontend/components/members/__tests__/
  MergeMemberDialog.test.tsx    (Phase 06)
  MemberRow.test.tsx            (Phase 05)
  ArchiveSidePanel.test.tsx     (Phase 07)
  MemberDetailTabs.test.tsx     (Phase 08)

e2e/
  ghost_merge_flow.spec.ts      Playwright
  member_archive_restore.spec.ts Playwright
```

## Files

### Create
- All test files above
- `docs/feature/member-management.md` — admin guide

### Modify
- `docs/README.md` — link new doc
- `backend/pyproject.toml` — ensure test deps installed
- `frontend/package.json` — ensure test deps installed

## Implementation Steps

1. Write all unit tests listed above.
2. Write integration tests with seeded fixture (1 tenant, 2 users, 5 members, 10 transfers, 5 events).
3. Write component tests with React Testing Library.
4. Write 2 Playwright E2E flows.
5. Run full test suite: `pytest backend/tests/` + `npm test` + `npx playwright test`.
6. Coverage report: target 80%+ on touched modules.
7. Write `docs/feature/member-management.md`:
   - How to merge 2 members
   - How to restore archived
   - How to interpret ghost badges
   - How to read activity log
   - Troubleshooting: phone format errors, merge undo failures
8. Update main docs index.

## Todo

- [ ] Backend unit tests
- [ ] Backend integration tests
- [ ] Frontend component tests
- [ ] E2E tests
- [ ] Run full suite
- [ ] Coverage check
- [ ] Write admin guide
- [ ] Update docs index

## Success Criteria

- All new tests pass.
- Existing tests still pass (no regression).
- Coverage ≥80% on `members/`, `auth/`, `tenants/`, `ghost/`.
- E2E flows green.
- `ruff check backend/` + `ruff format --check` clean.
- Frontend lint + typecheck clean.
- Docs published.

## Risk

| Risk | Mitigation |
|---|---|
| Test DB drift | Use dedicated test DB; reset between tests via pytest fixture |
| E2E flaky | Tag with `testId` for retry; quarantine known-flaky |
| Coverage gap hidden | Run `coverage report --fail-under=80` in CI |

## Security

- Tests use isolated tenant + test users.
- No real PII in test fixtures.