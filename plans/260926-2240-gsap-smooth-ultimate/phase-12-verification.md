# Phase 12 — Verification (4 Gates)

**Goal**: All 4 acceptance gates green.

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §9 anti-pattern checklist + §8 visual smoke)
- `ak-react-best-practices` (perf checks)

**Files touched**: 0 LOC. Verification + evidence.

---

## G1 — User flow smoothness

**Measure**: User records expense → views debt → settles in vi + en, no doc. Transitions smooth.

**Verify**:
1. Apply T0.6 + T7.5 (4 untracked files wired)
2. `docker compose up -d`
3. Manual walkthrough (or recorded):
   - Receive invite via Telegram (or use generated code from /t/{tenant}/settings?tab=group)
   - Open `/t/{tenant}/dashboard`, see animated hero balance
   - Add expense → `/finance?tab=expenses` slide-fade → fill `<RecordExpenseForm>` (AmountInput + MemberPicker) → submit
   - Switch to balances tab → see bidirectional bars stagger in
   - Tap member → slide-over slides in from right
   - Confirm expense via Telegram → receive locale-formatted confirmation
   - `/settle 50000 to Long` → receipt + acknowledgement
4. User signs off in PR comment: "Transitions feel smooth, no doc needed"

**Evidence**: PR comment + screenshot/GIF of each transition.

## G2 — New dev ships in 1 day

**Measure**: Onboarding dry-run. New dev (or proxy) reads AGENTS.md and ships a 1-file PR.

**Verify**:
1. Create scratch persona: "you've never seen this codebase, ship /t/{tenant}/guide page in MDX"
2. From cold read of `frontend/AGENTS.md` + this plan + phase-07/settings pattern, expected to:
   - Create `frontend/app/(app)/t/[tenantId]/guide/page.tsx`
   - Use `<PageTransition>` (P1)
   - Use `<StaggerReveal>` for sections
   - Wrap content in i18n
   - Add nav-config entry in `frontend/lib/nav-config.ts`
3. Time: ≤4 hours including reading docs. Code ≤60 LOC, no regressions.
4. PR passes CI.

**Evidence**: PR + dry-run time log.

## G3 — Code health metrics

**Measure**: `jscpd` <5% dup; LOC ↓≥20%; 0 lint errors; bundle size delta ≤+15KB.

**Verify**:
```bash
cd /media/congtuong/D/personal/badminton_management/frontend

# Duplication
npx jscpd app components lib --reporters json --output /tmp/jscpd-final.json
test $(jq -r '.statistics.total.percentage' /tmp/jscpd-final.json) -lt 5

# LOC delta
bash -c 'total=$(wc -l app components/*.tsx 2>/dev/null | tail -1 | awk "{print \$1}"); echo $total'

# Lint
bun run lint

# Bundle
bun run build 2>&1 | grep -E "First Load|chunks" > /tmp/bundle-final.txt
diff /tmp/bundle-baseline.txt /tmp/bundle-final.txt | grep -v "^---" | head -20
```

Expected:
- `dashboard/page.tsx` ≤200 (from 447)
- `finance/page.tsx` ≤60 (from 942 across 4 files)
- `members/page.tsx` ≤100 (from 565 + edit route)
- `settings/page.tsx` ≤80 (from ~400 across 4 files)
- `notifications/page.tsx` ≤100 (from 257 + detail route)
- `app/(app)/layout.tsx` ≤250

**Evidence**: metrics in PR.

## G4 — No regressions + 4 untracked wired

**Measure**: All 4 untracked wired; tests pass; compose boots; `/balance` roundtrip.

**Verify**:
```bash
git status
# Should show 0 untracked files (except .agents/)

cd /media/congtuong/D/personal/badminton_management
docker compose up -d
sleep 30
bun test
cd backend && uv run pytest
cd ../agents && uv run pytest
cd ../mcp && uv run pytest

# Telegram roundtrip
curl -X POST http://localhost:8080/telegram/simulate \
  -H "Content-Type: application/json" \
  -d '{"chat_id": "test-1", "message": "số dư", "locale": "vi"}'
# Expected: returns formatted balance response in vi

curl -X POST http://localhost:8080/telegram/simulate \
  -H "Content-Type: application/json" \
  -d '{"chat_id": "test-1", "message": "balance", "locale": "en"}'
# Expected: returns formatted balance in en
```

**Evidence**: test outputs + curl responses.

---

## Final sign-off checklist

- [ ] All 4 gates green
- [ ] PR opened to `main`
- [ ] Motion demo GIF attached to PR
- [ ] `frontend/AGENTS.md`, `agents/AGENTS.md` updated to post-refactor state
- [ ] Previous plan dir archived: `/plans/260926-2216-ultimate-app-redesign/` → tarball `plans/archive/260926-2216-ultimate-app-redesign.tar.gz`

---

## Done when

All gates pass. PR reviewed. Plan archived. Ready for merge.

Plan complete.
