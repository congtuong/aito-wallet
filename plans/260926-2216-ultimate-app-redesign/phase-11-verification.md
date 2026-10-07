# Phase 11 — Verification (4 Gates)

**Goal**: Confirm all 4 acceptance gates from `plan.md` pass.

**Files touched**: 0. Pure verification.

---

## Tasks

### T11.1 — Gate G1: User flow end-to-end (vi + en)

**Test sequence** (run twice: vi locale, en locale):

1. Open login page → enter invite code → land in ghost dashboard
2. Click "Tạo thành viên" / "Add member" → create 2 members
3. Click "Ghi chi tiêu" / "Record expense" → record court booking with 3-way equal split
4. Land on dashboard → see pending settlement
5. Click QR on pending → settle dialog → mark paid
6. Switch to balances view → see updated state

**Pass criteria**: completes in <3 min per locale. No doc lookup needed.

**Verifier**: user (manual sign-off).

### T11.2 — Gate G2: New dev onboarding dry-run

**Test sequence**:

1. Fresh clone of repo on a clean machine
2. Read `frontend/AGENTS.md` (≤5 min)
3. Run `docker compose up -d`
4. Wait for services ready
5. Open `/guide` route → understand structure
6. Make a 1-file change (e.g., rename a button label in `lib/i18n/locales/en/dashboard.ts`)
7. Run `bun test` and `bun run lint`
8. Open PR

**Pass criteria**: completes in ≤1 working day. No "where do I find X" confusion.

**Verifier**: timeboxed dry-run or self-review against checklist.

### T11.3 — Gate G3: Coverage/duplication metrics

```bash
# LOC delta vs baseline
echo "dashboard:" && wc -l frontend/app/(app)/t/[tenantId]/dashboard/page.tsx  # target ≤220
echo "finance:" && wc -l frontend/app/(app)/t/[tenantId]/finance/page.tsx       # target ≤300
echo "members:" && wc -l frontend/app/(app)/t/[tenantId]/members/page.tsx       # target ≤220
echo "layout:" && wc -l frontend/app/(app)/layout.tsx                            # target ≤250
echo "loop:" && wc -l agents/app/agent/execution/loop.py                          # target ≤250

# Duplication
cd frontend && npx jscpd app components lib --reporters json --output /tmp/jscpd-final.json
diff /tmp/jscpd-baseline.json /tmp/jscpd-final.json

# Lint + tests
cd frontend && bun test && bun run lint
cd backend && uv run pytest
cd agents && uv run pytest
cd mcp && uv run pytest
ruff check .
```

**Pass criteria**:
- All hot files at target LOC
- jscpd report shows ≥15% reduction in dup
- All test suites pass
- All lint passes

### T11.4 — Gate G4: No regressions + 4 untracked files wired

```bash
# Untracked files status
git status
# Expected: 0 untracked files. All committed.

# Stack boots
docker compose up -d
sleep 30
docker compose ps  # all healthy

# Smoke each service
curl localhost:3000  # frontend HTML
curl localhost:8000/health  # backend
curl localhost:8001/health  # agents
curl localhost:8002/health  # mcp

# Agent telegram roundtrip
# (manual: register bot, send /balance, verify response)
```

**Pass criteria**:
- `git status` clean (or only `.agents/` ignored)
- All 5 services healthy in compose
- All health endpoints 200
- Telegram `/balance` returns balance within 5s

### T11.5 — Verification report

Write `plans/260926-2216-ultimate-app-redesign/verification.md`:

```markdown
# Verification — Ultimate App Redesign

**Date:** YYYY-MM-DD
**Branch:** feat/ultimate-redesign

## G1: User flow
- vi: ✅ <3 min
- en: ✅ <3 min

## G2: Onboarding
- Time: X hours
- Friction points: ...

## G3: Metrics
- LOC deltas: ...
- jscpd: X% reduction
- All tests: pass
- Lint: 0 errors

## G4: Stack
- All services: healthy
- Untracked files: 0
- Telegram /balance: works

## Outcome
[G1-G4 all green / X failures to fix]

## Next
[Open PR / Fix and re-verify]
```

---

## Done when

`verification.md` shows all 4 gates green. Plan ready for PR.

---

## Post-plan actions (after G4 green)

1. Update `frontend/AGENTS.md`, `agents/AGENTS.md`, `lib/AGENTS.md` to match post-refactor structure
2. Remove "This is NOT the Next.js you know" warning if obsolete
3. Open PR with summary
4. Run `/ak:journal` for retrospective entry
5. Update CLAUDE.md hot paths if changed
6. Tag release if green
