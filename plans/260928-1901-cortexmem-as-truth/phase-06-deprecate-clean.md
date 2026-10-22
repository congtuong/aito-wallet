# Phase 06 — Deprecate, document, lint clean

**Outcome**: Stale references to typed scalar column names purged from skills, docs, and lint configuration. Migration is complete and traceable in git history. No new ruff findings.

**Files**:
- Modified: `agents/app/agent/skills/courtpay-conductor/SKILL.md` (note that prefs live in cortexmem)
- Modified: `agents/app/agent/skills/debt-settlement-flow/SKILL.md` (same)
- Modified: `agents/app/agent/preferences/store.py` (final cleanup)
- Modified: `agents/app/models/user_skill_profile.py` (final docstring)
- New: `agents/docs/memory/cortexmem-as-truth.md` (architecture note)

**Tasks**:

1. **Update SKILL.md files**:
   - `courtpay-conductor/SKILL.md` line 23: replace `Scalars: preferred_language (vi/en), last_used_bank_config_id, auto_settle_after_close (tự học từ phản hồi user), qr_compact_mode` with `User-set preferences live in cortexmem notes (kind=preference). Reference: see app/agent/preferences/store.py:get_prefs — reads UserSkillProfile.notes filtered to kind=preference.`
   - `debt-settlement-flow/SKILL.md` lines 12, 14: same wording.

2. **Architecture doc** (`agents/docs/memory/cortexmem-as-truth.md`):
   - One-page note explaining:
     - Cortexmem owns all per-user memory (notes, lessons, patterns, ghosts, preferences).
     - Agno `learning=True` adds free-form episodic memory on top.
     - `user_skill_profiles.profile` JSONB blob is the cortexmem persistence layer.
     - Typed scalar columns were dropped in phase 05.
     - Read path: `loop.py:_render_memory_context` → `profile_store.get(user_id)` → `to_compact_prompt()`.
     - Write path: `routers/preferences.py` PATCH → `profile_store.upsert_note(kind="preference")`. Reflection → cortexmem ingest + note upsert.

3. **Final lint pass**:
   - `ruff check app/ scripts/` → 0 errors.
   - Remove any `noqa` markers added in earlier phases that are no longer needed.
   - `grep -r "preferred_language\|last_used_bank_config_id\|auto_settle_after_close\|qr_compact_mode" app/ scripts/ docs/` → only matches inside `cortexmem` references (allowed; documents the migration).

4. **Migration marker in code**:
   - In `user_skill_profile.py` module docstring: add `Migrated to cortexmem-only storage on 2026-09-28. See plans/260928-1901-cortexmem-as-truth/`.

5. **Changelog entry** (if CHANGELOG.md exists):
   - `### Changed — 2026-09-28: Cortexmem as single source of truth for per-user memory. user_skill_profiles typed scalar columns dropped. Migration: scripts/backfill_cortexmem_prefs.py + scripts/drop_typed_scalars.sql.`

**Acceptance**:
- `ruff check` clean.
- `grep` audit shows zero stale typed-scalar references outside cortexmem internals.
- Doc page reachable from repo root.
- Tests still green (220+).

**Failure handling**: None — pure cleanup phase.

**Stop condition**: All four checks green; ready for review and merge.

---

## Commands

```bash
cd agents
ruff check app/ scripts/
grep -rE "preferred_language|last_used_bank_config_id|auto_settle_after_close|auto_settle_samples|auto_settle_accepts|qr_compact_mode" app/ scripts/ docs/ 2>&1 | grep -v __pycache__ | grep -v cortexmem
uv run pytest -q --no-cov
```

## Rollback plan (if needed)

Phase 05 is the only irreversible step. Rollback requires:
1. Re-add typed columns via `ALTER TABLE user_skill_profiles ADD COLUMN ...` (manually restore from `user_skill_profiles_backup_260928`).
2. Revert model code in `user_skill_profile.py`.
3. Revert `preferences/store.py` to dual-write mode (phase 02 was the last dual-write commit before drop).
4. Re-run backfill in reverse (write typed scalars from cortexmem notes — mirror script).

Plan files kept in `plans/260928-1901-cortexmem-as-truth/` for the lifetime of the project.
