# Repositories

## Overview

Data-access layer between the tool layer and the ORM. Repositories encapsulate
the tenant-scoped queries so that tools never hand-write `select()` statements
for the entities they own. Every repository works against an `AsyncSession`
supplied by the caller and never opens or commits a transaction of its own
(except where explicitly documented).

## Interface

- `SQLAlchemyRepository` (`base.py`) — generic repository over a `Base` model; `get_by_id(id)`, `create(**kwargs)`.
- `MemberRepo` (`member_repo.py`) — `get_by_tenant(tenant_id, search=None)`, `get_by_name(tenant_id, name)`.
- `CashOutRepo` (`cash_out_repo.py`) — `list_by_tenant(tenant_id, status=None, category=None, title_search=None, paid_by=None)`, `create_with_line_items(...)`, `update_payer(cash_out_id, new_payer_id, tenant_id)`, `close_and_update_balances(cash_out_id, tenant_id)`. Both take a required `tenant_id` and scope the row read by it.
- `TransferRepo` (`transfer_repo.py`) — `list_by_tenant(tenant_id, status=None, from_member_id=None, to_member_id=None)`, `create_and_update_balances(tenant_id, from_member_id, to_member_id, amount, description=None, created_by=None)`.
- `NotificationRepo` (`notification_repo.py`) — `list_by_member(tenant_id, member_id, unread_only=False, type=None)`, `mark_read(notification_id, member_id)`, `mark_all_read(tenant_id, member_id)`.
- `RecurringRepo` (`recurring_repo.py`) — `list_by_tenant(tenant_id, is_active=None, category=None, title_search=None)`, `get_by_id_tenant(recurring_id, tenant_id)`, `create_template(...)`, `update_template(recurring_id, tenant_id, **kwargs)`, `toggle_active(recurring_id, tenant_id)`, `delete_template(recurring_id, tenant_id)`.
- `EventRepo` (`event_repo.py`) — standalone repository (not a `SQLAlchemyRepository` subclass): `get(event_id)`, `list_by_tenant(tenant_id, status_filter)`, `create(...)`, `set_status(event, status)`, `cast_vote(event=..., voter=..., kind=...)`, `list_voters(event_id)`.

## Invariants

- The repository methods that read tenant-owned *collections* take the `tenant_id` as an explicit filter (`MemberRepo.get_by_tenant`, `MemberRepo.get_by_name`, `CashOutRepo.list_by_tenant`, `TransferRepo.list_by_tenant`, `NotificationRepo.list_by_member`, `NotificationRepo.mark_all_read`, `RecurringRepo.list_by_tenant`, `RecurringRepo.get_by_id_tenant`, `EventRepo.list_by_tenant`) — tenant scoping is never inferred from the caller. The *by-id* lookups do not carry a tenant predicate: `SQLAlchemyRepository.get_by_id(id)` (also `MemberRepo.get_by_id`), `EventRepo.get(event_id)`, `EventRepo.list_voters(event_id)` read by primary key, and `NotificationRepo.mark_read(notification_id, member_id)` reads by member (a member belongs to exactly one tenant). For those, tenant scoping is enforced in the tool layer *before* the repository call — `event_tools._load_tenant_event`, `member_tools._resolve_member_or_raise` — and never inferred from the repository alone.
- Repositories flush but do not commit; the tool layer owns the transaction boundary and decides when work becomes durable.
- `MemberRepo.get_by_name` matches the exact name within a tenant — name uniqueness is enforced by callers, not by a database constraint on `tenant_members`.
- `CashOutRepo.create_with_line_items` derives `total_amount` from the line items, subtracts the cash-out-level discount, and auto-generates the title from the first line item when none is supplied.
- `CashOutRepo.close_and_update_balances` creates one `pending` transfer per participant other than the payer, flips the cash out to `closed`, and recalculates the balance of every affected member.
- `CashOutRepo.update_payer` and `close_and_update_balances` refuse to act on a cash out whose status is not `open`, or whose `tenant_id` does not match.
- `RecurringRepo` stores line items as a JSON string in a `Text` column; `update_template` re-serializes a list before assignment.
- `EventRepo.cast_vote` is idempotent — voting twice returns the existing vote instead of inserting a duplicate, and swallows a unique-constraint `IntegrityError` by returning `None`.
- `EventRepo.set_status` stamps `voting_closed_at` when the status becomes `voting_closed`.
- `TransferRepo.create_and_update_balances` creates the transfer with status `completed` and recalculates both sides' balances; it raises `ValueError` when either member does not exist.

## Side Effects

- Reads and writes the PostgreSQL database through the shared async engine and the caller-supplied session.
- `create*` and `close_and_update_balances` insert rows and flush the session; balance recalculation writes `TenantMember.balance`.
- `RecurringRepo.delete_template` issues a row delete (and therefore a flush).
- `NotificationRepo.mark_all_read` issues a bulk `UPDATE` and returns the affected row count.

## Verification

- Run: `cd mcp && uv run pytest`
