<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Auth Service

## Purpose
Handles user registration and login. On registration, creates a `User` record and auto-links any existing ghost `TenantMember` records that match the user's phone number or email. On login, verifies credentials and returns a JWT token. This is the only service domain that does not define its own `protocols.py` — it uses `app/auth/jwt.py` and `app/auth/password.py` directly.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `AuthService` with `register(email, password, name, phone)` and `login(email, password)` methods. Register hashes the password, creates User, and links ghost members. Login verifies password and returns JWT token |
| `ghost_login.py` | `GhostLoginService` — PIN auth for the ghost portal. The member is identified by their **phone number or email** (the one they gave the group; the admin reads it off the member list) or, for the legacy per-member links still in group chats, by `member_id`. A phone resolves only inside the tenant the share token names, so one shared link serves the whole group. Three limits: 5 wrong PINs / 15 min per `(member_id, ip)`, 10 wrong / 24 h per member (locks the member), and 20 wrong / 15 min per `(tenant_id, ip)` — the **group** budget, which is what makes one shared link safe |
| `pin_reset.py` | `PinResetService` — the member's sign-in PIN. `reset` issues a random six digits (the admin hands it over out of band); `set_pin` sets chosen digits. Both hash with bcrypt, clear `pin_disabled_at`, bump `auth_version` (so a session made against the old PIN stops working) and clear the lockout counters. A row with a `user_id` is refused unless the caller is that member (`allow_linked_account`): an admin-issued PIN must never be a credential for someone else's account |
| `verification_codes.py` | The two-step registration. `verify_code` resolves the access token the PIN sign-in minted (`ghost_token`) to the member it proves, and the join takes that member's row over to the new account — the only way to reach a row with no phone or email on file |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- Registration flow: hash password -> create User -> search TenantMember where `user_id IS NULL AND (phone = user.phone OR email = user.email)` -> set `user_id` on matching ghosts. If the phone matches one ghost and the email another, the join is refused as ambiguous and the admin merge resolves it. When the registration carries the token the PIN sign-in minted, the ghost row that token names is the one taken over — the only way to reach a row with neither contact.
- Login flow: fetch User by email -> verify_password -> create_token -> return token.
- This service does not have a `protocols.py` because it directly uses `app/auth/jwt.py` and `app/auth/password.py`.

### Testing Requirements
- Test registration with and without matching ghost members.
- Test login with correct and incorrect passwords.
- Test duplicate email registration rejection.
- See `tests/test_auth.py` for coverage.

### Common Patterns
- **Ghost linking**: After user creation, query `TenantMember` with `user_id=None` and the account's phone or email to auto-link; ambiguous cross-matches are refused.
- **Token generation**: `create_token(str(user.id))` — always pass string UUID.

## Dependencies

### Internal
- `../../auth/jwt.py` — `create_token` for JWT generation
- `../../auth/password.py` — `hash_password`, `verify_password`
- `../../models/user.py` — `User` model
- `../../models/tenant_member.py` — `TenantMember` model (for ghost linking)
- `../../shared/repository.py` — `SQLAlchemyRepository`

### External
- sqlalchemy (AsyncSession)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
