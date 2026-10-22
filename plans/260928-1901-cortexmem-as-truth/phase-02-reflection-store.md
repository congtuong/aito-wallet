# Phase 02 — Move typed scalar write paths to cortexmem

**Outcome**: `reflection.py` and `preferences/store.py` write only to cortexmem `MemoryNote(kind="preference")`. Typed scalar columns become read-only compatibility (no writes from app code).

**Files**:
- Modified: `agents/app/agent/preferences/store.py` (rewrite `patch_prefs`)
- Modified: `agents/app/agent/execution/reflection.py` (rewrite `_patch_bank_config`, `_patch_auto_settle`)

**Tasks**:

1. **Rewrite `patch_prefs`** in `app/agent/preferences/store.py`:
   - Delete `_EDITABLE_FIELDS`, `_row_to_dict`, `_default_dict` (scalar-specific).
   - New signature:
     ```python
     async def patch_prefs(user_id, updates: dict) -> dict
     ```
   - Path: for each `(key, value)` in updates, build `MemoryNote(kind="preference", name=key, default_value=value, user_id_supplied=True, decay_profile="permanent")` and call `profile_store.upsert_note(user_id, note)`.
   - Return the rendered profile as a flat dict by walking `profile.notes` filtered to `kind="preference"` and mapping `name → default_value`.
   - On missing `profile_store` (factory set to None): keep returning `_default_dict(uid)` so existing tests pass.

2. **Rewrite `_patch_bank_config`** in `reflection.py`:
   - Replace `await patch_prefs(user_id, {"last_used_bank_config_id": str(bc_id)})` with `await _prefs_store(user_id).upsert_note(user_id, MemoryNote(kind="preference", name="last_used_bank_config_id", default_value=str(bc_id), user_id_supplied=False, decay_profile="permanent"))`.
   - `_prefs_store(agent)` resolves `ctx["profile_store"]` or returns None.

3. **Rewrite `_patch_auto_settle`** in `reflection.py`:
   - Read current counts via the new `get_prefs(user_id)` which reads cortexmem profile (counts become preference notes `auto_settle_samples` and `auto_settle_accepts`).
   - Bump via `upsert_note`, then re-evaluate flip rule, then `upsert_note` for `auto_settle_after_close` if changed.

4. **Keep `get_prefs` reading typed scalars as fallback** for one release:
   - New behavior: read cortexmem first; if no preference notes for the field, fall back to typed scalar column; if no row exists, return default.
   - This preserves any code path that bypasses `patch_prefs` (none today, but defensive).

**Acceptance**:
- `pytest tests/test_preferences_api.py -v` → 7/7 pass (now using cortexmem path).
- `pytest tests/test_reflection.py -v` (if exists) → all pass; bank-config and auto-settle notes written to cortexmem.
- `pytest` full → 219+ pass, 0 failures.

**Test additions** (`tests/test_preferences_cortexmem.py`, new):
- `test_patch_writes_cortexmem_note` — PATCH lang=en → assert `profile.notes` contains `MemoryNote(name=preferred_language, default_value=en, user_id_supplied=True)`.
- `test_get_reads_cortexmem_first` — pre-seed cortexmem note, GET returns its value (not typed column).
- `test_reflection_bank_config_writes_note` — invoke reflection path, assert cortexmem note for `last_used_bank_config_id`.

**Failure handling**:
- `profile_store.upsert_note` raises → log + continue. Never raise from reflection or store.

**Stop condition**: New test file passes; full suite green; no typed-column writes in slow log.

---

## Commands

```bash
cd agents
ruff check app/
uv run pytest tests/test_preferences_api.py tests/test_preferences_cortexmem.py -v
uv run pytest -q --no-cov
```
