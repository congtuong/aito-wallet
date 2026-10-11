---
phase: 02
title: Backend services — EventService, votes, conversion
depends_on:
  - phase-01-backend-foundation
files_added:
  - backend/app/services/events/__init__.py
  - backend/app/services/events/service.py
  - backend/app/services/events/votes.py
  - backend/app/services/events/conversion.py
files_edited: []
---

# Phase 02 — Backend services

## Goal

Implement the three service modules. No routers, no tests yet (phase 03).

## File-by-file

### `backend/app/services/events/__init__.py` (NEW)

Empty marker file.

### `backend/app/services/events/service.py` (NEW) — `EventService`

Functions (all `async`, take `db: AsyncSession` as first arg):

```python
class EventService:
    @staticmethod
    async def create(db, *, tenant_id, created_by_member, payload: EventCreate) -> Event: ...
    @staticmethod
    async def list(db, *, tenant_id, status_filter: str | None, page: int, page_size: int) -> tuple[list[Event], int]: ...
    @staticmethod
    async def get(db, *, event_id: uuid.UUID) -> Event | None: ...
    @staticmethod
    async def get_for_member(db, *, event_id, member) -> EventDetailResponse: ...
    @staticmethod
    async def update(db, *, event_id, requester_member, payload: EventUpdate) -> Event: ...
    @staticmethod
    async def delete(db, *, event_id, requester_member) -> None: ...
    @staticmethod
    async def close_voting(db, *, event_id, requester_member) -> Event: ...
```

**Authorization rules**:

- `update` / `delete` / `close_voting` — only host (event.created_by_member_id) OR admin/owner role. Others get 403.
- `delete` — refuse if `event.status == 'converted'` (return 409 with `detail="Cannot delete converted event"`).
- `close_voting` — refuse if `event.status != 'open'`.

**`get_for_member`** — load event + votes (eager). Compute `is_joined` from `member.id in {vote.voter_member_id for vote in event.votes}`. Resolve `created_by_name` from `event.created_by_member_id` → `tenant_members.name`. Build `EventDetailResponse`.

**`list`** — paginate. Return `(items, total)`. Caller maps items to `EventListResponse` with vote counts and `is_joined` from a separate vote-count query (avoid N+1 with a single `COUNT(*) GROUP BY event_id` subquery if needed).

### `backend/app/services/events/votes.py` (NEW) — vote logic

```python
async def cast_vote(db, *, event_id, voter_member, kind: Literal["member", "ghost"]) -> EventVote
async def retract_vote(db, *, event_id, voter_member) -> None
```

**`cast_vote`**:

1. Load event; refuse if not found (404) or `status != 'open'` (409 with `detail="Voting closed"`).
2. SELECT existing vote on `(event_id, voter_member.id)` — if exists, return it (idempotent).
3. INSERT new row with `voter_kind=kind`, `voter_name_snapshot=voter_member.name`, `voter_user_id=voter_member.user_id`.
4. Commit + return.

**`retract_vote`**:

1. Load event; refuse if `status != 'open'` (cannot retract after close).
2. DELETE the vote; 404 if no row.

### `backend/app/services/events/conversion.py` (NEW) — `convert_to_cash_out`

```python
async def convert_to_cash_out(
    db, *, event_id, requester_member, payload: EventConvertRequest,
) -> tuple[Event, CashOut]:
```

Steps (mirror plan §Service layer):

1. Load event with votes; refuse if not found (404) or `status != 'voting_closed'` (409).
2. Collect voter member ids (sorted for stable splitting); raise 409 listing missing voters if any `voter_member_id` no longer resolves to a `TenantMember`.
3. Validate `split_type`:
   - `equal` → no extra validation
   - `custom` → `set(custom_amounts.keys()) == {str(v) for v in voters}` AND `sum(custom_amounts.values()) == payload.total_amount` else 422 with diff
   - `percentage` → `set(percentages.keys()) == {str(v) for v in voters}` AND `sum == 100` else 422 with diff
   - `host_pays_all` → participant_ids = [host_paid_by_member_id], paid_by = host
4. Build one `ParticipantScopedLineItemCreate`:
   ```python
   line_item = ParticipantScopedLineItemCreate(
       description=payload.line_item_description,
       quantity=1,
       unit_price=payload.total_amount,
       split_type="equal" if payload.split_type != "host_pays_all" else "equal",  # cash_outs service splits; for host_pays_all we set participants=[host]
       participant_ids=voters if payload.split_type != "host_pays_all" else [host_paid_by_member_id],
       custom_amounts=payload.custom_amounts if payload.split_type == "custom" else None,
       percentages=payload.percentages if payload.split_type == "percentage" else None,
   )
   ```
5. Call `CashOutService.create(db, tenant_id=event.tenant_id, created_by=requester_member.id, paid_by=payload.paid_by_member_id, title=payload.title or event.title, category=payload.category, line_items_data=[line_item], notes=payload.notes)`. Read `CashOutService.create` signature from `backend/app/services/cash_outs/service.py` to match exactly.
6. Update event: `cash_out_id = new_cash_out.id`, `host_paid_by_member_id = payload.paid_by_member_id`, `status = 'converted'`, `converted_at = now()`.
7. Dispatch notifications:
   - For each voter: `notification_service.send(member_id=voter_member_id, type='event_converted', title=..., payload={'event_id': ..., 'cash_out_id': new_cash_out.id, 'deep_link': f'/t/{tenant_id}/finance?cashOut={new_cash_out.id}'})`
   - Same for host (if not already a voter)
8. Commit + return.

**Imports**:

```python
from app.services.cash_outs.service import CashOutService
from app.services.notifications.service import NotificationService
from app.models.event import Event, EventVote
from app.models.tenant_member import TenantMember
from app.schemas.event import EventConvertRequest
from app.schemas.cash_out import ParticipantScopedLineItemCreate
```

**Notes for `CashOutService.create`**:

- Existing signature is `create(db, *, tenant_id, created_by, paid_by, title, category, line_items_data, notes)` based on prior exploration. Verify exact kwargs before wiring.
- Existing service handles `split_type` + creates `Transfer` rows per non-paid_by participant → paid_by. So for `equal/custom/percentage`, transfers are auto-generated. For `host_pays_all`, participant_ids=[host] means no transfers.
- Existing service rejects empty `participant_ids` — ensure voter list is never empty when split_type != host_pays_all.

## Acceptance

- [ ] `cd backend && python -c "from app.services.events.service import EventService; print('ok')"` exits 0
- [ ] `cd backend && python -c "from app.services.events.conversion import convert_to_cash_out; print('ok')"` exits 0
- [ ] `cd backend && ruff check app/services/events/` exits 0
- [ ] Manual smoke (deferred to phase 03 with tests): create → vote → close → convert round-trips
