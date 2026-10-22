# Phase 05 — Drop typed scalar columns

**Outcome**: `user_skill_profiles` table contains only the cortexmem JSONB blob (`profile`, `profile_version`, `updated_at`) plus the `user_id` PK. Typed scalar columns (`preferred_language`, `last_used_bank_config_id`, `auto_settle_after_close`, `auto_settle_samples`, `auto_settle_accepts`, `qr_compact_mode`) removed. All reads/writes go through cortexmem.

**Files**:
- Modified: `agents/app/models/user_skill_profile.py` (drop columns)
- New: `agents/scripts/drop_typed_scalars.sql` (manual migration)
- Modified: `agents/app/agent/preferences/store.py` (drop fallback path)

**Tasks**:

1. **Author the manual SQL migration**:
   ```sql
   -- scripts/drop_typed_scalars.sql
   -- Run via psql or run inline via app startup hook.
   -- Idempotent: each ALTER guards with IF EXISTS.

   ALTER TABLE user_skill_profiles DROP COLUMN IF EXISTS preferred_language;
   ALTER TABLE user_skill_profiles DROP COLUMN IF EXISTS last_used_bank_config_id;
   ALTER TABLE user_skill_profiles DROP COLUMN IF EXISTS auto_settle_after_close;
   ALTER TABLE user_skill_profiles DROP COLUMN IF EXISTS auto_settle_samples;
   ALTER TABLE user_skill_profiles DROP COLUMN IF EXISTS auto_settle_accepts;
   ALTER TABLE user_skill_profiles DROP COLUMN IF EXISTS qr_compact_mode;
   ```
   - Verified locally first: dump schema, apply, dump again, confirm only `user_id`, `profile`, `profile_version`, `updated_at` remain.
   - Snapshot the table before drop (just in case): `CREATE TABLE user_skill_profiles_backup_260928 AS TABLE user_skill_profiles;` — manual, gated on user confirmation.

2. **Update the model**:
   - Drop all `Mapped[...]` declarations for the typed scalars.
   - Keep `_JsonSerializedDict` for `profile` (sqlite compat).
   - Drop the `_JsonSerializedDict` if sqlite tests pass with `JSON().with_variant(JSONB(), "postgresql")` after the column-only model lands — assess in this phase.
   - Update module docstring to reflect cortexmem-only ownership.

3. **Drop fallback path in `get_prefs`**:
   - Remove the "if no cortexmem note, fall back to typed scalar" branch.
   - Pure cortexmem read.

4. **Update callers**:
   - `routers/preferences.py` — no code change (response shape stays same).
   - `reflection.py` — remove any `row.preferred_language`-style direct attribute access (none today, but verify).
   - `loop.py` — already cortexmem-only after phase 04.

5. **Smoke test**:
   - Boot agents service against a fresh Postgres container.
   - Send a chat request → `user_skill_profiles` row created with `profile='{}'`.
   - PATCH `qr_compact_mode=true` → `profile.notes` contains the note; no typed column touched.
   - Send a second chat request → reflection writes preference note for `last_used_bank_config_id` after a `generate_bank_transfer_qr` success.

**Acceptance**:
- Postgres schema dump shows only `user_id`, `profile`, `profile_version`, `updated_at`.
- `uv run pytest -q --no-cov` → 220+ pass, 0 failures.
- Manual boot smoke: `/health` 200, `/api/v1/preferences` GET returns defaults, PATCH persists, GET returns persisted.

**Failure handling**:
- Front-end reading a now-dropped column → 500 on /preferences. Mitigation: front-end reads from response shape, not raw columns; the response shape is identical, so no front-end change needed. Verify with `curl`.

**Stop condition**: Schema clean, tests green, smoke clean, no front-end breakage.

---

## Commands

```bash
# Pre-flight
docker compose exec db pg_dump -t user_skill_profiles --schema-only

# Apply
docker compose exec -T db psql -U app -d badminton < agents/scripts/drop_typed_scalars.sql

# Verify
docker compose exec db pg_dump -t user_skill_profiles --schema-only
docker compose exec db psql -U app -d badminton -c "\d user_skill_profiles"

# Tests
cd agents
uv run pytest -q --no-cov
ruff check app/

# Smoke
curl -fsS http://localhost:8001/health
curl -fsS -X PATCH http://localhost:8001/api/v1/preferences \
  -H 'Authorization: Bearer <jwt>' \
  -H 'Content-Type: application/json' \
  -d '{"qr_compact_mode": true}'
curl -fsS http://localhost:8001/api/v1/preferences \
  -H 'Authorization: Bearer <jwt>'
```
