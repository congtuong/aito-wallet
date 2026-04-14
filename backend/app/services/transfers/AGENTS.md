<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Transfers Service

## Purpose
Handles peer-to-peer transfers between tenant members. A transfer records that one member paid another member a specific amount. On creation, both the sender's and receiver's balances are recalculated. Transfers are used to settle debts outside of the cash out system (e.g., direct payments between members).

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `TransferService` — create transfer (from_member_id, to_member_id, amount, description), list transfers by tenant, get by ID. On creation: validates both members belong to tenant, creates Transfer record, recalculates balances for both members |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- **Transfer creation**: Validate both members exist in the tenant -> create `Transfer` record -> recalculate balance for both `from_member` and `to_member`.
- **Balance impact**: `from_member` balance increases (they sent money, so they are owed less or paid more), `to_member` balance decreases (they received money, offsetting what they owe). See `members/balance.py` for the formula.
- **Self-transfer prevention**: Validate `from_member_id != to_member_id`.
- No `protocols.py` — transfers are straightforward CRUD with balance side effects.

### Testing Requirements
- Test transfer creation between two members.
- Test balance updates after transfer (both sender and receiver).
- Test self-transfer rejection.
- Test transfer between members of different tenants (should fail).
- See `tests/test_transfers.py` for coverage.

### Common Patterns
- **Create and recalculate**: `transfer = repo.create(...); await recalculate(session, from_member_id); await recalculate(session, to_member_id)`.
- **Validation**: Check both member IDs belong to the same tenant before creating the transfer.
- **Activity logging**: Log with `action="created"`, `entity_type="transfer"`.

## Dependencies

### Internal
- `../../models/transfer.py` — `Transfer` model
- `../../models/tenant_member.py` — `TenantMember` model (for member validation)
- `../members/balance.py` — `recalculate()` for balance updates
- `../../shared/repository.py` — `SQLAlchemyRepository`
- `../../shared/activity.py` — `log_activity()`

### External
- sqlalchemy (AsyncSession)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
