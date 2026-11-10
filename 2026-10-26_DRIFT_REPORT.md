## backend/EGM.md

- "Every domain row carries a `tenant_id`" is not true of the codebase: `users` (`models/user.py`), `user_api_keys` (`models/agents.py`), `password_reset_tokens` (`models/password_reset_token.py`) and `telegram_link_tokens` (`models/tenant_telegram_group.py`) have no `tenant_id` column.
- "Redis — the JWT refresh-token denylist, the rate-limit windows, the lockout counter and the debt-summary cache": the registration send/resend rate-limit windows are *process-local* (`courtpay/middleware/register_rate_limit.py` keeps them in an in-process dict); Redis only backs the join limiter, the ghost lockout counter and the debt-summary cache.
- "the optional stdout log of verification codes in dev": the code is emitted with `logger.info` in `services/auth/cleanup.py` (standard logging → stderr), not printed to stdout.
- "`run_tests.py` … prints its output, and exits with the subprocess's return code": the script prints stdout always but prints stderr only when the return code is non-zero, and it calls `sys.exit(result.returncode)` only on failure (success exits 0 implicitly).

## backend/courtpay/EGM.md

- The router enumeration ("auth, webhooks, payments, tenants, member archive, members, cash-outs, bank configs, transfers, settlements, notifications, activity, notes, recurring, reports, agents, events and the iCal feed") omits a second mounted router: `main.py:62` mounts `bank_configs.bank_list_router`, which serves `GET /api/bank-list`.

## backend/courtpay/auth/EGM.md

- `verify_token(token, expected_type: str | None = None)` is wrong on both counts: the real signature is `verify_token(token: str, expected_type: str = "access")` (`auth/jwt.py:136`), so the type claim is *always* checked and `expected_type=None` would make every token fail.
- `ghost_member_id_from_token(payload: dict) -> uuid.UUID | None` takes a decoded payload in the contract, but the real function takes the raw token string: `ghost_member_id_from_token(token: str | None)` (`auth/jwt.py:148`).
- `revoke_refresh_token(token: str)` — the parameter is named `refresh_token` (`auth/jwt.py:110`).

## backend/courtpay/middleware/EGM.md

- The Overview scopes the limiter to "the registration surface" and the Side Effects say "The registration route calls these helpers synchronously", but `check_resend_code` is also called by the member PIN-code endpoint (`services/members/members.py:272-274`), which is not part of the registration surface.

## backend/courtpay/models/EGM.md

- "The models package … re-exports only `Base` and `BaseMixin`" holds, but the module/table table omits a second table declared by a listed module: `models/settlement.py` also defines the association table `settlement_batch_transfers` (`models/settlement.py:14`), which is absent from the table list.
- The invariant "`Transfer.paid_amount` never exceeds `Transfer.amount`" is not enforced anywhere: there is no DB constraint, and `TransferUpdatesMixin._apply_transfer_amount` (`services/transfers/updates.py:103-112`) lowers `transfer.amount` while leaving `paid_amount` untouched for a `partially_paid` transfer, so a 50 000-paid / 100 000-amount transfer can be edited down to 100 and end up with `paid_amount > amount` (and a negative `remaining_amount`).

## backend/courtpay/routers/EGM.md

- "The registration flow never discloses account existence" contradicts the code: `VerificationCodesMixin.verify_code` calls `_assert_claimable(existing)` *before* any code check (`services/auth/verification_codes.py:229-230`), and that helper raises `EmailAlreadyRegisteredError` purely because `existing.email_verified_at is not None` (`:335-336`). Any request naming a verified account's address gets the `email_taken` discriminator without presenting any code.
- "Logs the plaintext verification code to stdout when `EMAIL_LOG_CODES` is enabled" — the code is logged through `logger.info` (`services/auth/cleanup.py`), not to stdout.

## backend/courtpay/schemas/EGM.md

- "`CashOutLineItemCreate` — with `validate_participants` (a line item's participants must be a non-empty subset of the cash-out's participants)" — the validator only enforces non-empty and no-duplicates (`schemas/cash_out.py:18-27`); there is no cash-out-level participant set to be a subset of.
- "`CashOutCreate` rejects a draft whose line-item participants are not a subset of the cash-out's participants" — `CashOutCreate` has no participant field at all (only `paid_by`, `title`, `category`, `discount_amount`, `line_items`, `notes`; `schemas/cash_out.py:55-70`) and its `validate_line_items` only requires at least one line item (`:63-70`).

## backend/courtpay/services/EGM.md

- "Domain packages do not import each other's internals. Where one domain needs another, it goes through a *port* module … `cash_outs/port.py`, `settlements/port.py`, `transfers/port.py`" is violated broadly: `services/members/balance.py` is imported directly by `cash_outs/lifecycle.py`, `cash_outs/updates.py`, `payments/payment_webhooks.py`, `payments/reviews.py`, `settlements/batches.py`, `settlements/net_settlement.py`, `transfers/service.py` and `transfers/recalculate.py`; `settlements/net_settlement.py` imports `debt_calculation.service.DebtCalculationService` directly; `bank_configs/{routes,service}.py` import `payments.bankqr.BANK_LIST`; `cash_outs/transfers.py` and `settlements/bank.py` import `payments.bankqr.build_bank_qr_payload`; `events/conversion.py` imports `cash_outs.service.CashOutService` directly, bypassing `cash_outs/port.py`; `members/members.py` imports `auth.pin_code` / `auth.pin_reset`; `tenants/{service,routes}.py` import `auth.errors.PinRequiredError`; `auth/{service,verification_service,verification_oauth}.py` import `tenants.service.TenantService`; and `recurring/service.py` imports `cash_outs.{custom_split,equal_split,percentage_split,split_normalization}` directly.
- "The audit taxonomy is centralised here. Callers go through `write_activity`" — `write_activity` is called from exactly one place (`services/events/ical_routes.py:87`); the `_EVENT_ENTITY` entries `pin.changed` and `pin.reset` are never emitted. PIN changes are written by `services/auth/pin_reset.py` straight to `courtpay.shared.activity.log_activity` with the actions `"pin_set"` / `"pin_reset"` (`:66`, `:116-120`), i.e. outside the dot-notation taxonomy the contract declares.

## backend/courtpay/services/agents/EGM.md

- `get_session(...)` and `update_session(...)` cannot work as documented: both call `self.repo.get(session_id)` (`services/agents/service.py:52`, `:58`), but `SQLAlchemyRepository` (`shared/repository.py:25-63`) exposes only `get_by_id`, `get_all`, `create`, `update`, `delete`, `get_paginated` — there is no `get`. Both paths raise `AttributeError` (HTTP 500) instead of returning the session described in the contract.

## backend/courtpay/services/auth/EGM.md

- "`EmailAlreadyRegisteredError` is raised only once the caller has actually exhausted a code the service issued — the attacker must already hold one" is false: `_assert_claimable` raises it from the user row alone (`services/auth/verification_codes.py:335-336`), before the submitted code is ever compared.
- `CodeRateLimitedError` and `EmailNotVerifiedError` are listed as members of the error taxonomy (HTTP 429 `rate_limited`, HTTP 403 `email_not_verified`), but neither class is raised or imported anywhere outside `services/auth/errors.py` — the rate limit is enforced by the HTTP layer (`routers/registration.py`, `courtpay/dependencies.py`), so the contract describes two dead error classes.
- `verify_member_auth_version(payload, member)` — the real signature is `verify_member_auth_version(payload: dict, db: AsyncSession)` (`services/auth/ghost_login.py:150`); it re-reads the member row from the session, it does not take a member object.
- `GoogleOAuthClient.is_configured()` is a **property**, not a method: `@property def is_configured(self) -> bool` (`services/auth/oauth_client.py:53-55`); the router uses it without parentheses.

## backend/courtpay/services/bank_configs/EGM.md

- Side Effects: "Database reads and writes on `bank_configs` through `SQLAlchemyRepository`" — the repository is instantiated (`services/bank_configs/service.py:23`) but never used; every read is a raw `select()` and every write is `session.add` / `session.delete` + `flush` (`:26-27`, `:32-38`, `:64-66`, `:83-84`, `:107-108`).
- "The service raises `ValueError` for an invalid BIN **or a conflict**" — no conflict detection exists in the service; only the invalid-BIN `ValueError` (`:115`) and the missing-row `LookupError` (`:38`) are raised.

## backend/courtpay/services/cache/EGM.md

- "`expire` is expressed in seconds and is optional; without it the entry does not expire." `InMemoryCacheService.set` ignores `expire` altogether, so an in-memory entry written **with** an expiry never expires either — the two implementations disagree on the parameter.

## backend/courtpay/services/cash_outs/EGM.md

- "A cash-out can be edited or deleted only while it is open" — editing is allowed while `status in {"open", "closed"}` (`services/cash_outs/updates.py:19-20`, "Cannot edit cash out that is not open or closed"); only deletion is restricted to `open` (`services/cash_outs/lifecycle.py:241-246`).

## backend/courtpay/services/debt_calculation/EGM.md

- No drift detected.

## backend/courtpay/services/events/EGM.md

- `cast_vote(db, event_id, member_id, vote_kind, ...)` — the real signature is keyword-only and takes the member row, not the id: `cast_vote(db, *, event_id, voter_member: TenantMember, vote_kind="yes")` (`services/events/votes.py:17-23`). Same for `retract_vote(db, event_id, member_id, ...)` → `retract_vote(db, *, event_id, voter_member: TenantMember)` (`:68-73`).
- "Only the host or an admin may create, update, delete or convert an event" — creation is open to any verified tenant member (`services/events/routes.py` uses `get_verified_tenant_member`); only update/delete go through `_ensure_host_or_admin`, and conversion is host **or** owner/admin/tenant_admin (`services/events/conversion.py:_ensure_may_convert`).

## backend/courtpay/services/members/EGM.md

