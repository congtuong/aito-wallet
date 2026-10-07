---
phase: 3
title: Atomic Register Phone-Match Merge
status: draft
depends-on: [2]
---

# Phase 3 — Atomic Register Phone-Match Merge

## Goal

When a user registers via share context (`share_token + tenant_id` in
`/api/auth/register/verify-code`) and an active ghost row in the target
tenant has the same E.164 phone, merge: set `user_id`, clear `pin_hash`,
clear `pin_disabled_at`, bump `auth_version`. Atomic with user creation.

## TDD red

`backend/tests/test_register_ghost_merge.py`:

- Happy path: ghost row with phone `+84912345678` exists; user
  registers with same phone + share context → ghost row's `user_id` set,
  `pin_hash` cleared, `pin_disabled_at` cleared, `auth_version`
  incremented
- No ghost row → no change (existing register test still passes)
- Ghost row but different phone → no change
- Mismatched PIN on ghost during merge (tenant has invite_pin, ghost
  has no pin, register PIN mismatch) → rollback user creation (no
  orphan)
- Merge invalidates outstanding ghost JWT (old JWT has old
  `auth_version`, request fails 401)
- Audit log row for `ghost_merged` with `member_id`, `user_id`,
  `outcome=merged`

## TDD green

### `backend/app/services/auth/service.py`

Inside `register()` after `_repository.create(user)` and before the
`tenant_id` share-context join:

```python
if share_token and tenant_id:
    # Atomic ghost-merge step
    from sqlalchemy import select
    from app.models.tenant_member import TenantMember
    from app.utils.phone import to_e164

    if user.phone:
        normalized = to_e164(user.phone)
        if normalized:
            stmt = select(TenantMember).where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.user_id.is_(None),
                TenantMember.phone == normalized,
                TenantMember.archived_at.is_(None),
            )
            ghost = (await self.db.execute(stmt)).scalars().first()
            if ghost:
                ghost.user_id = user.id
                ghost.pin_hash = None
                ghost.pin_disabled_at = None
                ghost.auth_version = (ghost.auth_version or 0) + 1
                await self.db.flush()
                await log_activity(
                    session=self.db,
                    tenant_id=tenant_id,
                    member_id=user.id,
                    action="ghost_merged",
                    entity_type="member",
                    entity_id=ghost.id,
                )
    # ... existing share-join code follows
```

Operation runs inside the same `async with self._db.begin()` transaction
the existing `register()` uses, so user creation + merge are atomic.

## Refactor

- Move merge logic into a private method
  `_merge_ghost_for_phone(user, tenant_id)` so the register() body
  stays readable.
- Audit log action constant `"ghost_merged"` documented in
  `docs/feature/member-management.md`.

## Verification

- `cd backend && uv run pytest backend/tests/test_register_ghost_merge.py -v`
- `cd backend && uv run pytest --tb=short` — full suite green
- Manual: register user, then later register second ghost at same
  phone, then register real user at that phone via share context →
  ghost becomes linked real member.

## Done when

- Tests green
- No orphan User rows under any failure path (existing atomicity test
  still passes)
- `git diff backend/app/services/auth/service.py` shows merge block only
- Commit: `feat(auth): atomic ghost-merge on share-context register`