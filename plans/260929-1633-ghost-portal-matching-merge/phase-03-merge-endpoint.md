# Phase 03 — Merge Endpoint (Preview + Execute + Undo)

## Overview

- Priority: P1
- Status: Pending
- Effort: 3d
- Depends on: 01, 02
- Blocks: 05, 06, 09

Manual merge of 2 duplicate members. Preview endpoint returns FK counts per table. Execute endpoint reassigns all FKs transactionally. Undo endpoint restores the absorbed member within 24h window.

Auto-link on register (`auto_link_ghost`) keeps global scope but becomes hardened: transactional, idempotent, audit-write per match.

## Architecture

```
POST /api/tenants/{tid}/members/{survivor_id}/merge-preview
  body: {absorbed_id}
  → MergePreview{
    absorbed_count: {
      transfers_in: N, transfers_out: N, transfers_created: N,
      event_votes: N, events_created: N, events_host_paid: N,
      cash_outs_paid: N, cash_outs_participated: N,
      settlements_in: N, settlements_out: N,
      notifications: N, activity_log: N
    },
    balance_delta: int,
    ghost_link_will_absorb: bool,
    warnings: [str]
  }

POST /api/tenants/{tid}/members/{survivor_id}/merge
  body: {absorbed_id, confirm: bool}
  → MergeResult{
    survivor_id, absorbed_id,
    reassigned: {...counts...},
    audit_id: UUID
  }

POST /api/tenants/{tid}/merge-audit/{audit_id}/undo
  → RestoreResult{...}
  → 410 Gone if audit > 24h old
```

Auto-link (kept global):
```
AuthService.register(phone)
  ↓ normalize phone (Phase 01)
  ↓ BEGIN
      for each TenantMember WHERE phone == p AND user_id IS NULL:
        link(user.id, name)  -- idempotent
        write audit ghost.linked
    COMMIT
```

## Files

### Create
- `backend/app/services/members/merge_service.py` — core algorithm
- `backend/app/schemas/merge.py` — MergePreview, MergeRequest, MergeResult
- `backend/app/routers/members.py` — add 3 new endpoints (existing file)
- `backend/app/services/members/auto_link_ghost.py` — extracted from service.py
- `backend/tests/test_member_merge.py`
- `backend/tests/test_auto_link_audit.py`

### Modify
- `backend/app/services/auth/service.py:77` — call hardened `auto_link_ghost`
- `backend/app/services/members/service.py` — extract `auto_link_ghost` to new module
- `backend/app/services/activity_log.py` — write `member.merged`, `member.unmerged`, `ghost.linked`

## Implementation Steps

1. Extract `auto_link_ghost` from `members/service.py:86-101` into new file, wrap in `async with db.begin()`.
2. Make idempotent: skip if `member.user_id == user_id` already.
3. Write `merge_service.py`:
   ```python
   async def preview(db, tenant_id, survivor_id, absorbed_id) -> MergePreview
   async def execute(db, tenant_id, survivor_id, absorbed_id, actor_id) -> MergeResult
   async def undo(db, audit_id, actor_id) -> RestoreResult
   ```
4. `execute` algorithm:
   - Begin transaction
   - Lock both rows (`SELECT ... FOR UPDATE`)
   - Validate: same tenant, both not archived, distinct, both visible to actor
   - Reassign each FK table (`UPDATE ... SET from_member_id = survivor WHERE from_member_id = absorbed`)
   - JSONB participants: pull → update → push back
   - `survivor.balance += absorbed.balance`
   - `survivor.user_id = absorbed.user_id if survivor.user_id is None else survivor.user_id`
   - `absorbed.archived_at = now(); absorbed.archived_reason = f'merged_into:{survivor_id}'`
   - Write `activity_log` with full snapshot
   - Commit
5. Endpoints in `routers/members.py`:
   - `/merge-preview`, `/merge`, `/merge-audit/{id}/undo`
   - Permission: admin or owner
6. `auto_link_ghost` hardened with transaction + audit per match.
8. Tests:
   - Preview returns accurate counts (seed all FK types)
   - Execute reassigns correctly
   - Rollback on simulated FK error
   - Undo restores absorbed + reverses FKs (no new FKs added since)
   - Auto-link idempotent: register twice, only 1 link

## Todo

- [ ] Extract auto_link_ghost to module
- [ ] Write merge_service.py
- [ ] Add MergePreview/Request/Result schemas
- [ ] Add 3 endpoints
- [ ] Harden auto_link with tx + audit
- [ ] Write tests

## Success Criteria

- Preview on member A with 3 transfers → accurate count of 3 in `transfers_in`.
- Execute reassigns all FKs; absorbed becomes archived.
- Concurrent register with same phone: only one link wins, no double-link.
- Undo within 24h restores absorbed with all FKs reverted.
- Audit log entries for merge, undo, ghost.linked.
- Existing tests still pass.

## Risk

| Risk | Mitigation |
|---|---|
| Concurrent merge of same pair | Row lock (`SELECT FOR UPDATE`); 2nd waits or returns 409 |
| Undo after new FKs added to absorbed | Audit stores full FK snapshot at merge time; undo restores from snapshot, refuses if conflicts |
| Transaction too long | Batch FK updates; if >10 tables, break into chunks within single tx |
| JSONB participants update race | Single-row lock on cash_out; serializable isolation if needed |
| 24h undo window too short / long | Configurable via `MERGE_UNDO_WINDOW_HOURS` env |

## Security

- Merge = admin or owner only.
- Undo = original actor or higher role.
- Audit log immutable (append-only).