- "Writes an `activity_logs` row for `pin.changed` and `pin.reset` through `../activity_log.py`" — the PIN-change path writes directly through `courtpay.shared.activity.log_activity` with the actions `"pin_set"` / `"pin_reset"` (`services/auth/pin_reset.py:66`, `:116-120`); `services/activity_log.write_activity` is never used, so neither `pin.changed` nor `pin.reset` is emitted.
- `_pin_matches(candidate, member) -> bool` — the real signature is `_pin_matches(pin_hash: str | None, candidate: str | None) -> bool` (`services/members/members.py:231`).

## backend/courtpay/services/notifications/EGM.md

- "`process_notification_outbox(...)` — ARQ cron entry point; drains up to 100 pending rows **in parallel**" — the rows are drained **sequentially** in a `for` loop with a per-row `await session.commit()` (`services/notifications/worker.py:79-81`); only the channels *within* one notification are dispatched in parallel via `asyncio.gather` (`:96`).

## backend/courtpay/services/payments/EGM.md

- `process_webhook(db, provider, payload, user_id, ...)` — the mixin method takes no `db` and orders the arguments differently: `process_webhook(self, user_id, provider, payload, auth_header=None)` (`services/payments/payment_webhooks.py:162-168`).

## backend/courtpay/services/recurring/EGM.md

- "A percentage split must also cover exactly the selected participants and **total 100%**" — `_validate_percentage_split` only checks that the percentage keys equal the participant set (`services/recurring/service.py:99-105`); the 100 % total is never checked here, so a template with 30 %/30 % is accepted at creation and only fails later inside the cash-out's `PercentageSplit`.

## backend/courtpay/services/reporting/EGM.md

- Side Effects: "Read-only database queries over `transfers`, `cash_outs`, `payments` and `activity_logs`" — there is no `payments` table (it was merged into `transfers` in migration `005`), and the reporting service queries only `Transfer` and `CashOut` (`services/reporting/service.py:49-77`, `:137-152`); `activity_logs` is read by the separate activity router, not by this service.

## backend/courtpay/services/settlements/EGM.md

- `_open_transfers` is listed only under `batches.py`, but a second, different `_open_transfers` helper is defined in `fifo.py` as well; the contract names one of two same-named symbols.

## backend/courtpay/services/tenants/EGM.md

- "Rotates the tenant's `share_token` when a new one is minted, and writes an `activity_logs` row for `share_token.rotated`" — the tenants package does neither. `TenantService.create` only forwards a caller-supplied `share_token` (`services/tenants/service.py:111`, `:133`) and never mints or rotates one; the rotation and the `share_token.rotated` audit row live in the events package (`services/events/ical_feed.py`, `services/events/ical_routes.py:87`).
- `JoinRateLimiter.check_and_increment(key) -> bool` — the real signature returns a tuple and keys on the user id: `check_and_increment(self, user_id: uuid.UUID) -> tuple[bool, int]` (`services/tenants/rate_limit.py:13-16`); `reset(key)` is likewise `reset(self, user_id)` (`:32`).

## backend/courtpay/services/transfers/EGM.md

- No drift detected.

## backend/courtpay/shared/EGM.md

- `resolve_service_member(request, tenant_id, ...)` — the real signature is `resolve_service_member(request: Request, db: AsyncSession, tenant_id: uuid.UUID)` (`shared/service_auth.py:108-112`); the `db` parameter is missing from the contract and `tenant_id` is the third argument, not the second.
- "Database reads and writes through `SQLAlchemyRepository`" is not how the auth dependencies work — `shared/dependencies.py` resolves members/users with direct `select()` statements rather than the repository.

## backend/courtpay/tasks/EGM.md

- `run_recurring_task(...)` takes no arguments: `async def run_recurring_task():` (`tasks/recurring_runner.py:27`).

## backend/courtpay/utils/EGM.md

- `is_valid_e164(value)` — "True when `value` is already in canonical E.164 form" — the implementation only asks libphonenumber whether the number is *valid* (`utils/phone.py:53-60`, `phonenumbers.parse(value, None)` + `is_valid_number`); an internationally-formatted but non-E.164 string such as `"0044 7911 123456"` is accepted.

## backend/e2e/EGM.md

- "the `live_stack_is_up` fixture asserts `GET /health` answers `200` with `{"status":"ok"}`" — the fixture only asserts `response.status_code == 200`; the response body is never inspected (`e2e/conftest.py:52-60`).

## backend/migrations/EGM.md

- "The current head reaches revision `038_add_user_email_verification`" — no such revision exists. The head is `038_unique_member_phone` (`migrations/versions/038_unique_member_phone.py:27`), and the email-verification revision is `036_user_email_verification`.
- "Revision numbering is sequential and the chain is linear" — the chain is neither: `014`, `016`, `022` and `030` are merge revisions with tuple `down_revision`s, and `020` branches off `029` (`migrations/versions/EGM.md` in the sibling directory says the same).
- "Revisions that add a column or an index must therefore ask the database what is already there" is not upheld by the code: `025`, `027`, `013`, `015`, `018`, `019`, `020`, `021`, `033`, `034`, `036`, `037` and `038` add columns/indexes with unguarded `op.add_column` / `op.create_index` calls (e.g. `027_add_transfer_paid_amount.py`, `025_add_pin_to_tenant_members.py`, `021_member_search_indexes.py:35,43,62`), so a re-run against a partially-migrated schema fails.

## backend/migrations/versions/EGM.md

- "`005` — Merge the payments into the transfers: add `transfers.paid_amount` and `transfers.verified_by`" — `005` adds `transfers.source` and `transfers.verified_by` only (`005_merge_payments_into_transfers.py:53-57`); `transfers.paid_amount` is added by `027`, which the same list already describes.
- "`030` — Create the `user_skill_profiles` table and add the profile columns to `agent_sessions`" — `030` *drops and recreates* an already-existing `user_skill_profiles` table (refusing to run if it holds rows, `030_agent_profile_cols.py:88-99`) and adds `agent_sessions.external_session_key` — which `014` already added — not any "profile column" (`030_agent_profile_cols.py:153-165`). No ORM model for `user_skill_profiles` exists in `courtpay/models/`.
- "`038` — Add the unique constraint on `(tenant_id, phone)` for members" — it creates a *partial unique index* (`uq_tenant_members_tenant_phone`) with `postgresql_where=archived_at IS NULL AND phone IS NOT NULL` (`038_unique_member_phone.py:70-76`), so archived rows and NULL phones are exempt; there is no table-level constraint.
- "Data migrations must be idempotent … `011` and `021` both guard their steps explicitly" — `021` guards only the trigram index (`CREATE INDEX IF NOT EXISTS`, `021_member_search_indexes.py:57`); its other three `op.create_index` calls (`:35`, `:43`, `:62`) are unguarded and raise on a re-run.

## backend/scripts/EGM.md

- "`seed()` — create or fetch the demo tenant, its default `BankConfig`, a ghost `TenantMember` **with a PIN**, and a pending `Transfer` of 50,000 VND" — the seeded member is created with no PIN at all (`scripts/seed_ghost_test.py:45-52` sets only `tenant_id`, `name`, `phone`, `balance`, `role`); it also has no `pin_hash`, and its phone `"0911111111"` is not E.164 so the `PhoneNormalizedMixin` stores it as `NULL`. The seeded `Transfer` is additionally a self-transfer (`from_member_id == to_member_id == member_id`, `:66-75`).
- "The seed writes a ghost member's PIN hash — the plaintext PIN is chosen by the script for the local demo tenant only" — no PIN hash is ever written by the script.
- "The scripts add the backend directory to `sys.path`" — only `setup_db.py` does (`scripts/setup_db.py:7-8`); `seed_ghost_test.py` imports `courtpay.models…` directly with no `sys.path` manipulation, so it only works when the CWD is `backend/`.

## frontend/components/EGM.md

- `DebtGraph` inlines a currency format (`new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' })`, `DebtGraph.tsx:84`), which contradicts this contract's own invariant that "a component in this directory must not inline a currency format". The shared `formatVnd` exists and is used elsewhere in the tree.
- The invariant "The sidebar's collapse is a Tailwind width transition, not a GSAP tween" is not implemented: `AppSidebar.tsx:81-86` applies only `w-20` / `w-72` to the `<aside>` — the `transition-[width]` utility the code comment claims (`AppSidebar.tsx:53-54`) is absent from the class list, so the collapse snaps instead of transitioning.

## frontend/components/activity/EGM.md

- No drift detected.

## frontend/components/activity/api/EGM.md

- No drift detected.

## frontend/components/auth/EGM.md

- No drift detected.

## frontend/components/bank-configs/EGM.md

- No drift detected.

## frontend/components/bank-configs/types/EGM.md

- The invariant "The bank code carried by a `BankOption` is the value persisted on the user bank account and submitted with a transfer" is not grounded: the user bank account persists `bank_bin` (`settings/api/user-bank-account.ts`, `UserBankAccountUpdate.bank_bin`), which is populated from `BankOption.bin` (`settings/profile/BankConfigForm.tsx:135`, `:94`), and `BankOption.code` is not read anywhere in the frontend. The field named in the contract is the one field that is never persisted or submitted.
- The interface description of `BankOption` ("identifier, display name, and the bank code") omits two fields the type declares and the code depends on: `bin` (the actual bank key — matched by `BankSelector` and persisted as `bank_bin`) and `shortName` (rendered in the selector dropdown and in the masked bank summary).

## frontend/components/cash-out/EGM.md

- No drift detected.

## frontend/components/cash-out/context/EGM.md

- The side effect "Performs network calls: … `/api/auth/register`" is ungrounded. `register()` (`context/auth.tsx`) calls only `authApi.sendCode(...)`, i.e. `POST /api/auth/register/send-code` (`lib/api/auth.ts:8`), and returns a placeholder response with empty `access_token` / `refresh_token` / `user_id`; no `/api/auth/register` request is ever issued (`lib/api/auth.ts` exposes only `register/send-code`, `register/verify-code`, `register/resend-code`).
- The invariant "`logout` is idempotent and clears both tokens plus the persisted user" describes a persisted user that does not exist: the user is only ever React state (`useState<UserResponse | null>`); `logout()` removes the two token keys from `localStorage` and nulls the state. There is no user record in storage to clear.

## frontend/components/cash-out/helpers/EGM.md

- No drift detected.

