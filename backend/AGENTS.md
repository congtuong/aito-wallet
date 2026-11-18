# Backend

Start with [`docs/architecture/backend.md`](../docs/architecture/backend.md);
business rules live under [`docs/domain/`](../docs/domain/).

## Non-negotiables

- `courtpay/main.py` mounts every router — a route not mounted there does not exist.
- Services own rules; routers validate and delegate.
- `get_db` owns the request transaction: one commit, rollback on error, then
  post-commit tasks. Never commit mid-request.
- Tenant scope comes from the validated member dependency; a foreign row is 404.
- Money is integer VND; balances are recomputed by `recalculate`, never
  incremented in place.
- Secrets (PINs, codes, tokens) are hashed, shown once.
- A schema change lands in `backend/migrations/` first; fresh DB bootstrap is
  `scripts/setup_db.py`.

## Verify

`cd backend && uv run pytest` (offline); `uv run pytest e2e -q` on the live stack.
