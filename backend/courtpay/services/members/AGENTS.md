<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Members Service

## Purpose
Manages tenant members within a badminton group. Supports two member types: ghost members (name + phone or email, no user account) and linked members (associated with a registered user via `user_id`). Handles ghost creation, listing, editing profiles, and linking ghost members to user accounts. Includes a dedicated `balance.py` module for recalculating member balances from source-of-truth data.

## Key Files
| File | Description |
|------|-------------|
| `members.py` | The member HTTP surface: list, get, create, update, archive, restore, and the PIN actions. `POST /{member_id}/reset-pin` issues a random PIN, `POST /{member_id}/set-pin` sets chosen digits (admin only), and `POST /me/pin` lets a member set, initialize or change their own — the current PIN is required once they have one |
| `service.py` | `MemberService` — add ghost member (name + phone or email), list members by tenant, edit member profile, link ghost to user account. Validates tenant membership |
| — | the member's **phone or email** is their identifier: what they type at the group's shared portal link, and what links a ghost row to the account they create on first sign-in. One is required when a member is added; each is unique inside a tenant (service guard + partial unique indexes) |
| `balance.py` | `recalculate(session, member_id) -> int` — recomputes balance from scratch: `+ verified_payments + cash_outs_paid - shares_in_closed_cash_outs - transfers_received + transfers_sent`. Updates member.balance and flushes |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- **Balance formula**: `balance = payments + cash_outs_paid - shares - transfers_received + transfers_sent`. This is the authoritative calculation — the stored `balance` field is a cache of this result.
- **Ghost members**: Created with `user_id=None`. When a user registers with a matching phone or email, the auth service auto-links them.
- **Linking is never admin-initiated.** `POST /members` accepts no `user_id` (the schema forbids extra fields): an admin can bind an arbitrary account, then issue that member's PIN, which would hand them the account. Linking happens only through the person's own registration/claim, plus the admin *merge* of two rows already in the same tenant.
- **Admin PINs are ghost-only.** `PinResetService.set_pin` refuses a row with `user_id` unless the caller is that member (`allow_linked_account` on `POST /me/pin`). Otherwise a shared six-digit PIN would be a credential for someone else's account.
- **Ownership is owner-only on every path.** `create` (a new `role="owner"` ghost), `update` (role change), `merge` (the stronger role carries onto the survivor), `restore` (the archived row comes back with its role) and `remove` all refuse an admin/tenant_admin actor; `tenant_admin` is gated with `owner` because every staff check treats it as admin-equivalent. A tenant also always keeps one active owner.
- **Archiving ends access.** `remove` sets `archived_at`, bumps `auth_version`, and the identity dependencies reject archived rows, so an outstanding JWT stops working immediately.
- `recalculate` is called by other services (cash_outs, payments, transfers) after balance-affecting operations.

### Testing Requirements
- Test ghost creation, listing, editing.
- Test balance recalculation with various combinations of payments, cash outs, and transfers.
- Test balance consistency after chained operations (see `tests/test_balance.py`, `tests/test_balance_consistency.py`).
- See `tests/test_members.py` for member CRUD coverage.

### Common Patterns
- **Ghost creation**: `repo.create(tenant_id=tenant_id, name=name, phone=phone, email=email, user_id=None, role="member", balance=0)`; one of phone/email is required.
- **Balance recalculation**: Call after any operation that affects the balance formula components.
- **Member lookup by tenant**: `repo.get_all(tenant_id=tenant_id)` — returns both ghost and linked members.

## Dependencies

### Internal
- `../../models/tenant_member.py` — `TenantMember` model
- `../../models/payment.py` — `Payment` model (for balance calc)
- `../../models/cash_out.py` — `CashOut`, `CashOutParticipant` models (for balance calc)
- `../../models/transfer.py` — `Transfer` model (for balance calc)
- `../../shared/repository.py` — `SQLAlchemyRepository`

### External
- sqlalchemy (AsyncSession, select, func)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