## frontend/components/cash-out/parts/EGM.md

- No drift detected.

## frontend/components/cash-out/types/EGM.md

- No drift detected.

## frontend/components/cash-out/ui/EGM.md

- No drift detected.

## frontend/components/cash-out/ui/card/EGM.md

- The overview's architectural claim "the members feature ships its own [card primitive] and other features import from whichever tree they live in" is false: `frontend/components/members/ui/` contains only `badge`, `button`, `empty-state`, `member-action-dialog`, `side-panel`, `table`, `tabs` — there is no members card primitive. The cash-out card is the only card in the tree.

## frontend/components/cash-out/ui/sheet/EGM.md

- `SheetPortal` and `SheetOverlay` are listed as interface members but are not exported: `sheet.tsx` exports only `Sheet, SheetTrigger, SheetClose, SheetContent, SheetHeader, SheetFooter, SheetTitle, SheetDescription`, so `index.ts`'s `export * from './sheet'` does not expose them either. Both are private helpers of `SheetContent`.

## frontend/components/copilot/EGM.md

- The side effect "`BankTransferQrRenderer` issues the follow-up transfer API call when the user confirms the QR … and navigates on some actions" is wrong on two counts: the follow-up calls go to `paymentApi.requestReview / approvePayment / rejectPayment` (`BankTransferQrRenderer.tsx:129-142`), i.e. the payment API, not a transfer API; and the renderer never navigates — it only reads route params via `useParams()` and contains no `router.push`/`replace`. The clipboard copy also targets `transfer_content`, not the QR payload.
- The invariant "The debug panel is rendered only when `isDevEnv()` is true, so it can never ship to production" is not enforced by the component: `showDebugInfo` is a prop that defaults to `isDevEnv()` but can be passed `true` explicitly (`BaseToolRenderer.tsx:30`, `:57`), so the guarantee is a convention, not a constraint.

## frontend/components/copilot/helpers/EGM.md

- No drift detected.

## frontend/components/copilot/parts/EGM.md

- The invariant "`extractQrData` is only valid after `isQrResponse` returned true; it throws or returns `null` on a non-QR payload" is not implemented: `extractQrData` (`parts/bank-transfer-qr-payload.ts:62-68`) performs no validation, never throws, and returns `raw as BankTransferQRResponse` for *any* object — a non-QR payload is silently cast, not rejected or nulled.
- The invariant "`extractInitialQrResponse` returns the first QR response only — later responses in the same tool result are ignored, so the renderer always shows the initial QR" does not match the code: `extractInitialQrResponse` (`:73-75`) tests the whole value with `isQrResponse` and returns that single payload or `null`. It never scans a result for the first QR response among several.

## frontend/components/dashboard/EGM.md

- The side effect "The cards animate their entrance with GSAP and revert the timeline on unmount" is true only for `ActionQueue` (the sole `gsap` user under `dashboard/`, via `whenMotionAllowed`). `MyPositionCard`, `ThisMonthStats`, `QuickActionsCard` and `DashboardCharts` contain no animation code at all — they rely on CSS classes such as `animate-table` / `animate-page-in`.

## frontend/components/dashboard/parts/EGM.md

- No drift detected.

## frontend/components/dashboard/types/EGM.md

- No drift detected.

## frontend/components/events/EGM.md

- The interface entry "`EventModal` — the create / edit event dialog; `EventModalMode` selects between the two" misstates the discriminator: `EventModalMode = "create" | "view"` (`events/EventModal.tsx:39`). Editing is not a mode — it is a separate `editing` prop, and the view mode is read-only unless that prop is supplied (`event-modal-actions.ts:60`, `EventModal.tsx:203`).

## frontend/components/events/api/EGM.md

- The invariant "Mutating methods (`create`, update, delete, closeVoting, vote, unvote, convert) target a specific event id within the tenant path" does not hold for `create`: it POSTs to the collection endpoint `/api/tenants/{tenantId}/events` with no event id (`events/api/event.ts:23-28`).

## frontend/components/events/hooks/EGM.md

