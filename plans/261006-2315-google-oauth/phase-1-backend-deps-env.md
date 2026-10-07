# Phase 1: Backend deps + env

## Goal

Add `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` settings + document them in `.env.example`. No new package deps.

## Files

- `backend/app/config.py` — add 3 fields.
- `backend/.env.example` — add 3 lines (commented as dev defaults).

## Steps

1. Edit `backend/app/config.py`. After `FRONTEND_URL: str = "http://localhost:3000"` insert:
   ```python
   GOOGLE_CLIENT_ID: str | None = None
   GOOGLE_CLIENT_SECRET: str | None = None
   GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/auth/google/callback"
   ```
   Keep them optional (`str | None`) so dev boots without OAuth creds; Phase 3 endpoints short-circuit with 503 if `GOOGLE_CLIENT_ID` is missing.

2. Edit `backend/.env.example`. Append at bottom:
   ```
   # Google OAuth (optional — required only for /api/auth/google/* endpoints)
   GOOGLE_CLIENT_ID=
   GOOGLE_CLIENT_SECRET=
   GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/google/callback
   ```

3. Run `cd backend && python -c "from app.config import settings; print(settings.GOOGLE_REDIRECT_URI)"` to confirm Settings still loads.

## Validation

- `ruff check backend/app/config.py backend/.env.example` passes.
- `python -c "from app.config import settings"` runs without error.

## Risk

- Adding required fields would block dev boot. Mitigation: optional `str | None` for `CLIENT_ID/SECRET`.