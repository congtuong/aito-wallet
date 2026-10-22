# Phase 01 — Backfill cortexmem from typed scalar columns

**Outcome**: Every existing row in `user_skill_profiles` with non-default typed scalars has a corresponding `MemoryNote(kind="preference", user_id_supplied=True)` in the cortexmem profile blob. Idempotent — rerunning produces zero duplicates.

**Files**:
- New: `agents/scripts/backfill_cortexmem_prefs.py` (idempotent ETL script)
- Modified: `agents/scripts/__init__.py` (if missing)

**Tasks**:

1. **Author the script**:
   ```python
   """One-shot backfill: typed scalar prefs -> cortexmem MemoryNote(kind='preference').

   Idempotent. Reruns are safe — notes are deduped by (kind, name) via the
   store's `note_index`. Run from project root:
       uv run python -m scripts.backfill_cortexmem_prefs [--dry-run] [--batch N]
   """
   ```
   - Open one Postgres session (env: `DATABASE_URL`).
   - Stream `SELECT user_id, preferred_language, last_used_bank_config_id,
     auto_settle_after_close, auto_settle_samples, auto_settle_accepts,
     qr_compact_mode FROM user_skill_profiles` in batches of 500.
   - For each row, build a list of `MemoryNote` for non-default values:
     - `preferred_language != "vi"` → note name=preferred_language, default_value=lang
     - `last_used_bank_config_id not null` → note name=last_used_bank_config_id, default_value=str(uuid)
     - `auto_settle_after_close is False` → note name=auto_settle_after_close, default_value=False
     - `auto_settle_samples > 0` → note name=auto_settle_samples, default_value=n
     - `auto_settle_accepts > 0` → note name=auto_settle_accepts, default_value=n
     - `qr_compact_mode is True` → note name=qr_compact_mode, default_value=True
   - Each note carries `user_id_supplied=True`, `decay_profile="permanent"`, `tags=["migrated_from_scalar"]`.
   - For each note: `await profile_store.upsert_note(user_id, note)`.
   - `--dry-run` prints counts only; no writes.

2. **Verify on staging**:
   - Snapshot row count before: `SELECT COUNT(*) FROM user_skill_profiles WHERE (non-default conditions)`.
   - Run `--dry-run` first → counts must match SQL.
   - Run live → rerun `--dry-run` → must show 0 new notes (idempotency).
   - Spot-check 5 random user rows: their `profile.notes` JSONB contains the migrated notes.

**Acceptance**:
- Dry-run count = SQL count for at least one full pass on staging.
- Live rerun dry-run delta = 0.

**Test**: Manual + log assertions. No unit test (one-shot migration; replay would require a snapshot of the original scalar state which we don't keep).

**Failure handling**:
- Profile store exception → log user_id, continue batch, never raise.
- Postgres exception → abort with partial-progress log.

**Stop condition**: `--dry-run` counts match SQL three times in a row.

---

## Commands

```bash
cd agents
uv run python -m scripts.backfill_cortexmem_prefs --dry-run
uv run python -m scripts.backfill_cortexmem_prefs --batch 200
uv run python -m scripts.backfill_cortexmem_prefs --dry-run   # confirm idempotent
```