- The invariant "The default `delayMs` (260) matches the `SidePanel` exit animation length" is numerically wrong: `SidePanel` exits with a 0.2 s tween and unmounts after a 220 ms timer (`members/ui/side-panel/side-panel.tsx:100-118`), so 260 ms matches nothing. (The hook's own default is indeed 260 ms — `hooks/use-delayed-unmount.ts:13`.)

## frontend/components/events/parts/EGM.md

- The invariant "The action helpers are dependency-injected through `EventModalActionDeps` and produce their user-facing strings through `EventTranslator`" is violated by the same helpers: `event-modal-actions.ts:42,46` set the user-facing errors `"Invalid start time"` and `"Invalid end time"` as hard-coded English literals instead of going through `deps.t`.

## frontend/components/events/types/EGM.md

- No drift detected.

## frontend/components/events/ui/EGM.md

- No drift detected.

## frontend/components/events/ui/textarea/EGM.md

- No drift detected.

## frontend/components/finance/EGM.md

- "`FinanceTabs` — the tab bar; exports the `FinanceTab` union" and the invariant "The tab bar is driven by the `FinanceTab` union; a new tab must be added to the union and to the tab bar together" both describe a discriminated union of tab ids. `FinanceTab` is an interface `{ value: string; label: string }` (`finance/FinanceTabs.tsx:5-8`) — `value` is an unconstrained `string`, so there is no union to extend and no compile-time link between the tab bar and its tabs.
- The invariant "Every status label and tone in the hub comes from the shared finance status helper — a per-tab mapping would let the same status render differently in two tabs" is contradicted inside the same feature: `FinanceTabViews.tsx:91` defines a feature-local `getTransferStatusColor(status)` mapping (exported at `:604`) that is used for transfer rows, and `finance/parts/RecurringTabItemCard.tsx:52-55` maps the recurring status to its own tone classes. The per-tab mapping the invariant forbids is exactly what ships.

## frontend/components/finance/helpers/EGM.md

- Every helper signature in the contract has its arguments reversed. The contract documents `statusLabel(kind, raw)`, `statusTone(kind, raw)`, `statusPresentation(kind, raw)`; the implementation is `statusLabel(raw, kind)`, `statusTone(raw, kind)`, `statusPresentation(raw, kind)` (`helpers/finance-status.ts:120,129,134`), and every call site uses the raw status first (`finance/FinanceTabViews.tsx:185,220,279`; `finance/parts/SettleBatchList.tsx:104,139`). Following the contract would pass the kind as the status.
- The invariant "The helper is pure and never calls the translator itself: the caller passes a `t` function so the label stays translatable at the call site" describes a `t` parameter that does not exist. `statusLabel` takes only `(raw, kind)` and returns hard-coded English strings from module-level tables (`CASH_OUT_LABELS.open = "Open"`, `ACTIVITY_LABELS.CREATE_CASH_OUT = "Created expense"`, …). The labels are not translated at the call site; the file comment at `finance-status.ts:5-6` promises a translator the code never accepts.
- The invariant "Activity entity labels are derived from the raw enum names the backend emits for `CREATE_CASH_OUT`-style action enums" conflates two tables: `activityEntityLabel` maps *entity types* (`cash_out`, `payment`, `transfer`, `settlement`, `member`, `tenant`), while the `CREATE_CASH_OUT`-style *action* enums live in the separate `ACTIVITY_LABELS` table used by `statusLabel(raw, "activity")`.

## frontend/components/finance/hooks/EGM.md

- No drift detected.

## frontend/components/finance/parts/EGM.md

- The invariant "Status labels and tones come from the shared finance status helper, not from a per-card mapping — every finance surface renders a status identically" is violated by `RecurringTabItemCard.tsx:52-55,83-84`, which maps the recurring status to its own tone classes and its own translation keys (`recurring.status.active` / `recurring.status.paused`) instead of the shared helper. (`SettleBatchList.tsx:104,139` does use the shared helper, so the two render paths diverge.)
- The invariant "The activity views are two renderings of the same filtered list: the 'all' view and the 'selected filter' view must apply the same filter semantics" describes two renderings of one list. `ActivityAllView` renders count tiles plus the filter bar (`ActivityCountTiles`, `ActivityFilterBar` — `finance/parts/ActivityAllView.tsx:47-53`); `ActivitySelectedView` renders the four ledger views filtered by `active` (`finance/parts/ActivitySelectedView.tsx:31-35`). One is a count summary, the other a filtered ledger.

## frontend/components/finance/types/EGM.md

- No drift detected.

## frontend/components/finance/ui/EGM.md

- No drift detected.

## frontend/components/finance/ui/dialog/EGM.md

- The invariant "All slot components are presentational and forward refs and native props" is false for two of the seven slots: `DialogHeader` and `DialogFooter` are plain function components (`finance/ui/dialog/dialog.tsx`, `const DialogHeader = ({ className, ...props }) => …`), while only `DialogTitle` and `DialogDescription` use `React.forwardRef`.
- The side effect "The open dialog … marks the rest of the document `aria-hidden`" is not implemented: `dialog.tsx` contains no `aria-hidden` handling anywhere (the modal only sets `role="dialog"` and `aria-modal="true"` on the panel). Focus trapping and focus restoration are implemented.

## frontend/components/finance/ui/pagination-controls/EGM.md

- No drift detected.

## frontend/components/forms/EGM.md

- The invariant "`MemberPicker` works with `MemberOption` values — the member id and the display name — and reports the selected id through `onChange`" misstates the component's API. `MemberPicker` has no `onChange`; its props are `members`, `selected: Set<string>`, `onToggle(id: string)`, `cols` (`forms/MemberPicker.tsx:12-17`). Selection is a `Set` of ids toggled through `onToggle`, not a single id reported upward.
- "`SplitEditor` — the equal / custom / percentage split editor" names modes that do not exist. `SplitMode` is `"equal" | "exact" | "percent" | "shares"` (`forms/SplitEditor.tsx:16`); there is no `custom` and no `percentage` mode, and `shares` is undocumented in the contract.
- The invariant "`SplitEditor` edits the split values of one line item and never mutates the item it is given; it emits a new object" describes a line-item-level editor. `SplitEditor` receives no line item at all — it takes `(members, mode, splits, amount, onChange)` and emits a new *splits record* (`forms/SplitEditor.tsx:18-22`, `:50`).
- The invariant "Numeric fields go through the numeric-input helpers, so the stored value can never contain a non-digit character" does not hold for the feature's own amount field: `AmountInput` (`forms/AmountInput.tsx`) never imports `forms/helpers/numeric-input`; it uses a native `type="number"` input and `Math.floor(Number(raw))`. The shared helpers are used only by ad-hoc call sites (`cash-out/parts/CashOutBasicInfoCard.tsx:120`, `forms/parts/LineItemHeaderFields.tsx:76,101,129`, `transactions/parts/TransactionFormFields.tsx:129`).
- The invariant "The primitives are fully controlled and hold no state beyond the transient input buffer the amount field needs" presumes a transient buffer in the amount field; `AmountInput` holds no state at all (fully controlled, no buffer).

## frontend/components/forms/helpers/EGM.md

- No drift detected.

## frontend/components/forms/parts/EGM.md

- No drift detected.

## frontend/components/landing/EGM.md

- The invariant "The page's scroll choreography lives in `landing-animations.ts`; the section components never start an independent global timeline — they expose their refs and let the controller drive them" is contradicted by the page: `LandingView.tsx` contains its own ~1500-line inline GSAP choreography (`:145` onward) and never imports `landing-animations`. `runLandingAnimations` and `createHeroParallaxHandler` are exported from `landing-animations.ts` but referenced nowhere in the repository, so the documented controller is dead code and the "single source of choreography" does not exist.
- The invariant "Every animation is skipped when the reader asked for reduced motion" is only partly honoured, and not in the module the contract points at: `landing-animations.ts` contains no `prefers-reduced-motion` check at all, while `LandingView.tsx` reads the media query in two places (`:124`, `:161`) and short-circuits only some of its timelines.
- The side effect "The confetti cannon injects and removes transient DOM nodes for the confetti particles" misstates the mechanism: `landing/ConfettiCannon.ts` is a canvas particle renderer (`ctx.fill…` in `requestAnimationFrame`), it never creates or removes DOM nodes.
- The side effect "The view reads the signed-in user through the auth context and can trigger a logout" is not implemented: `LandingView` receives `user` and `onLogout` as props (`landing/LandingView.tsx:50-52,100`) and never imports `useAuth` from the members context. The logout is a prop callback, not a context-driven action.
- The side effect "No network calls of its own beyond the copilot/chat surfaces it embeds" names surfaces that do not exist — there is no CopilotKit/copilot surface anywhere under `landing/`; the embedded chat panel is a static mock (`HandoffChatPanel.tsx`).

## frontend/components/landing/parts/EGM.md

- The invariant "Animations are opt-in through the landing animation refs and are skipped under reduced motion (see `../landing-animations.ts`)" rests on a module that is unused (see `landing/EGM.md`): no landing part registers refs with any controller, and `landing-animations.ts` has no reduced-motion branch. The side effect "The sections that animate register their element refs with the parent's animation controller; no part starts an independent global timeline" is likewise ungrounded — the parts contain no ref registration and no timelines; the parent's `LandingView.tsx` drives the DOM by class-name selectors instead.

## frontend/components/layouts/EGM.md

- No drift detected.

## frontend/components/members/EGM.md

- The invariant "The plaintext PIN is shown once, in `PinRevealDialog`, together with the member's phone number so the admin can hand both over" is only half true and misses the main reset path. `PinRevealDialog` is used solely by `CreateMemberForm` (`members/CreateMemberForm.tsx:54`); the reset flow reveals the new PIN in `ResetPinDialog`'s own success phase (`members/ResetPinDialog.tsx:142-165`, with its own `new-pin` / `copy-new-pin` test ids), and that dialog shows the PIN **without** the member's phone number.
- The interface entry "`PinRevealDialog` — props `pin` (null keeps it closed), optional `memberPhone`, `memberName`, `onClose`" misstates optionality and the open rule: `memberName` is required (`memberName: string`), and a `null` pin does *not* keep the dialog closed when a phone number is present — `open={hasPin || hasPhone}` (`members/PinRevealDialog.tsx:78-81`), in which case the dialog shows the phone-only body.
- The side effect "The side panels animate with GSAP and honour the reduced-motion preference" is half true: `SidePanel` does animate with GSAP, but it contains no `prefers-reduced-motion` branch and no `whenMotionAllowed` call (`members/ui/side-panel/side-panel.tsx` — the only reduced-motion handling in that file is absent), so a reduced-motion reader still gets the slide/scale tweens.
- The interface lists "`MemberForm` (feature root) — the shared member form" among the members feature's components. The file is `frontend/components/MemberForm.tsx` — it lives in the components root, not in `frontend/components/members/`, and the root contract (`components/EGM.md`) is the one that owns it.

## frontend/components/members/api/EGM.md

- No drift detected.

## frontend/components/members/context/EGM.md

- No drift detected.

## frontend/components/members/helpers/EGM.md

- No drift detected.

## frontend/components/members/parts/EGM.md

- The side effect "The restore dialog and the settle modal issue their own member / settlement API calls and surface failures through the `sonner` toast" is not true of the parts themselves: `parts/ArchiveRestoreDialog.tsx` only renders the feature-root `RestoreMemberDialog` (which owns `memberApi.restore` and the toast), and `parts/DebtSettleModal.tsx` only renders the transactions-layer `SettlementQrModal` (which owns the settlement calls). Neither parts module issues an API call or surfaces a toast.
- The invariant "The restore flow always goes through `ArchiveRestoreDialog`; the table's restore trigger only selects the member, the dialog owns the confirmation" names `ArchiveRestoreDialog` as the confirmation owner, but it is a thin adapter: the confirm dialog and the `memberApi.restore` call live in `members/RestoreMemberDialog.tsx` (`RestoreMemberDialog.tsx:33-40`).

## frontend/components/members/types/EGM.md

- The invariant "`ActivityLogResponse` uses the raw backend action enums (`CREATE_CASH_OUT`, `CLOSE_CASH_OUT`, …); the friendly labels live in the finance status helper" does not match the type or its consumers: `ActivityLogResponse.action` is an unconstrained `string` (`members/types/activity.ts:12`), and the feature that renders it — the activity feed — labels *dot-notation* event names (`share_token.rotated`, `member.archived`, `member.restored`, `activity/ActivityEntry.tsx:11-15`), which are a different vocabulary from the finance helper's `CREATE_CASH_OUT` table.

## frontend/components/members/ui/EGM.md

- No drift detected.

## frontend/components/members/ui/badge/EGM.md

- No drift detected.

## frontend/components/members/ui/button/EGM.md

- No drift detected.

## frontend/components/members/ui/empty-state/EGM.md

- No drift detected.

## frontend/components/members/ui/member-action-dialog/EGM.md

- The invariant "All user-visible strings come from the caller (and are usually supplied through the locale context by the calling form)" is contradicted by the component's own cancel label: `resolvedCancelLabel = cancelLabel ?? t("common.cancel")` (`members/ui/member-action-dialog/member-action-dialog.tsx:56`) — the dialog supplies its own locale string when the caller omits `cancelLabel`.

## frontend/components/members/ui/side-panel/EGM.md

- The side effect "Traps focus while open and returns focus to the previously focused element on close" is not implemented. `side-panel.tsx` handles `Escape` and the body scroll lock and runs the GSAP tweens, but contains no focus trap and no focus restoration.
- The invariant "An accessible label is required for the panel region (`ariaLabel`)" conflicts with the interface entry that lists `ariaLabel` as optional, and with the code: `aria-label={ariaLabel}` may render `undefined` (`side-panel.tsx`, panel div), and the close button falls back to `aria-label="Close"` — the region is not guaranteed to be labelled.
- The interface section omits three exported members of the module: `SidePanelHeader`, `SidePanelTitle` and `SidePanelDescription` (`side-panel.tsx`, exported at the bottom of the file and used by `members/DebtListPanel.tsx` and other panels).

## frontend/components/members/ui/table/EGM.md

- No drift detected.

## frontend/components/members/ui/tabs/EGM.md

- No drift detected.

## frontend/components/motion/EGM.md

- The invariant "The motion primitives are the only sanctioned animation surface — a feature must not import GSAP timelines directly instead of these helpers" is contradicted across the tree: `gsap` is imported directly by feature code — `members/ui/side-panel/side-panel.tsx:4`, `notifications/handlers/TransferApprovalAction.tsx:4`, `notifications/handlers/SettlementConfirmAction.tsx:4`, `parts/copilot-panel-animations.ts`, `cash-out/CashOutDetailPanel.tsx:4`, `landing/LandingView.tsx:7` — bypassing `whenMotionAllowed` and the reduced-motion gate in several cases.

## frontend/components/motion/hooks/EGM.md

- No drift detected.

## frontend/components/notifications/EGM.md

- The invariant "The read state is the notification's own `is_read` flag; the renderer shows the unread badge and the 'mark read' action only while it is false" attributes the badge and the mark-read action to the renderer. `NotificationActionRenderer` renders no badge and no read control (`notifications/NotificationActionRenderer.tsx`); both live in `NotificationDetail` (`notifications/NotificationDetail.tsx:36-52`, `:80-90`), which additionally gates the renderer itself on `!notification.is_read`.
- The invariant "The renderer is dispatch-only: it never performs a state-changing request itself, only the registered handler does" is false for the renderer's own fallback path: `LegacyActionButtons`, rendered by `NotificationActionRenderer` when no handler is registered, calls `notificationApi.callAction(...)` (`NotificationActionRenderer.tsx:88-95`), i.e. a state-changing request issued by the renderer.

## frontend/components/notifications/handlers/EGM.md

- The side effect "`TransferApprovalAction` calls the transfer approve / reject endpoints" is ungrounded: the handler resolves an approve/reject action from `notif_metadata.actions` and posts it through the generic notification action endpoint — `notificationApi.callAction(action.method, action.url, action.payload)` (`notifications/handlers/TransferApprovalAction.tsx:57-58`) — with the URL and method supplied by the notification payload. It never calls a transfer approve/reject endpoint.
- The invariant "A handler component receives `notification`, `onActionComplete`, and the optional `compact` flag, and must call `onActionComplete(notificationId)` after a successful action" is not met by the settlement handler's already-paid branch: `SettlementConfirmAction` renders `<SettlementAlreadyPaid/>` and returns without calling `onActionComplete` (`notifications/handlers/SettlementConfirmAction.tsx:101-104`).

## frontend/components/notifications/handlers/parts/EGM.md

- The invariant "The 'already paid' state is terminal: once the settlement is paid, the confirm action is no longer offered, and the handler reports completion instead of allowing a second confirmation" — the "reports completion" half is not implemented (see above): the paid branch renders the terminal state but never calls `onActionComplete`, so the notification is never marked handled.
- The invariant "The loading state is shown while a request is in flight, and the action buttons are disabled during it so a double submit is impossible" holds only for the *confirm* call (`SettlementConfirmActions` disables on `isConfirming`, `parts/SettlementConfirmParts.tsx:104-106`); the initial batch fetch renders `SettlementLoadingState` and the handler renders no actions at all in that window (`SettlementConfirmAction.tsx:86-88`), so the two states are disjoint rather than the loading state wrapping a disabled action row.

## frontend/components/notifications/parts/EGM.md

- No drift detected.

## frontend/components/notifications/types/EGM.md

- The interface entry "`NotificationMetadata` — the notification's metadata bag, including the optional `actions` array and the optional `batch_id` used by the settlement confirmation action" and the invariant "The settlement-confirmation action is only offered when `NotificationMetadata.batch_id` is a string" name a `batch_id` member the type does not declare: `NotificationMetadata` is `{ actions?: NotificationAction[]; [key: string]: unknown }` (`notifications/types/notification.ts:9-12`). `batch_id` survives only via the index signature and is read with an unchecked cast — `notification.notif_metadata?.batch_id as string | undefined` (`notifications/handlers/SettlementConfirmAction.tsx:33`), so the contract's "only when it is a string" guarantee is a runtime assertion, not a model constraint.

## frontend/components/onboarding/EGM.md

- The token and the flow are documented wrong. The contract says the step uses "a single-use, 10-minute group link token produced by `tenantGroupApi.createGroupLinkToken`" and shows "`/link_group <token>`". The implementation calls `telegramApi.getLinkToken(tenantId)` (`onboarding/LinkTelegramStep.tsx`, imported from `@/lib/api`) — i.e. `GET /api/telegram/link-token?tenant_id=…` (`settings/api/telegram.ts`), a different endpoint and a different token kind — and renders a Telegram deep link `https://t.me/<bot_username>?start=<token>` (`:91`), never a `/link_group` command. `tenantGroupApi.createGroupLinkToken` is used only by `settings/group/TelegramGroupLinkForm.tsx:38`.
- The side effect "Copies the `/link_group <token>` command to the clipboard on request" has no implementation: `LinkTelegramStep.tsx` contains no `navigator.clipboard` call and no copy affordance.
- The side effect "Requests a group link token through the settings API client" is inaccurate on both counts: the request goes through `@/lib/api`'s `telegramApi` (not the settings feature's API module), and it is a Telegram link token, not a group link token.

