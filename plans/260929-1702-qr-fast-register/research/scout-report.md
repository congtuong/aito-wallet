# Scout Report — QR Fast-Register

Scope: register path, ghost member model, share_token gating, QR rendering,
frontend form patterns. Direct file reads (subagent scout returned stub;
manual scout covered the gaps).

## Backend — Reused patterns

| Pattern | File | Notes |
|---|---|---|
| Auth router style | `backend/app/routers/auth.py:58-79` | Annotated[Depends], explicit `AuthResponse` |
| Auto-link ghost | `backend/app/services/members/service.py:159-174` | cross-tenant, sets `user_id` |
| Tenant join + ghost-match | `backend/app/services/tenants/service.py:100-116` | tenant-scoped variant |
| Ghost portal router | `backend/app/routers/ghost.py` | share_token-gated anon endpoints |
| Preview-link (multi-tenant ghost) | `backend/app/routers/ghost.py:195-228` | closest cousin |
| Rate-limit (in-mem sliding) | `backend/app/middleware/ghost_rate_limit.py` | reuse `GhostPortalLimiter` |
| Share-token verify dep | `backend/app/shared/dependencies.py:133-155` | `verify_share_token(tenant_id, share_token)` |
| Schemas style | `backend/app/schemas/auth.py`, `tenant.py` | flat Pydantic v2 BaseModel |
| Phone normalization | `backend/app/utils/phone.py` | `normalize_or_none` returns E.164 or None |
| Test conftest | `backend/tests/conftest.py` | `async_client`, `test_tenant`, `test_user`, `auth_headers` fixtures; in-mem SQLite |

## Backend — Decisions

- New service: `backend/app/services/join/service.py` (mirrors `auth/service.py`)
- New router: `backend/app/routers/join.py` (prefix `/api/join`)
- New schemas: `backend/app/schemas/join.py`
- No DB schema change. Reuses `Tenant.share_token` + `TenantMember` rows.

## Frontend — Reused patterns

| Pattern | File | Notes |
|---|---|---|
| QR rendering | `frontend/components/copilot/BankTransferQrRenderer.tsx:114-127` | `QRCode.toDataURL` from `qrcode` lib |
| Step-state wizard | `frontend/app/(app)/join/page.tsx` | `useState<Step>`, gsap transitions |
| Multi-step form | same | toast.error on fail, gsap fade on success |
| Compact register card | `frontend/components/ghost/QuickSignUpCard.tsx` | reuse form skeleton |
| API client shape | `frontend/lib/api.ts:954-988` | `ghostApi` is closest cousin |
| i18n | `frontend/lib/context/locale-context.tsx` + `i18n/locales/*.json` | `t(key, vars)` |
| Auth context | `frontend/lib/context/auth.tsx` | `useAuth().register()` + new `saveSession()` |

## Frontend — Decisions

- New page: `frontend/app/(app)/join/qr/page.tsx`
- New components: `frontend/components/join/qr/{QrPhoneStep,QrTenantPickerStep,QrPinStep,QrConfirmStep,QrEmailStep}.tsx`
- New settings section: `frontend/components/settings/group/QrCard.tsx`
- Extend: `frontend/lib/api.ts` (`joinApi`), `frontend/lib/context/auth.tsx` (`saveSession`), i18n json files
- Tests: `frontend/components/join/qr/__tests__/*.test.tsx`,
  `frontend/components/settings/group/__tests__/QrCard.test.tsx`

## Risk

- **Settings page may not own the share_token** — `shareTokenApi.get`
  exists; reuse.
- **Register page accepting `?phone=&tid=`** — needs minor edit; if too
  invasive, defer to follow-up.
- **share_token rotation invalidates old QR** — intended behavior,
  documented.

## Verifications

- Backend: `pytest tests/test_join_qr.py -v`
- Frontend: `bun test components/join/qr components/settings/group`
- Lint: `ruff check app/routers/join.py app/services/join/`,
  `bun run lint`
