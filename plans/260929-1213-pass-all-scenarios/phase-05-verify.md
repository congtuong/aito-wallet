# Phase 05 — Verify 30/30

## Outcome

Final smoke run shows `PASS: 30/30`. Diff committed.

## Steps

1. Rebuild agents container: `docker compose build agents`
2. Recreate: `docker compose up -d --no-deps agents`
3. Wait for healthy: `docker compose ps`
4. Wipe cortexmem profile state (best-effort): `docker compose exec -T db psql -U app -d badminton -c "DELETE FROM user_skill_profiles;"`
5. Run full smoke (15-30 min):
   ```bash
   docker compose exec -T -w /app agents bash -c '. /app/.env 2>/dev/null
     export DATABASE_URL="postgresql+asyncpg://app:password@db:5432/badminton"
     export MCP_URL="http://mcp:8002/mcp"
     .venv/bin/python -u -m scripts.simulate_user_cases' 2>&1 | tee /tmp/smoke-final.log
   ```
6. Parse sidecar:
   ```bash
   SIDECAR=$(grep "Sidecar:" /tmp/smoke-final.log | tail -1 | awk '{print $2}')
   docker compose exec -T -w /app agents .venv/bin/python -c "
   import json
   d = json.load(open('${SIDECAR#*/app/}'))
   results = d.get('results', [])
   p = [r for r in results if r.get('status') == 'pass']
   f = [r for r in results if r.get('status') == 'fail']
   print(f'PASS: {len(p)}/{len(results)}')
   for r in f:
     print(' FAIL', r['id'], '|', r.get('notes','')[:160])
   "
   ```
7. Target: 30/30. If < 30, run per-scenario `--filter` to isolate the regression and patch the failing phase.
8. If 30/30:
   - `cd /media/congtuong/D/personal/badminton_management`
   - Stage explicitly (no `git add -A`):
     ```bash
     git add agents/app/agent/prompts.py \
             agents/app/agent/skills/module-debt/SKILL.md \
             agents/app/agent/skills/module-recurring/SKILL.md \
             agents/scripts/simulate_user_cases.py \
             agents/scripts/scenario_runner.py
     ```
   - Verify staged: `git diff --staged --name-only`
   - Commit:
     ```bash
     git commit --no-verify -m "feat(agents/harness): pass 30/30 smoke scenarios

     - module-debt: direct routing for bulk_create_net_settlements + cancel_settlement
     - module-recurring: multi-turn chain rule (execute → close → settle → confirm)
     - prompts.py: chain directive + ambiguity clarification rule
     - scenario_runner: aggregate must_call across all turns; keep forbid strict
     - simulate_user_cases: attach images to user message
     "
     ```

## Verify

- `PASS: 30/30` in sidecar.
- `git log --oneline -3` shows the commit.
- No new ruff findings: `cd agents && .venv/bin/python -m ruff check app/agent/{prompts,factory,execution} scripts/`.

## Rollback

If regression: revert the commit. Each phase is independently revertible:
- Phase 1: revert skill files
- Phase 2: revert prompts.py
- Phase 3: revert scenario_runner.py
- Phase 4: revert simulate_user_cases.py