## frontend/components/parts/EGM.md

- The invariant "The sidebar's collapse transition is driven by Tailwind (`transition-[width]` plus the `w-*` classes on the `<aside>`)" is not implemented — see `frontend/components/EGM.md`: the `<aside>` carries only `w-20` / `w-72`.
- The invariant "Every animation in this directory respects the reduced-motion preference and is reverted on unmount" is not implemented for the panel animations: `parts/copilot-panel-animations.ts` accepts a `reduced` flag only in `attachHeaderIconHover` (`:98`, `:109`); `animateDesktopPanel` and `animateMobilePanel` (`:8`, `:46`) have no `reduced` parameter and are called without one (`components/CopilotSidePanel.tsx:63-64`), so the panel open/close tweens run regardless of the preference. No file under `parts/` reads `prefers-reduced-motion` or calls `whenMotionAllowed`.
- The invariant "The copilot panel's open state is persisted through the shared `lib/copilot/copilot-panel` helpers" is implemented one level up, not in this directory: the `copilot-panel-open` storage key is read/written by `components/CopilotSidePanel.tsx` (`:10`, `:54`); the `parts/` panel components (`CopilotDesktopPanel`, `CopilotMobileSheet`, …) hold no persistence state.

## frontend/components/parts/context/EGM.md

- No drift detected.

## frontend/components/parts/helpers/EGM.md

- No drift detected.

## frontend/components/parts/ui/EGM.md

- No drift detected.

## frontend/components/parts/ui/dropdown-menu/EGM.md

- The invariant "Every part is a forwarded-ref component over the corresponding Radix primitive" does not hold for all parts: `DropdownMenuShortcut` is a plain function component (`parts/ui/dropdown-menu/dropdown-menu.tsx:170`), and `DropdownMenu`, `DropdownMenuTrigger`, `DropdownMenuGroup`, `DropdownMenuPortal` and `DropdownMenuSub` are direct re-exports of the Radix primitives (`:7-17`) rather than styled forward-ref wrappers.

## frontend/components/settings/EGM.md

- The side effect "The section views issue the settings API calls through the settings API client" misplaces the calls: the four section views (`SettingsGroupView`, `SettingsAiView`, `SettingsTelegramView`, `SettingsDangerView` in `settings/SettingsSectionViews.tsx`) are presentational wrappers that issue no requests; the calls are made by the forms they render (`settings/group/GroupInfoForm.tsx:39` → `tenantApi.update`, `settings/group/AiSettingsForm.tsx` → `aiSettingsApi`, `settings/profile/BankConfigForm.tsx:94` → `userBankAccountApi.update`, `settings/profile/WebhookConfigForm.tsx:72` → `webhookSecretApi.regenerate`).
- The invariant "Every settings form is controlled, disables its submit while a request is in flight" does not hold for the forms themselves: they own their own state (`useState`) rather than being controlled by the parent — e.g. `GroupInfoForm.tsx:28` (`const [name, setName] = useState(tenant.name)`), `AiSettingsForm.tsx:26-29`, `MyPinForm.tsx:47-51`.

## frontend/components/settings/api/EGM.md

- The invariant "The AI settings namespace reads the provider key list and treats the *first* entry as the active key; the raw key is never returned to the client — the server answers with a masked key and a `has_custom_key` flag" describes a `has_custom_key` flag coming from the server. The client manufactures it: `has_custom_key: Boolean(activeKey)` (`settings/api/ai-settings.ts:19`), i.e. it is true whenever *any* key row exists, regardless of whether it is a custom key; the server's `masked_key` is read from the response and then discarded.

## frontend/components/settings/group/EGM.md

- The invariant "Every form is fully controlled and reports its result through an `onSubmit` callback; the form components own the request lifecycle and the pending state, not the settings page" misstates both halves. No form here has an `onSubmit` prop — the reporting callbacks are `onNameUpdate` (`GroupInfoForm`), `onStatusChange` (`TelegramSettingsForm`), `onConfigChange` (`AiSettingsForm`), `onChanged` (`MyPinForm`), `onPinUpdate` (`InvitePinForm`), and none for `DangerZoneForm` — and the forms are the opposite of controlled: each owns its own `useState` form state (`GroupInfoForm.tsx:28`, `AiSettingsForm.tsx:26-29`, `InvitePinForm.tsx:24`, `MyPinForm.tsx:47-51`) while performing the API call itself (`GroupInfoForm.tsx:39` → `tenantApi.update`).
- The invariant "All user-facing copy is produced through the locale translator" is violated by `TelegramGroupLinkForm`, whose entire UI is hard-coded Vietnamese text: `"Không thể tạo token. Thử lại sau."` (`:44`), `"Tạo token mới"` (`:65`), `"Liên kết group Telegram: …"`, `"Token dùng được một lần."`, `"Lệnh trong group:"` (`:52-90`) — none of it goes through `t()`.
- The side effect "`QrCard` and the link forms copy the share link to the clipboard on request" overstates the clipboard behaviour: only `QrCard` copies a share link (`settings/group/QrCard.tsx:84`, the join URL) and `GroupInfoForm` copies the *invite code* (`GroupInfoForm.tsx:54`); `TelegramGroupLinkForm` has no copy affordance at all, so the `/link_group <token>` command it displays cannot be copied.

## frontend/components/settings/helpers/EGM.md

- No drift detected.

## frontend/components/settings/profile/EGM.md

- The invariant "Amount fields use the shared numeric-input helpers so a non-numeric value can never reach the form state" describes behaviour that does not exist in this directory: the profile forms contain no amount fields, and no file under `settings/profile/` imports `forms/helpers/numeric-input` (`digitsOnly` / `numericInputChange`). The forms' text inputs are plain controlled `Input`s whose values are trimmed (`BankConfigForm.tsx:76-78`).
- The side effect "Copy the webhook secret and the account details to the clipboard on request" promises an account-details copy that does not exist: the only clipboard writes in this directory are the webhook endpoint and the webhook secret (`WebhookConfigForm.tsx:48,59`); `AccountDetailsCard` has no copy affordance.
- The invariant "The forms are fully controlled, disable their submit button while a request is in flight" — the forms are not controlled (they hold their own `useState` values, e.g. `BankConfigForm.tsx:24-25,41`), and the submit-disable is present only where `isSaving` is tracked (`BankConfigForm.tsx:37,94`).

## frontend/components/settings/types/EGM.md

- The invariant "`UserBankAccountResponse` holds exactly the three fields `isBankAccountConfigured` checks; a new required field must be added to that helper too" is false: `UserBankAccountResponse` has a fourth field, `is_configured: boolean` (`settings/types/user-bank-account.ts:11-16`), which the helper does not check (`settings/helpers/bank-transfer.ts:4-14`).

## frontend/components/settings/ui/EGM.md

- No drift detected.

## frontend/components/settings/ui/input/EGM.md

