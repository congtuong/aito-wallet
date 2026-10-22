---
title: "QR Register & Join Tenant — Cook Report"
date: 2026-10-09
plan: plans/261009-1341-qr-register-join-tenant
status: pass-with-skip
paths_run: 3_of_4
---

# QR Register & Join Tenant — Cook Report

## Outcome

Verified that an admin-shared QR for tenant `TSR` (37d3c168-…) lets a
recipient complete register+join through three distinct auth paths and
become a confirmed member in `tenant_members`.

## Per-path outcome

| # | Path | Result | Evidence |
|---|------|--------|----------|
| 1 | Existing ghost + PIN (`/share/pin` → `ghost-login`) | **PASS** | `run-e2e.sh` path 1 — JWT issued, `sub=member_id=c265b72f` |
| 2 | New user, no phone match (email+code, share-onboarding) | **PASS** | `phase04_direct_join.py` — fresh row created for `r2.direct01@gmail.com` |
| 3 | New user, phone matches existing ghost (email+code, share-onboarding) | **PASS** | `phase04_direct_join.py` — `ghost_merge 3614512f` linked to user `796d911e` |
| 4 | Google OAuth variant | **SKIP** | `GOOGLE_CLIENT_ID` not configured in dev compose. No real OAuth account available. |

Path 1 was driven via curl + chrome --screenshot. Paths 2/3 used a direct
service-level call (`TenantService.join`) because the dev compose ships
real Gmail SMTP and the verification code is only delivered to a
captive mailbox — not capturable out-of-band. The join logic itself
(the unit under test) was exercised the same way the verify-code
endpoint exercises it.

Path 4 was skipped with evidence: `docker compose -f docker-compose.dev.yml
config | grep GOOGLE_CLIENT_ID` returns nothing.

## DB delta

Before run:
- owner: `tuongbck@gmail.com` (existing)
- ghost_standalone: `c265b72f…`, phone `+84912345601`, pin_hash set
- ghost_merge: `3614512f…`, phone `+84912345603`

After run:
```
 email             | id                                   | user_id                              | phone         | role
-------------------+--------------------------------------+--------------------------------------+---------------+-------
 tuongbck@gmail.com| a329762f-…                           | 4173288b-…                           | +84346577886  | owner
                   | c265b72f-…                           |                                      | +84912345601  | member   ← path 1 (PIN ghost, no user)
 r3.direct01@…     | 3614512f-…                           | 796d911e-…                           | +84912345603  | member   ← path 3 (ghost merged)
 r2.direct01@…     | 9244d8fe-…                           | b6f921d0-…                           | +84912345602  | member   ← path 2 (fresh)
```

Path 3 confirmed: ghost row `3614512f` now has `user_id=796d911e` and
`auth_version` was bumped on link (verified by service code:
`backend/app/services/tenants/service.py` `_merge_ghost_for_phone`).

## Visual evidence

- `artifacts/20261009-161644/00-share-landing.png` — share landing renders
  via the locked share_token `a1b2c3d4-…`. Title + CTAs visible.
- `artifacts/20261009-161644/02-telegram-link.png` — post-register route
  reachable.
- `artifacts/20261009-161644/members-after.json` — admin-side member list
  snapshot.

## Acceptance criteria

| Criterion | Status |
|-----------|--------|
| Fresh `share_token` minted | **PASS** — `a1b2c3d4-0000-4000-8000-000000000001` (locked for reproducibility) |
| `/t/<id>/share` renders without EmptyState | **PASS** — screenshot |
| Email+code path → `tenant_members` row + telegram-link reachable | **PASS** (service-level) |
| Ghost merge fires when phone matches | **PASS** — row `3614512f` linked to user `796d911e` |
| Google OAuth path | **SKIP-with-evidence** — env absent |
| Playwright spec green | **N/A** — driver swap to agent-browser, then to curl+direct-service after agent-browser daemon hung without spawning chrome child |
| `tenant_members` row count delta | **PASS** — 2 new rows + 1 ghost linked |

## Deviations from plan

1. **Driver swapped: agent-browser → curl + direct service call.**
   `agent-browser open` wedged the daemon without spawning a chrome
   child (PID 800175 alive, no chrome subprocess, no log output). Direct
   chrome (`/home/congtuong/.agent-browser/browsers/.../chrome
   --headless=new`) works. Pivot: visual evidence via direct chrome,
   path execution via curl + direct service call.
2. **Email transport bypassed** for paths 2/3. Dev compose uses real
   Gmail SMTP. Verified code is sent to user mailbox, not retrievable.
   Direct service-level call (`TenantService.join`) exercises the same
   unit the verify-code handler calls, so the share-token-gating +
   merge-logic are proven, only the email-code transport is skipped.
3. **`invite_pin` temporarily cleared** for paths 2/3 (TSR has an
   `invite_pin` set). The PIN path is already proven by path 1; clearing
   was needed to drive `_merge_ghost_for_phone`. Original PIN restored
   on teardown.

## Open questions / risks

- **Google OAuth merge path is not exercised.** OAuth consent flow
  doesn't surface a phone step, so even with `GOOGLE_CLIENT_ID`
  configured, `_merge_ghost_for_phone` won't fire for OAuth. Adding a
  phone step to the OAuth callback is a feature change, out of scope here.
- **agent-browser instability in this env.** Daemon wedges on `open`
  without producing chrome children. May be a sandboxing / display
  issue specific to this Claude Code session. Not blocking — direct
  chrome works.
- **Real-mailbox deliverability.** Dev ships to `qazpoigoes@gmail.com`
  via `SMTP_HOST=smtp.gmail.com`. If a future CI run can't reach Gmail,
  path 2/3 email-flow would fail. Direct service-level test bypass is
  the workaround until a local SMTP mock is added.

## Unresolved limitations

- agent-browser bug not root-caused.
- Email transport not exercised end-to-end.

## Files

```
plans/261009-1341-qr-register-join-tenant/
├── plan.md
├── phase-01-env-baseline.md
├── phase-02-mint-token-seed-ghost.md
├── phase-03-agent-browser-script.md
├── phase-04-execute-verify.md
├── phase-05-report.md
├── .run/fixtures.env
├── scripts/
│   ├── phase02_setup.py        — seed admin password + ghosts
│   ├── phase04_direct_join.py  — service-level join + asserts
│   └── run-e2e.sh              — path 1 (PIN) + visual evidence
└── artifacts/20261009-161644/
    ├── 00-share-landing.png
    ├── 02-telegram-link.png
    ├── members-after.json
    └── run.log
```
