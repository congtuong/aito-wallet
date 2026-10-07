# Phase 0 — Prep & Housekeeping

**Goal**: Establish baseline. Verify pre-conditions before any UI work.

**Files touched**: 0 LOC change. Setup only.

---

## Tasks

### T0.1 — Create feature branch

```bash
git checkout -b feat/ultimate-redesign
```

### T0.2 — Run baseline verification

Confirm starting state is green:

```bash
cd /media/congtuong/D/personal/badminton_management
docker compose up -d db backend frontend agents mcp nginx
sleep 30
cd frontend && bun test && bun run lint
cd ../backend && uv run pytest
cd ../agents && uv run pytest
cd ../mcp && uv run pytest
cd .. && ruff check
```

All must pass. If any fail, fix before starting Phase 1.

### T0.3 — Verify untracked files

```bash
git status
```

Expected untracked:
- `.agents/` (skill output dir)
- `agents/app/models/bank_config.py`
- `agents/app/models/settlement.py`
- `agents/app/models/transfer.py`
- `agents/app/telegram_bot/manual_commands.py`

For each, determine status:
- Is it imported anywhere? `grep -r "from app.models.bank_config" agents/`
- Is `manual_commands` registered in `bot.py`?
- Are models wired into `app/models/__init__.py`?

Document findings. Phase 7 wires or removes.

### T0.4 — Establish baseline metrics

```bash
# LOC by hot file
wc -l frontend/app/(app)/t/[tenantId]/dashboard/page.tsx \
      frontend/app/(app)/t/[tenantId]/finance/page.tsx \
      frontend/app/(app)/t/[tenantId]/members/page.tsx \
      frontend/app/(app)/layout.tsx \
      agents/app/agent/execution/loop.py

# Duplication baseline
cd frontend && npx jscpd app components lib --reporters json --output /tmp/jscpd-baseline.json

# Test count
cd frontend && bun test 2>&1 | tail -3
cd backend && uv run pytest --co -q 2>&1 | tail -3
cd agents && uv run pytest --co -q 2>&1 | tail -3
```

Save all outputs to `/tmp/baseline-*.txt` for G3 comparison.

### T0.5 — Add `.agents/` to gitignore (if not present)

```bash
grep -q "^\.agents/$" .gitignore || echo ".agents/" >> .gitignore
```

### T0.6 — Create design tokens stub

Create `frontend/lib/design-tokens.ts` (currently absent):

```typescript
// frontend/lib/design-tokens.ts
// Density + typography tokens. Phase 1 expands.
export const tokens = {
  font: {
    base: "13px",       // was 14
    tabular: true,
  },
  radius: {
    sm: "4px",
    md: "6px",          // was 0.75rem (12px)
    lg: "10px",         // was 1rem (16px)
    xl: "14px",
  },
  shadow: {
    none: "none",       // most cards: use border instead
  },
} as const;
```

Empty stub. Phase 1 expands with full token set.

---

## Verification

- [ ] Branch created
- [ ] All 4 services boot via docker compose
- [ ] All test suites pass (frontend, backend, agents, mcp)
- [ ] Lint clean
- [ ] Untracked file status documented
- [ ] Baseline metrics saved
- [ ] `.agents/` gitignored
- [ ] `lib/design-tokens.ts` stub created

## Done when

Phase 0 complete. Phase 1 can start.