- The invariant "The invalid state is expressed through `aria-invalid`, and the base classes style that state — callers must not add a bespoke red border" is not implemented by the primitive: `input.tsx`'s base classes contain no `aria-invalid` variant at all (the only `aria-invalid:` utilities in the tree are in `members/ui/button/button.tsx`), and callers do add bespoke destructive borders — e.g. `MemberSelector.tsx:76` (`border-destructive ring-1 ring-destructive/40`) alongside `aria-invalid`.

## frontend/components/settings/ui/label/EGM.md

- No drift detected.

## frontend/components/settings/ui/separator/EGM.md

- The invariant "The component renders a real separator element so it is exposed to assistive technology as such" is contradicted by the implementation: `separator.tsx` defaults `decorative = true`, and Radix renders a decorative separator with `role="none"` and `aria-hidden`, i.e. it is *not* exposed to assistive technology.

## frontend/components/share/EGM.md

- The invariant "`onExpire` fires once, when the countdown reaches zero" does not hold: the effect is `useEffect(() => { if (expired) onExpire?.() }, [expired, onExpire])` (`share/LockoutCountdown.tsx:64-66`). `onExpire` is in the dependency list, so an inline callback (a new identity on every parent render) re-fires the callback repeatedly while the countdown sits at zero.

## frontend/components/share/hooks/EGM.md

- No drift detected.

## frontend/components/transactions/EGM.md

- The interface lists `TransactionHistoryTable` as a member of the feature's public surface, but the component is a **default** export (`transactions/TransactionHistoryTable.tsx:50` — `export default function TransactionHistoryTable`), unlike every other component listed in the contract.
- The interface entries `BankTransferQrCardProps`, `SettlementQrModalProps` and `SimpleTransferQrModalProps` are documented as props contracts but none of them is exported (`BankTransferQrCard.tsx:106`, `SettlementQrModal.tsx:32`, `SimpleTransferQrModal.tsx:12` — plain `interface` declarations), so they cannot be imported by consumers of the documented interface.
- The invariant "The type filter and the status filter are applied together, and an unselected filter must not exclude rows" understates the filter set: `filterTransactions` also applies a third, member-scoped filter (`transaction-history-helpers.ts:105-110`), and `TransactionHistoryFilters` renders a member select for it (`parts/TransactionHistoryFilters.tsx:18,76`).

## frontend/components/transactions/helpers/EGM.md

- No drift detected.

## frontend/components/transactions/parts/EGM.md

- The invariant "`getStatusVariant` maps a raw status onto the badge variants used across the app — the tone mapping lives with the shared status helper, not inline here" is contradicted by the helper itself: `getStatusVariant` is an inline `switch` returning `"secondary" | "destructive" | "outline"` (`parts/transaction-history-helpers.ts:32-42`) and does not touch the shared finance status helper at all. The same two helpers are additionally duplicated in `parts/bank-transfer-helpers.ts:3-25` with their own copies, which the contract's interface list does not mention.
- The interface lists "`TypeFilter` / `StatusFilter` — the two history filters" and "`filterTransactions` — applies the type and status filters"; the actual filter contract has three filters (see above), and `filterTransactions`'s signature takes `memberFilter` as a third required argument (`parts/transaction-history-helpers.ts:86-90`).

## frontend/components/transactions/types/EGM.md

- The invariant "`TransferResponse.status` is one of the statuses the finance status helper knows (`pending`, `progressing`, `completed`, `rejected`, `cancelled`)" is not expressed in the type: `status: string` (`transactions/types/transfer.ts:18`), so the constraint is documentation only, with nothing stopping an unknown value from reaching the badge mapping.

## frontend/components/transactions/ui/EGM.md

- No drift detected.

## frontend/components/transactions/ui/qr-modal/EGM.md

- No drift detected.

## frontend/components/transactions/ui/select/EGM.md

- No drift detected.

## frontend/app/EGM.md

- **Major — share token "never in `localStorage`" is false.** The invariant states the share token "travels by URL or cookie mirror only — never in `localStorage`", but `frontend/lib/helpers/share-token.ts` persists it under the localStorage key `cp:share:<tenantId>` (`setShareToken` → `window.localStorage.setItem`), and `frontend/app/(public)/t/[tenantId]/share/page.tsx` calls `captureShareTokenFromUrl`, which writes it. `frontend/lib/EGM.md` documents that same localStorage write, so the two contracts contradict each other.
- **Major — "the durations and easings come from the tokens in `lib/motion/tokens`" is false.** `frontend/app/(app)/t/[tenantId]/dashboard/page.tsx` uses inline `duration: 0.4, stagger: 0.06`; `finance/page.tsx` uses inline `duration: 0.6, delay: 0.2`; `members/page.tsx` uses inline `duration: 0.6, stagger: 0.08, delay: 0.15`; `settings/page.tsx` uses inline `duration: 0.6 / 0.4, stagger: 0.1, delay: 0.2`. None of these come from `D`/`E`/`STAGGER`.
- **Nit — stale module path.** The API client is named as "the API client in `lib/api.ts`", but no such file exists; the client is the `frontend/lib/api/` package (barrel `frontend/lib/api/index.ts`).

## frontend/app/(public)/EGM.md

- **Major — `shareApi.*` does not exist.** The invariant "Token lifecycle belongs to the `shareApi.*` helpers in `lib/api.ts`" names a namespace and a file that are both absent: there is no `shareApi` export anywhere in the frontend, and `lib/api.ts` does not exist (the API layer is the `frontend/lib/api/` package; `frontend/lib/api/index.ts` exports `shareTokenApi`, and the token storage helpers live in `frontend/lib/helpers/share-token.ts`).
- **Major — the "never in `localStorage`" invariant is false.** `frontend/lib/helpers/share-token.ts` writes the share token to `localStorage` under `cp:share:<tenantId>`, and `frontend/app/(public)/t/[tenantId]/share/page.tsx` triggers that write via `captureShareTokenFromUrl`.

## frontend/app/(public)/t/EGM.md

No drift detected.

## frontend/app/(public)/t/[tenantId]/EGM.md

No drift detected.

## frontend/app/(public)/t/[tenantId]/share/EGM.md

- **Nit — `handlePinSignIn()` navigation target differs.** The Interface says it "sends the visitor to `./pin` with the same token" and the Side Effects list `./pin?share_token=…` among the destinations. The code pushes the absolute path `/t/${tenantId}/share/pin?share_token=…&name=…` (`router.push(\`/t/${tenantId}/share/pin?${search.toString()}\`)`) — a different path form and an extra `name` parameter that the contract does not mention.

## frontend/app/(public)/t/[tenantId]/share/pin/EGM.md

No drift detected.

## frontend/app/(auth)/EGM.md

No drift detected.

## frontend/app/(auth)/login/EGM.md

No drift detected.

## frontend/app/(auth)/register/EGM.md

- **Nit — "the disabled control" does not exist.** The invariant says the 60-second resend cooldown "is enforced both by the disabled control and by the handler's early return". The handler does have the early return (`if (resendCooldown > 0) return;`), but there is no disabled control: when `resendCooldown > 0` the resend `<button>` is not rendered at all — it is replaced by a `t("auth.verify.resendIn", …)` `<span>`.

## frontend/app/(auth)/forgot-password/EGM.md

No drift detected.

## frontend/app/(auth)/reset-password/EGM.md

No drift detected.

## frontend/app/(app)/EGM.md

- **Major — the localization invariant is violated by pages in this group.** "Copy is localized through `useLocale()`. Raw user-facing English strings are not added to page components" does not hold: `frontend/app/(app)/t/[tenantId]/chat/page.tsx` hardcodes "AI Assistant", "Expanded workspace to handle complex badminton costs with Copilot.", "Conversations", "Quick Usage" and three body paragraphs; `frontend/app/(app)/t/[tenantId]/members/archive/page.tsx` hardcodes "Archived members", "Soft-deleted members. Restoring brings their history back.", "Back to members", "Opening archive…"; `frontend/app/(app)/t/[tenantId]/members/[memberId]/page.tsx` hardcodes "Back to members" and "Failed to load member".
- **Nit — stale module path for the nav config.** "The nav items come from `allNavItems(tenantId, t)` in `lib/nav-config`" — the module is `frontend/lib/helpers/nav-config.ts`; there is no `lib/nav-config`. (`frontend/lib/helpers/EGM.md` places it correctly.)
- **Major — the motion-token invariant is violated in this group's pages.** "the durations and easings come from the tokens in `lib/motion/tokens`" fails in `dashboard/page.tsx` (`duration: 0.4, stagger: 0.06`), `finance/page.tsx` (`duration: 0.6, delay: 0.2`), `members/page.tsx` (`duration: 0.6, stagger: 0.08, delay: 0.15`) and `settings/page.tsx` (`duration: 0.6 / 0.4, stagger: 0.1, delay: 0.2`).

## frontend/app/(app)/components/EGM.md

No drift detected.

## frontend/app/(app)/guide/EGM.md

- **Major — the page uses banned GSAP ease names and raw durations instead of the motion tokens.** `frontend/app/(app)/guide/page.tsx` sets `ease: "expo.out"` (header reveal) and `ease: "sine.inOut"` (the infinite step-icon float), plus inline `duration: 1.2`, `duration: 1.4`, `duration: 2`, `stagger: { amount: 0.6, … }` and `stagger: { each: 0.2, … }`. `frontend/lib/motion/EGM.md` states "Easings are cubic-bezier strings, **not** GSAP ease names", and `frontend/app/EGM.md` states the durations and easings come from the tokens in `lib/motion/tokens`; `E.expo`/`E.quart` are used only for some tweens on this page.

## frontend/app/(app)/notifications/EGM.md

No drift detected.

## frontend/app/(app)/profile/EGM.md

- **Major — "The account details card shows only the first 8 characters of the user id" is false.** `frontend/app/(app)/profile/page.tsx` truncates the id to 8 characters only in the *collapsible card summary* (`user.id.slice(0, 8)...`); the account-details card it renders, `AccountDetailsCard` (`frontend/components/settings/profile/AccountDetailsCard.tsx`), prints the complete id (`{userId}`) in the `profile.details.userId` row, and truncates the access token to 10 characters instead.
- **Major — "All user-facing copy comes from `useLocale()`" is false.** The same page hardcodes "Loading profile...", "ID: " and "Joined ", and `AccountDetailsCard` hardcodes "Not available"; none of these go through `t()`.

