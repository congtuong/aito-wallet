---
phase: 1
title: Schema + Model
status: draft
depends-on: []
---

# Phase 1 — Schema + Model

## Goal

Re-introduce nullable `user_id` on `tenant_members` (reverses 035) and
add `pin_hash`, `pin_disabled_at`, `auth_version` columns. Drop the
ghost-deprecation shim in `conftest.py`.

## TDD red

`backend/tests/test_ghost_schema.py`:

- `TenantMember(user_id=None, pin_hash="$2b$12$...")` round-trips through DB
- `pin_disabled_at: datetime | None` persists
- `auth_version: int = 0` default persists
- Alembic `037_ghost_restore` upgrade + downgrade (use real
  `alembic upgrade head` then `alembic downgrade -1` then upgrade again)
- DB-level constraint: no two active ghosts in same tenant with same
  `phone` (enforced in service; schema allows but service guards)

Tests must FAIL before migration/model changes.

## TDD green

### Migration `backend/alembic/versions/037_ghost_restore.py`

```python
"""Reintroduce ghost-member columns: nullable user_id, pin_hash,
pin_disabled_at, auth_version.

Reverts 035_drop_ghost_pathway on tenant_members only. event_votes
voter_kind deprecation is permanent — keep dropped.

Revision ID: 037_ghost_restore
Revises: 036_user_email_verification
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "037_ghost_restore"
down_revision = "036_user_email_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tenant_members") as batch_op:
        batch_op.alter_column("user_id", existing_nullable=False, nullable=True)
        batch_op.add_column(sa.Column("pin_hash", sa.String, nullable=True))
        batch_op.add_column(sa.Column("pin_disabled_at", sa.DateTime, nullable=True))
        batch_op.add_column(
            sa.Column("auth_version", sa.Integer, nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("tenant_members") as batch_op:
        batch_op.drop_column("auth_version")
        batch_op.drop_column("pin_disabled_at")
        batch_op.drop_column("pin_hash")
        batch_op.alter_column("user_id", existing_nullable=True, nullable=False)
```

### Model `backend/app/models/tenant_member.py`

```python
user_id: Mapped[uuid.UUID | None] = mapped_column(
    ForeignKey("users.id"), nullable=True, index=True
)
pin_hash: Mapped[str | None] = mapped_column(String, nullable=True)
pin_disabled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
auth_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
```

Keep `phone` validator, `balance`, `role`, `joined_at`, `archived_at`,
`archived_reason` as-is.

### Conftest `backend/tests/conftest.py`

Drop the `_fill_user_id_if_missing` event listener (lines 200–207).
With ghost deprecation gone, `TenantMember` accepts `user_id=None` and
the shim would silently rewrite real intent.

```python
# REMOVE:
# @sa_event.listens_for(_TenantMember, "before_insert")
# def _fill_user_id_if_missing(...)
```

Existing fixtures (`test_user`, `admin_member`, `regular_member`) keep
their explicit `user_id` — no churn there.

## Refactor

- `MemberService.add` still raises `ValueError("user_id is required")`
  at this phase. Phase 2 relaxes it for `as_ghost` path.
- `TenantService.join` still requires `user_id` (real-user path only).
  Phase 2 adds `as_ghost` kwarg.

## Verification

- `cd backend && uv run pytest backend/tests/test_ghost_schema.py -v`
  — all green
- `cd backend && uv run pytest --tb=short` — full suite green (other
  tests still pass; shim removal unblocks ghost-row creation)
- `cd backend && uv run alembic upgrade head && uv run alembic downgrade -1 && uv run alembic upgrade head`
  — round-trip migration clean

## Done when

- Tests green
- Migration round-trip clean
- `git diff backend/app/models/tenant_member.py` shows the four column
  changes
- `git diff backend/tests/conftest.py` shows the shim removal only
- Commit: `feat(schema): migration 037 reintroduces nullable user_id + pin columns`