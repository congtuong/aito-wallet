# courtpay/auth

## Overview

The cryptographic primitives of the application: password hashing and JWT
minting/verification, including the Redis-backed refresh-token denylist that
enforces one-time-use rotation. Nothing in this package knows about tenants
or business rules — it only knows about secrets and claims.

## Interface

### `jwt.py`

- `create_token(user_id: str, minutes: int = settings.JWT_EXPIRE_MINUTES, token_type: str = "access", extra_payload: dict | None = None) -> str` — Mint a signed JWT. The `sub` claim carries the caller id, plus `exp`, `iat`, `jti` and `type`. A `token_type` of `"refresh"` signs with `REFRESH_JWT_SECRET`; anything else signs with `JWT_SECRET`.
- `verify_token(token: str, expected_type: str = "access") -> dict` — Verify signature and expiry, and require the token's `type` claim to equal `expected_type`; a mismatch raises `InvalidTokenError`. The type claim is always checked.
- `revoke_refresh_token(refresh_token: str) -> None` — Synchronous entry point that schedules the async denylist write. Safe to call from a sync context such as a FastAPI handler.
- `assert_refresh_not_revoked(payload: dict) -> None` — Raise `InvalidTokenError` when the refresh token's `jti` is on the denylist. Call after `verify_token(token, expected_type="refresh")` to enforce one-time-use rotation.
- `password_version_from_payload(payload: dict) -> int` — Read the `password_version` claim. Tokens minted before the claim existed, or carrying a non-integer value, are treated as version `0`.
- `ghost_member_id_from_token(token: str | None) -> uuid.UUID | None` — The member id a ghost access token proves, when it is one. It verifies the raw token itself and returns `None` for anything that is not a ghost token. It is the proof a registration flow uses to merge a ghost row.
- `_revoked_key(jti: str) -> str` — Redis key for a denylisted token id; the key prefix is `_REVOKED_KEY_PREFIX = "jwt:revoked:"`.
- `_decode_refresh_payload(token: str) -> dict | None` — Decode a refresh token; `None` when it is malformed or undecodable.
- `_revocation_remaining_seconds(payload: dict) -> int | None` — Remaining lifetime of the token in seconds, or `None` when the token carries no `jti` / `exp` or has already expired.

### `password.py`

- `hash_password(password: str) -> str` — Produce a bcrypt hash.
- `verify_password(password: str, hashed: str) -> bool` — Check a plaintext password against a stored hash.

## Invariants

- Access and refresh tokens are signed with **different** secrets
  (`JWT_SECRET` vs `REFRESH_JWT_SECRET`); a refresh token never validates as
  an access token and vice versa.
- Every minted token carries a unique `jti`, so revocation is per-token and
  never invalidates a sibling session.
- The denylist entry's TTL equals the token's remaining lifetime, so the
  Redis set self-cleans and never grows past the configured refresh window.
- A token whose `password_version` is behind the live row is rejected by the
  dependency layer; version `0` is the floor for pre-claim tokens.
- A ghost access token names the member it authenticates. It is issued only
  after the member's PIN was verified at the group's shared link.

## Side Effects

- Writes to Redis when revoking a refresh token (`_revoke_in_redis`). The
  write is best-effort: a Redis outage is logged and swallowed rather than
  breaking authentication — the worst case is that a revoked refresh token
  stays replayable until its natural expiry, which is bounded by
  `REFRESH_TOKEN_EXPIRE_MINUTES`.
- Reads `settings` for the signing secrets, algorithm and TTLs.
- CPU-bound bcrypt hashing (CPU cost is intentional).

## Verification

- Run: `cd backend && uv run pytest`