## frontend/app/(app)/t/EGM.md

- **Nit — no route exists at the `/t` level.** "Two entry points sit at this level — creating a group, and the redirect shim for a bare tenant URL" describes `/t` as a routable level, but `frontend/app/(app)/t/` contains no `page.tsx`; the only pages beneath it are `/t/new/page.tsx` and `/t/[tenantId]/page.tsx`. The "redirect shim for a bare tenant URL" is the `/t/{tenantId}` page, one segment deeper.

## frontend/app/(app)/t/new/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/EGM.md

- **Major — the Events sub-route's redirect target does not resolve.** The contract lists "Events — the retired events hub, kept as a redirect to the calendar", but `frontend/app/(app)/t/[tenantId]/events/page.tsx` redirects to the absolute path `/calendar`, and no page exists at `/calendar` (the calendar page is `/t/[tenantId]/calendar`).

## frontend/app/(app)/t/[tenantId]/dashboard/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/finance/EGM.md

- **Nit — wrong list count.** "Fetches four paginated lists through `usePaginatedData`: `memberApi.list`, `cashOutApi.list`, `paymentApi.list`, `transferApi.list`, and `activityApi.list`" names five clients, and the page indeed makes five `usePaginatedData` calls (members, expenses, payments, transfers, activities) — not four.

## frontend/app/(app)/t/[tenantId]/members/EGM.md

- **Major — `?filter=` is not stripped from the URL.** The invariant states "The URL carries the transient state: `?edit={id}` opens the edit slide-over, `?new=1` opens the create slide-over, and `?filter=` seeds the filter. **Each is stripped from the URL after it has been consumed.**" In `frontend/app/(app)/t/[tenantId]/members/page.tsx` only `edit` and `new` are removed via `next.delete(...)` + `router.replace(...)`; the `filter` param is read into `setFilter(filterParam)` and left in the URL.

## frontend/app/(app)/t/[tenantId]/members/[memberId]/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/members/archive/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/settings/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/calendar/EGM.md

- **Major — the header "new event" default is not tomorrow at 19:00 when a day is selected.** The Interface says `handleCreateFromHeader()` "opens the create modal defaulting to tomorrow at 19:00" and the Invariant says "The header 'new event' default is tomorrow at 19:00 — the common evening slot — rather than 'now'". In `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` the handler computes `setModalPrefill(selectedDate ?? tomorrow)`, where `selectedDate` is the stale closure value captured before the `setSelectedDate(null)` on the line above takes effect. Whenever a day was already selected, the modal prefills that old day instead of tomorrow at 19:00, so the stated default only holds when no day is selected.

## frontend/app/(app)/t/[tenantId]/activity/EGM.md

- **Major — the chip-label fallback can never fire, and the `activity.*` keys are absent from both dictionaries.** "The chip labels fall back to the raw event name when the translation key is missing" is not what happens: `t()` in `frontend/lib/i18n/index.ts` returns the **key string itself** on a miss (`if (!message) return key;`), which is truthy, so the `t(\`activity.filter.${event}\`) || event` fallback in `frontend/app/(app)/t/[tenantId]/activity/page.tsx` never yields the raw event name — it yields `activity.filter.<event>`. The same defect makes `t("activity.title") || "Activity Log"` and `t("activity.subtitle") || "Audit trail for tenant mutations."` render the raw key. Verified against the dictionaries: `activity.title`, `activity.subtitle` and `activity.filter.all` are absent from both `frontend/lib/i18n/locales/en/` and `frontend/lib/i18n/locales/vi/` (no `activity.ts` namespace file exists in either locale).

## frontend/app/(app)/t/[tenantId]/chat/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/telegram-link/EGM.md

No drift detected.

## frontend/app/(app)/t/[tenantId]/events/EGM.md

- **Major — the redirect target `/calendar` is not a route, and the stated resolution mechanism does not exist.** The contract asserts "The redirect target is the absolute path `/calendar`, not a tenant-scoped path — the calendar route is resolved by the surrounding `(app)` layout, which injects the tenant id from the URL." The code (`redirect(\`/calendar\`)`) does redirect there, but there is no `page.tsx` at `/calendar` (the calendar lives at `/t/{tenantId}/calendar`), and the `(app)` layout cannot supply it: `useCurrentTenant` extracts the tenant id with `/^\/t\/([^/]+)/`, which never matches `/calendar`. The redirect therefore lands on the 404 boundary, not on the calendar.

## frontend/app/(app)/verify-email/EGM.md

No drift detected.

## frontend/app/oauth-callback/EGM.md

- **Major — `/t` is not a route, so the stated fallback destination does not exist.** The contract says "When the redirect carries a tenant id the user continues into `/t/{tenantId}/telegram-link` … Otherwise they land on `/t`, the tenant list", and the Side Effects list `/t` among the navigation targets. `frontend/app/(app)/t/` has no `page.tsx`, so `/t` resolves to no page (404), and there is no tenant-list page anywhere in the app.

## frontend/app/api/EGM.md

- **Nit — stale module path.** The shared API client is named as `lib/api.ts`; that file does not exist — the layer is the `frontend/lib/api/` package.

## frontend/app/api/copilotkit/EGM.md

No drift detected.

## frontend/lib/EGM.md

- **Major — "`api/` is the only place the frontend performs HTTP" is false.** `frontend/lib/hooks/use-cached-fetch.ts` performs a raw `fetch(url)` outside the API layer (`fetch(url).then(r => r.json())`), and `frontend/lib/hooks/EGM.md` documents that behaviour, so the two sibling contracts contradict each other.
- **Nit — "The barrels use explicit named re-exports (never `export *`)" is false.** `frontend/lib/i18n/index.ts` ends with `export * from './types'`, and the three in-package primitive barrels `frontend/lib/ui/otp-input/index.ts`, `frontend/lib/ui/scroll-area/index.ts` and `frontend/lib/ui/member-initial-avatar/index.ts` each use `export * from './<primitive>'`. (`frontend/lib/i18n/EGM.md` and the three `lib/ui/*/EGM.md` files document those `export *` statements explicitly.)

## frontend/lib/api/EGM.md

- **Nit — wrong console-log prefix.** The Side Effects list "`[Auth] Token expired, refreshing...`, `[Auth] Refresh successful, retrying request:`, `[Auth] Refresh failed, logging out` (and the `[API/Agents]` variants)". The agents-service variants in `frontend/lib/api/http.ts` are prefixed `[Auth/Agents]` (`[Auth/Agents] Token expired, refreshing...`, `[Auth/Agents] Refresh successful, retrying request:`, `[Auth/Agents] Refresh failed, logging out`), not `[API/Agents]`.

## frontend/lib/types/EGM.md

No drift detected.

## frontend/lib/context/EGM.md

No drift detected.

## frontend/lib/helpers/EGM.md

No drift detected.

## frontend/lib/hooks/EGM.md

- **Major — the claimed 60-second cache TTL is never enforced.** "The `useCachedFetch` cache is module-level and survives unmount/remount within the same browser session, keyed by URL, with a 60-second TTL." `frontend/lib/hooks/use-cached-fetch.ts` declares `const TTL_MS = 60_000` but never reads it: `read(url)` is a bare `CACHE.get(url)` and `write(url, data)` only stores `{ ts, data }`. No entry is ever expired, so the cache has no TTL at all (and `ts` is dead state).

## frontend/lib/i18n/EGM.md

No drift detected.

## frontend/lib/i18n/locales/EGM.md

No drift detected.

## frontend/lib/i18n/locales/en/EGM.md

- **Major — "Keys are namespaced by their file" is false.** `frontend/lib/i18n/locales/en/settlement.ts` owns 17 `settle.*` keys and 11 `debts.*` keys in addition to its `settlement.*` keys; `frontend/lib/i18n/locales/en/cashout.ts` owns both 101 `cashOut.*` keys and 55 `cashout.*` keys; `frontend/lib/i18n/locales/en/quickaction.ts` owns 23 `quickAction.*` keys under a file named `quickaction.ts`. The namespace prefixes do not track the files that hold them.
- **Nit — `guide` is not typed as `Dictionary`.** The Interface lists `guide: Dictionary` (`guide.ts`), but `frontend/lib/i18n/locales/en/guide.ts` declares `export const guide = {` with no `: Dictionary` annotation — the only namespace file in the directory that omits it.

## frontend/lib/i18n/locales/vi/EGM.md

- **Major — "Keys are namespaced by their file" is false.** `frontend/lib/i18n/locales/vi/settlement.ts` owns 17 `settle.*` and 11 `debts.*` keys besides `settlement.*`; `frontend/lib/i18n/locales/vi/cashout.ts` owns both `cashOut.*` and `cashout.*` keys; `frontend/lib/i18n/locales/vi/quickaction.ts` owns `quickAction.*` keys under a file named `quickaction.ts`.
- **Nit — `guide` is not typed as `Dictionary`.** The Interface lists `guide: Dictionary` (`guide.ts`), but `frontend/lib/i18n/locales/vi/guide.ts` declares `export const guide = {` without the `Dictionary` annotation.

## frontend/lib/motion/EGM.md

No drift detected.

## frontend/lib/ui/EGM.md

No drift detected.

## frontend/lib/ui/member-initial-avatar/EGM.md

No drift detected.

## frontend/lib/ui/scroll-area/EGM.md

No drift detected.

## frontend/lib/ui/otp-input/EGM.md

No drift detected.

## frontend/lib/copilot/EGM.md

No drift detected.

## mcp/EGM.md

