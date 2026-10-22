# Phase 04 — Render layer reads cortexmem only

**Outcome**: `_render_memory_context` in `loop.py` reads only from `profile_store`. No direct fetch of typed scalar columns. The rendered prompt block surfaces three sections: user-set preferences, learned notes, similar past episodes.

**Files**:
- Modified: `agents/app/agent/execution/loop.py` (rewrite `_render_memory_context`)

**Tasks**:

1. **Rewrite `_render_memory_context`**:
   - Three-block structure, ordered by epistemic weight (user-set first, learned second, observed third):
     ```
     ## User-set preferences
     - language: vi
     - qr_compact_mode: false
     - last_used_bank_config_id: <uuid>

     ## Learned notes (active, recency-weighted)
     - <person Alice: appears in 12 expenses as payer> [imp=0.85, last=2w]
     - <category shuttlecock: 18 expenses> [imp=0.7, last=1w]

     ## Similar past (cosine search)
     - 2026-09-15: user asked "settle all debts to Alice" → ran settle_all_debts → success
     ```

2. **Drop the `get_prefs()` import** from `loop.py`. The render path uses `profile_store.get(user_id)` and walks the returned `UserSkillProfile`.

3. **Cap rendered sections** to keep token budget under 600 (per existing `to_compact_prompt()` design):
   - User-set prefs: all (typically 3-6 entries).
   - Learned notes: top 12 by `recency_score = importance * (1 - days_since/90)`.
   - Similar past: top 3 cosine hits.

4. **Update `to_compact_prompt()`** in `cortexmem/profile_store.py`:
   - Replace the "Fast-path scalars" section with "User-set preferences" sourced from `notes(kind="preference")`.
   - Keep workflows, patterns, failures, lessons, counters blocks as-is.

5. **Add unit test** (`tests/test_loop_memory_render.py`):
   - Stub profile_store → returns profile with 6 preference notes + 5 active person notes + 2 lessons.
   - Call `_render_memory_context(agent, "user_intent")`.
   - Assert output contains "User-set preferences", "Learned notes", "Similar past" sections.
   - Assert user-set section contains all 6 prefs.
   - Assert learned section capped at 12.

**Acceptance**:
- `uv run pytest tests/test_loop_memory_render.py -v` → pass.
- `uv run pytest -q --no-cov` → 220+ tests pass (219 prior + new).
- Manual: hit `/health`, send chat request, observe cortexmem read in Postgres logs.

**Failure handling**:
- `profile_store` returns None profile → return empty render block (existing behavior).
- `memory_manager.retrieve` raises → skip "Similar past" section, render first two blocks.
- Note kind filter miss → fall through to default "active notes" view.

**Stop condition**: New test green; full suite green; render output verified via snapshot test.

---

## Commands

```bash
cd agents
ruff check app/
uv run pytest tests/test_loop_memory_render.py -v
uv run pytest -q --no-cov
```
