<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Auth

## Purpose
Authentication utilities providing JWT token creation/verification and password hashing/verification. These are low-level primitives used by `services/auth/service.py` for the full authentication flow and by `shared/dependencies.py` for request-level token extraction.

## Key Files
| File | Description |
|------|-------------|
| `jwt.py` | `create_token(user_id: str) -> str` — encodes JWT with `sub`, `exp`, `iat` claims using settings. `verify_token(token: str) -> dict` — decodes and returns payload. Uses `PyJWT` with HS256 algorithm |
| `password.py` | `hash_password(password: str) -> str` — bcrypt hash via `bcrypt.hashpw`. `verify_password(plain: str, hashed: str) -> bool` — bcrypt verification via `bcrypt.checkpw`. Uses `bcrypt` directly (not passlib) |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- JWT tokens carry `sub` (user_id as string), `exp` (expiration), `iat` (issued at) claims.
- Token expiration defaults to 1440 minutes (24 hours), configurable via `JWT_EXPIRE_MINUTES`.
- Password hashing uses `bcrypt` directly (version >= 5.0.0), not passlib's bcrypt wrapper.
- The `passlib[bcrypt]` dependency exists in `pyproject.toml` but `password.py` uses `bcrypt` directly.

### Testing Requirements
- `create_token` / `verify_token` are pure functions — test directly without DB.
- Password hashing tests verify that `hash_password` produces a valid bcrypt hash and `verify_password` round-trips correctly.

### Common Patterns
- **Token creation**: `token = create_token(str(user.id))` — always convert UUID to string.
- **Token verification**: `payload = verify_token(token); user_id = payload["sub"]` — extract `sub` claim.
- **Password flow**: `hashed = hash_password(plain); assert verify_password(plain, hashed)`.

## Dependencies

### Internal
- `../config.py` — `settings.JWT_SECRET`, `settings.JWT_ALGORITHM`, `settings.JWT_EXPIRE_MINUTES`

### External
- PyJWT (jwt.encode, jwt.decode)
- bcrypt (bcrypt.hashpw, bcrypt.checkpw, bcrypt.gensalt)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
