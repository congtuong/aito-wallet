<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Auth Service

## Purpose
Handles user registration and login. On registration, creates a `User` record and auto-links any existing ghost `TenantMember` records that match the user's phone number. On login, verifies credentials and returns a JWT token. This is the only service domain that does not define its own `protocols.py` — it uses `app/auth/jwt.py` and `app/auth/password.py` directly.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `AuthService` with `register(email, password, name, phone)` and `login(email, password)` methods. Register hashes the password, creates User, and links ghost members. Login verifies password and returns JWT token |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- Registration flow: hash password -> create User -> search TenantMember where `user_id IS NULL AND phone = user.phone` -> set `user_id` on matching ghosts.
- Login flow: fetch User by email -> verify_password -> create_token -> return token.
- This service does not have a `protocols.py` because it directly uses `app/auth/jwt.py` and `app/auth/password.py`.

### Testing Requirements
- Test registration with and without matching ghost members.
- Test login with correct and incorrect passwords.
- Test duplicate email registration rejection.
- See `tests/test_auth.py` for coverage.

### Common Patterns
- **Ghost linking**: After user creation, query `TenantMember` with `user_id=None, phone=user.phone` to auto-link.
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
