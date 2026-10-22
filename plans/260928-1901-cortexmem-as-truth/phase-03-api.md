# Phase 03 — API surface reads/writes via cortexmem

**Outcome**: `routers/preferences.py` unchanged externally — same GET/PATCH endpoints, same response shape. Internally, both go through cortexmem. `PreferencesResponse` shape stays identical (7 fields) so the front-end has zero contract changes.

**Files**:
- Modified: `agents/app/agent/preferences/store.py` (`get_prefs` rewrite)
- No change: `agents/app/routers/preferences.py` (already calls `get_prefs`/`patch_prefs`)

**Tasks**:

1. **Rewrite `get_prefs`** in `store.py`:
   - Resolve `profile_store` from agent context. If None → return `_default_dict(uid)`.
   - `profile = await profile_store.get(uid)` (returns `UserSkillProfile`).
   - Walk `profile.active_notes(kind="preference")` and produce a `{name: default_value}` dict.
   - Fallback per field: if cortexmem has no preference note, consult the typed scalar column (one-release compatibility).
   - For fields with no row AND no cortexmem note → default value.
   - For `auto_settle_samples`/`auto_settle_accepts` (counters, not booleans) → cast to int.

2. **Preserve external contract**:
   - Returned dict keys match `PreferencesResponse` model fields exactly: `user_id`, `preferred_language`, `last_used_bank_config_id`, `auto_settle_after_close`, `auto_settle_samples`, `auto_settle_accepts`, `qr_compact_mode`.
   - `Literal["vi", "en"]` validator stays on the response model.
   - No change to rate limiter, no change to router.

3. **Add a small admin endpoint** (optional, post-migration verification):
   - `GET /api/v1/preferences/raw` → returns the full cortexmem profile JSON (notes, lessons, patterns) for debugging.
   - Gated behind an env flag `PREFERENCES_RAW_ENABLED=true`; default off.
   - Skipped if user requests YAGNI; otherwise implemented in phase 06.

**Acceptance**:
- `pytest tests/test_preferences_api.py -v` → 7/7 pass.
- Front-end `bun test` → no changes needed.
- Manual: `curl PATCH /api/v1/preferences -d '{"preferred_language":"en"}'` → 200; then `curl GET /api/v1/preferences` → returns `en`.

**Failure handling**:
- `profile_store` missing in context → return defaults (factory may run in test mode without cortexmem).
- Cortexmem returns empty profile → return defaults.
- Cast failures (e.g. legacy note with non-UUID value) → log, fall back to typed scalar.

**Stop condition**: API surface unchanged from front-end perspective; 7/7 prefs tests pass.

---

## Commands

```bash
cd agents
ruff check app/
uv run pytest tests/test_preferences_api.py -v
```

## Front-end verification

```bash
cd frontend
bun test components/preferences 2>/dev/null || true   # if present
# Manual: open /t/<tenantId>/settings/preferences → toggle language → reload → value persists
```
