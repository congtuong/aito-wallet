# Phase 01 — Phone E.164 Normalization

## Overview

- Priority: P1
- Status: Pending
- Effort: 1d
- Depends on: —
- Parallel-safe with: 02, 04

All phone numbers stored as E.164 (`+84912345678`). Single helper, all writes pass through it, all reads normalize before compare. No DB migration (prod empty per user).

## Architecture

```
utils/phone.py         to_e164(raw) -> str
                       is_valid_e164(s) -> bool
                       normalize_or_none(s) -> str | None
                          │
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
members/service.py     tenants/service.py     auth/service.py
  add()                  join()                register()
  update()               match_ghost()         auto_link_ghost()
```

Library: `phonenumbers` (Google libphonenumber, Python port). Detects VN by default; falls back to raw if parse fails.

## Files

### Create
- `backend/app/utils/phone.py` — E.164 helper (~40 lines)
- `backend/tests/test_phone_normalize.py` — corner cases (~50 lines)

### Modify
- `backend/app/services/members/service.py` — `add()` stores `to_e164(phone)`
- `backend/app/services/tenants/service.py` — `join()` matches normalized
- `backend/app/services/auth/service.py:77` — `register()` normalizes before `auto_link_ghost`
- `backend/pyproject.toml` — add `phonenumbers` dep
- `backend/scripts/normalize_phones.py` — one-shot dev script (no-op on prod)

## Implementation Steps

1. Add `phonenumbers` to `pyproject.toml` deps. `pip install -e .` (or uv sync).
2. Create `backend/app/utils/phone.py` with `to_e164(raw: str) -> str | None`.
   - Strip whitespace, parens, dashes.
   - Default region `VN` if `+` missing.
   - Return `None` on parse fail.
3. Modify `MemberService.add` (service.py:19) — store `to_e164(phone)`.
4. Modify `TenantService.join` (service.py:63) — match `TenantMember.phone == to_e164(user.phone)`.
5. Modify `AuthService.register` (service.py:77) — normalize before `auto_link_ghost`.
6. Add `backend/scripts/normalize_phones.py` — idempotent re-normalize for any legacy rows.
7. Write `test_phone_normalize.py` — 12 cases (`+84...`, `0...`, `(+84)...`, spaces, parens, dashes, invalid).
8. Verify `test_member_name_and_ghost_link.py` still passes.

## Todo

- [ ] Add `phonenumbers` dep
- [ ] Write `utils/phone.py`
- [ ] Update `MemberService.add`
- [ ] Update `TenantService.join`
- [ ] Update `AuthService.register`
- [ ] Write normalize script
- [ ] Tests pass

## Success Criteria

- `to_e164("+84 912 345 678") == to_e164("0912345678") == "+84912345678"`
- `MemberService.add("+84 912 345 678")` and `MemberService.add("0912345678")` raise `DuplicatePhoneError`.
- `test_phone_normalize.py` 12/12 pass.
- `test_member_name_and_ghost_link.py` 5/5 still pass.
- `ruff check backend/` clean.

## Risk

| Risk | Mitigation |
|---|---|
| Stored ghost phone not normalized at deploy | Run `normalize_phones.py` once before deploy |
| `phonenumbers` parse rejects legacy phones | Fallback `normalize_or_none` returns raw if parse fails; flag for manual review |
| Region detection wrong (non-VN users) | Default VN, allow override via env var `PHONE_DEFAULT_REGION` |

## Security

None. Pure data normalization.