- The envelope invariant "`{"success", "message", "data"}`" does not hold for every tool: `validate_cash_out` (`courtpay_mcp/tools/_expense_create.py:89`, reached via `_register_expense.py:196`) returns a flat dict `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` — no `success`/`message`/`data` keys. The register docstring itself documents that flat shape, so the contract and the code disagree about the contract of one of the 56 tools.
- "otherwise the tool raises `ValueError` (HTTP 400)" is not the actual behaviour for tool-level errors. The MCP SDK converts an exception raised inside a tool into a JSON-RPC result with `isError=True` and HTTP 200 (`mcp/server/mcpserver/server.py:431`, `tools/base.py:156-158`); the repo's own `tests/test_error_handling.py` asserts "tool execution errors return HTTP 200 OK (not 400)". `main.py`'s `value_error_handler`/`general_exception_handler` only see exceptions that escape the MCP request handling, not exceptions raised inside a tool.
- "Money is integer VND throughout — no floats anywhere in the ledger" is contradicted by the percentage split path: `_percentage_shares` (`courtpay_mcp/tools/_expense_shares.py:141`) computes `round(total_amount * pct / 100)`, i.e. true division producing a float plus Python's banker's rounding, before `_apply_percentage_rounding` pushes the drift onto the first participant.
- "Expense balances change only when the expense is closed (or a payment is approved)" is too narrow: balances also change on `cancel_expense`, `reopen_expense` (`_expense_update.py:134`, `_expense_cancel.py:89`), `update_transfer` (`transfer_tools.py:344`) and `delete_transfer` (`transfer_tools.py:247`), each of which calls `services.balance.recalculate`.

## mcp/courtpay_mcp/EGM.md

- "`ValueError` from a tool maps to HTTP 400 and any other exception maps to HTTP 500 with a generic message plus the detail" — tool-raised exceptions never reach the Starlette handlers installed in `main.py`; the MCP SDK converts them into `isError=True` results with HTTP 200 (see `tests/test_error_handling.py`, which documents the opposite contract). The 400/500 mapping only applies to errors raised outside tool dispatch.
- "Logs warnings and exceptions for invalid API keys" — the invalid-API-key path in `ApiKeyMiddleware.dispatch` returns `JSONResponse(status_code=401, ...)` without calling `logger`; the middleware's `logger.warning`/`logger.exception` calls cover only JWT expiry/malformation, missing membership, invalid UUID format and membership-validation failure.
- The `models`/`repositories` lines present `Tenant`, `User`, `Transfer`, `Event`, `Notification`, `RecurringCashOut`, `SettlementBatch`, `CashOutLineItem`, `CashOutLineSplit`, `EventVote`, `ActivityLog`, `BankConfig`, `NotificationRepo`, `RecurringRepo` and `EventRepo` as the interface of those packages, but none of them is importable from the package root: `models/__init__.py` exports only `Base`/`BaseMixin` (`__all__ = ["Base", "BaseMixin"]`) and `repositories/__init__.py` exports only `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo`, `TransferRepo`, even though its own docstring says "exports all repositories".

## mcp/courtpay_mcp/models/EGM.md

- The per-model field lists are incomplete for the ledger-critical models. `CashOut` also has `tenant_id`, `created_by`, `paid_by`, `title`, `category`; `Transfer` also has `tenant_id`, `cash_out_id`, `from_member_id`, `to_member_id`, `description`, `created_by`, `verified_by`, `settled_by_webhook_id` (the `from_member_id`/`to_member_id` pair is what `services.balance.recalculate` aggregates over); `Event` also has `tenant_id`, `title`, `description`, `created_by_member_id`, `host_paid_by_member_id`; `Notification` also has `tenant_id`, `member_id`; `SettlementBatch` also has `tenant_id`, `created_by` and the `transfers` relationship; `RecurringCashOut` also has `tenant_id`, `created_by`, `paid_by`, `title`, `category`, `total_amount`, `discount_amount`; `CashOutLineItem` also has `cash_out_id`, `description`; `CashOutLineSplit` also has `cash_out_line_item_id`, `member_id`; `EventVote` also has `event_id`, `voter_member_id`, `voted_at`.
- "`CashOut.status` moves `open` → `closed`" — the code also uses `cancelled` (`_expense_cancel.py:89` sets it, `_expense_update.py:125` reopens from it), and `Transfer.status` moves `pending` → `progressing` → `completed` / `rejected` — but `cancelled` is written by `_expense_update.py:248` and `_settlement_batches.py:163` and is an accepted target of `update_transfer` (`transfer_tools.py:404`), while `partially_paid` is treated as live debt by the settlement paths. Neither status is in the documented state machines.
- "All monetary values are integers in VND — no floats, no rounding" is false for the share computation that produces these integer columns: `_expense_shares.py:141` uses float division and `round()` (banker's rounding), and `_apply_percentage_rounding` then rewrites the first participant's share to absorb the drift.

## mcp/courtpay_mcp/repositories/EGM.md

- "Every repository method that reads tenant-owned rows takes the `tenant_id` as an explicit filter — tenant scoping is never inferred from the caller" is contradicted by the repository code the same contract documents: `EventRepo.get(event_id)` and `EventRepo.list_voters(event_id)` take no tenant filter, `NotificationRepo.mark_read(notification_id, member_id)` filters on member only, and the inherited `SQLAlchemyRepository.get_by_id(id)` (used as `MemberRepo.get_by_id` throughout the tools) has no tenant column. Tenant scoping for by-id lookups is actually enforced in the tool layer (`event_tools._load_tenant_event`, `member_tools._resolve_member_or_raise`), not by the repository.
- `CashOutRepo.update_payer(cash_out_id, new_payer_id, tenant_id=None)` and `close_and_update_balances(cash_out_id, tenant_id=None)` accept `tenant_id` as an optional argument with a `None` default, so the "explicit tenant filter" is not always present on the row read itself; the `None` value is only caught afterwards by the `cash_out.tenant_id != tenant_id` comparison.

## mcp/courtpay_mcp/schemas/EGM.md

- "`EventCreate.title` must be between 1 and 200 characters — an empty or oversized title is rejected by the schema, not by the tool" — the tool rejects it first and never lets the schema see it: `event_tools.create_event` raises `ValueError("title must be 1-200 characters.")` from its own `len(title.strip()) == 0 or len(title) > 200` check before constructing `EventCreate`. The tool's check is also stricter than the schema's `min_length=1` (a whitespace-only title passes Pydantic but is rejected by the tool).
- "`EventSplitType` is the single source of truth for the split strategies the event domain accepts" — the same set is duplicated as a literal in `event_tools._validate_event_convert_arguments` (`allowed_splits = {"equal", "custom", "percentage", "host_pays_all"}`), so the Literal is not the only definition and can drift from it.

## mcp/courtpay_mcp/services/EGM.md

- The balance formula and the "only `pending` and `progressing` count" invariant omit a fourth status that the rest of the system treats as outstanding debt: `partially_paid` transfers are counted as debt by `_settlement_debts.py` and `settlement_tools.get_simplified_debts` (summed as `amount - paid_amount`) but are excluded from `recalculate` entirely, so a partially-paid transfer shows up as unsettled debt in the settlement views while contributing nothing to `TenantMember.balance`. The contract documents neither the exclusion nor the asymmetry.

## mcp/courtpay_mcp/tools/EGM.md

- "Every tool returns the same envelope: `{"success": bool, "message": str, "data": dict | None}`" — `validate_cash_out` returns `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` (`_expense_create.py:89`), so one of the 56 tools does not use the envelope at all.
- "A `ValueError` raised by a tool becomes a 400 response via the exception handler installed in `main.py`; other exceptions become 500" — tool exceptions are caught by the MCP SDK and returned as `isError=True` results with HTTP 200 (`mcp/server/mcpserver/server.py:431`); `tests/test_error_handling.py` asserts exactly that ("tool execution errors return HTTP 200 OK (not 400)"). The Starlette handlers in `main.py` are never reached by a tool-raised `ValueError`.
- "`custom` splits must sum to `total_amount`" is not enforced on the write path. The sum check lives only in the dry-run validator (`_expense_validation._validate_custom_split_total` / `_validate_split_config`, used by `validate_cash_out`), while `create_expense` and `create_multi_line_expense` call `calculate_shares` → `_custom_shares` (`_expense_shares.py:104-110`), which takes the amounts verbatim. Verified live: `create_expense` with `total_amount=100000` and `custom_splits={"A": 1000, "B": 2000}` succeeds and persists splits that do not sum to the cash-out total. (`percentage` *is* enforced on the write path, via `_percentage_shares`.)
- The "Payment state machine" invariant does not hold in practice because the payment implementation never commits: `request_payment_review`, `approve_payment_review` and `reject_payment_review` (`payment_tools.py:267`, `:315`, `:363`) only `await db.flush()`, and `payment_tools.py` contains zero `db.commit()` calls — which also contradicts the Side-Effects claim "implementations own the transaction and call `db.commit()` at the end of a successful mutation". Since the production session factory (`server._default_session_factory`) closes the session on exit, the flushed status change and the `recalculate` balance write are rolled back. Verified live: after `request_payment_review` returned `success: True`, a fresh session still read `status = 'pending'`.
- The Side-Effects table list includes `activity_logs` among the tables that tool implementations "insert, update, and delete rows" in — no MCP code writes an `ActivityLog` row anywhere (`ActivityLog` is only read, by `activity_tools.get_activity_log`). `notifications` are likewise only updated (`is_read`); no notification is ever inserted by the MCP server.
- "`delete_transfer` and `delete_expense` are destructive: they reverse financial impact and recalculate the affected members' balances" — `delete_transfer` does recalculate (`transfer_tools.py:247`), but `delete_expense` (`_expense_cancel.py:139-170`) only deletes the cash-out, line items and splits and commits; it performs no balance recalculation.
- "Balances change only on close/approve, never on create" — `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` all call `services.balance.recalculate`, so balances change outside close/approve as well.

## mcp/courtpay_mcp/utils/EGM.md

- "`parse_iso_datetime(value)` ... returns `None` for `None` or empty input" and the invariant "`None` and the empty string both map to `None` rather than raising" are false. `datetime_utils.parse_iso_datetime` special-cases only `None`; for `""` the first `datetime.fromisoformat("")` raises `ValueError`, the `except` branch retries `datetime.fromisoformat("".replace("Z", "+00:00"))`, which raises `ValueError` again and propagates. Verified live: `parse_iso_datetime("")` raises `ValueError: Invalid isoformat string: ''`, not `None`.

## EGM.md

No drift detected.

## frontend/EGM.md

No drift detected.
