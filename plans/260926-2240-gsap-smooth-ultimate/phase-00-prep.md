# Phase 0 — Prep + Motion Audit

**Goal**: Establish baseline. Audit all GSAP usages + animation needs.

**Skills invoked**: `ak-frontend-design` → `references/motion-craft.md` (timing/easing contract).

**Files touched**: 0 LOC. Setup + audit.

---

## Tasks

### T0.1 — Create feature branch

```bash
git checkout -b feat/gsap-smooth-ultimate
```

### T0.2 — Run baseline verification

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

All must pass.

### T0.3 — Verify untracked files

```bash
git status
```

For each untracked:
- `agents/app/models/bank_config.py`, `settlement.py`, `transfer.py` — imported?
- `agents/app/telegram_bot/manual_commands.py` — wired into `bot.py` per P9 T9.5 (decision 4)

Document findings. Phase 9 wires or removes.

### T0.4 — Audit GSAP usages (sample 10 representative files)

```bash
grep -rln "gsap\." frontend/components/ frontend/app/ > /tmp/gsap-files.txt
wc -l /tmp/gsap-files.txt   # 245 expected; do NOT audit all
```

Sample 10 representative files only (per validation decision 6):

```bash
grep -c "gsap\." frontend/components/AppSidebar.tsx \
                 frontend/components/QuickActionOverlay.tsx \
                 frontend/components/NotificationPopover.tsx \
                 frontend/components/DebtGraph.tsx \
                 frontend/components/landing/LandingView.tsx \
                 frontend/app/\(app\)/t/\[tenantId\]/dashboard/page.tsx \
                 frontend/app/\(app\)/t/\[tenantId\]/finance/page.tsx \
                 frontend/app/\(app\)/t/\[tenantId\]/members/page.tsx \
                 frontend/app/\(app\)/layout.tsx \
                 frontend/app/\(app\)/notifications/page.tsx
```

For each file, classify each `gsap.fromTo` / `gsap.to` / `gsap.timeline` call:

| Pattern | Action |
|---|---|
| Entrance on first mount | Keep; gate with `useRef` |
| Collapse/expand | Migrate to GSAP width tween via SlideOver primitive (P1) |
| Sequential list reveal | Keep; standardize via StaggerReveal (P1) |
| Modal/dialog entrance | Migrate to SlideOver (P1) |
| Hover/scale | Migrate to GSAP micro-interaction helper (P1) |
| `gsap.context` + dynamic targets | Keep |

Save audit to `/tmp/gsap-audit.json`.

### T0.5 — Establish baseline metrics

```bash
# LOC by hot file
wc -l frontend/app/(app)/t/[tenantId]/dashboard/page.tsx \
      frontend/app/(app)/t/[tenantId]/finance/page.tsx \
      frontend/app/(app)/t/[tenantId]/members/page.tsx \
      frontend/app/(app)/layout.tsx \
      agents/app/agent/execution/loop.py

# Duplication
cd frontend && npx jscpd app components lib --reporters json --output /tmp/jscpd-baseline.json

# Bundle size baseline
cd frontend && bun run build 2>&1 | grep -E "First Load|chunks" > /tmp/bundle-baseline.txt
```

Save to `/tmp/baseline-*.txt`.

### T0.6 — Add `.agents/` to gitignore

```bash
grep -q "^\.agents/$" .gitignore || echo ".agents/" >> .gitignore
```

### T0.7 — Create motion system stub

`frontend/lib/motion/durations.ts`:

```typescript
export const D = { instant: 0, fast: 0.15, base: 0.3, slow: 0.5 } as const;
```

`frontend/lib/motion/easings.ts`:

```typescript
export const E = { out: "power3.out", inOut: "power2.inOut", back: "back.out(1.7)" } as const;
```

Empty stubs. Phase 1 expands.

---

## Verification

- [ ] Branch created
- [ ] All services boot
- [ ] All tests + lint pass
- [ ] GSAP audit complete (`/tmp/gsap-audit.json` populated)
- [ ] Baseline metrics saved
- [ ] `.agents/` gitignored
- [ ] Motion stubs created

## Done when

Phase 1 can start with full context of existing GSAP usage.
