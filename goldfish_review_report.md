# Goldfish Annotated Review Report

Status: resolved

**Target:** the 146 EGM contract files (`EGM.md`) carrying drift findings, across `backend/`, `frontend/` and `mcp/`
**LineRange:** full file (each finding's affected range is cited per block)
**FindingsList:** `2026-10-26_DRIFT_REPORT.md` — 233 findings across 146 contracts

### [Issue 1] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 42-44](backend/EGM.md#L42-L44) (Invariants)
*   **Discrepancy Description:** "Every domain row carries a `tenant_id`" is not true of the codebase: `users` (`models/user.py`), `user_api_keys` (`models/agents.py`), `password_reset_tokens` (`models/password_reset_token.py`) and `telegram_link_tokens` (`models/tenant_telegram_group.py`) have no `tenant_id` column.
*   **Rationale:** `users` (`models/user.py`), `user_api_keys` (`models/agents.py`), `password_reset_tokens` (`models/password_reset_token.py`) and `telegram_link_tokens` (`models/tenant_telegram_group.py`) have no `tenant_id` column.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed against the source: `models/user.py:10-12` (`users`) has no `tenant_id`; `models/agents.py:14-19` (`user_api_keys`) has none; `models/password_reset_token.py:10-22` (`password_reset_tokens`) has none. Two corrections to the drift rationale: the table `telegram_link_tokens` lives in `models/agents.py:65-70` and **does** carry `tenant_id` (`agents.py:68`); the table in `models/tenant_telegram_group.py` is `tenant_group_link_tokens` (`:50-67`) and it also carries `tenant_id` (`:52`). The `users` table cannot carry a `tenant_id`: a user may belong to several tenants — `courtpay/shared/EGM.md:66-70` states that "a real-user token that carries no `tenant_id` claim at all is accepted (a multi-tenant user)", and `courtpay/auth/jwt.py:31-36` mints the JWT with `sub=user_id` only. Adding a `tenant_id` column to `users` would therefore break the multi-tenant user model. The security guarantee the invariant exists to express — "a record from another tenant is not found rather than served" — is upheld by the code; only the enumeration of which tables carry the column is wrong. The fix is to correct the contract's wording, keeping the isolation guarantee explicit.
*   ***Proposed Edit:***
    *   Location: backend/EGM.md — Invariants, the multi-tenancy bullet (lines 42-44)
    *   Change: replace the bullet with
        ```
        - **Multi-tenancy is enforced by dependency, not by ad-hoc checks.** Every
          tenant-scoped domain row carries a `tenant_id`, and every lookup is scoped
          to it. A record from another tenant is not found rather than served. The
          account-level tables (`users`, `user_api_keys`,
          `password_reset_tokens`) are keyed by `user_id` and are deliberately not
          tenant-scoped — one user may belong to several tenants — and child rows
          (`cash_out_line_items`, `cash_out_line_splits`, `cash_out_notes`,
          `event_votes`) inherit their tenant through their parent.
        ```

### [Issue 2] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 69-70](backend/EGM.md#L69-L70) (Side Effects)
*   **Discrepancy Description:** "Redis — the JWT refresh-token denylist, the rate-limit windows, the lockout counter and the debt-summary cache": the registration send/resend rate-limit windows are *process-local* (`courtpay/middleware/register_rate_limit.py` keeps them in an in-process dict); Redis only backs the join limiter, the ghost lockout counter and the debt-summary cache.
*   **Rationale:** the registration send/resend rate-limit windows are *process-local* (`courtpay/middleware/register_rate_limit.py` keeps them in an in-process dict); Redis only backs the join limiter, the ghost lockout counter and the debt-summary cache.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/middleware/register_rate_limit.py:25-57` keeps the send/resend windows in an in-process `dict` guarded by a `threading.Lock`; `courtpay/middleware/EGM.md:5-9,25-27` already documents that design. The drift's closing clause is inaccurate — Redis also backs the *ghost-login* windows, not only the lockout counter: `courtpay/routers/auth.py:218` injects `RedisCacheService(strict=True)` into `GhostLoginService`, and `courtpay/services/auth/ghost_login.py:104-147` stores the per-(member,ip) and per-tenant sliding windows in that cache alongside the lockout counter; the join limiter is Redis-backed at `courtpay/services/tenants/routes.py:172-176`. The contract sentence is therefore accurate for every Redis-backed limiter and misleading only in that it does not distinguish the process-local registration limiter. Correcting the contract is the right side of the fix — the process-local design of the registration limiter is deliberate and separately documented in `courtpay/middleware/EGM.md`, and moving it to Redis would be a behavioural change beyond a doc-drift fix.
*   ***Proposed Edit:***
    *   Location: backend/EGM.md — Side Effects, the Redis bullet (lines 69-70)
    *   Change: replace the bullet with
        ```
        - **Redis** — the JWT refresh-token denylist, the ghost-login rate-limit
          windows and lockout counter, the tenant-join limiter and the
          debt-summary cache. It is also the ARQ broker. The registration
          send/resend limiter is *not* Redis-backed: it is process-local
          (see `courtpay/middleware/EGM.md`).
        ```

### [Issue 3] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 75-76](backend/EGM.md#L75-L76) (Side Effects)
*   **Discrepancy Description:** "the optional stdout log of verification codes in dev": the code is emitted with `logger.info` in `services/auth/cleanup.py` (standard logging → stderr), not printed to stdout.
*   **Rationale:** the code is emitted with `logger.info` in `services/auth/cleanup.py` (standard logging → stderr), not printed to stdout.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/cleanup.py:34-37` and `courtpay/services/auth/verification_codes.py:29-38` both emit through `logger.info` (`logging.getLogger(__name__)`), never `print`. The contract is the artifact that is wrong about the mechanism, and the same wording recurs in `backend/courtpay/routers/EGM.md:85-86` (Issue 13). The destination stream is decided by the process' logging configuration, not by the call site, so the contract should name the log rather than a stream. The observable behaviour — the code reaching the container log that `backend/e2e/support.py:362-397` scrapes — is unaffected.
*   ***Proposed Edit:***
    *   Location: backend/EGM.md — Side Effects, the filesystem bullet (lines 75-76)
    *   Change: replace the bullet with
        ```
        - **The filesystem** — the Alembic revision chain and the `.env` file. The
          application log is not a file, but note that the dev-only
          `EMAIL_LOG_CODES` switch writes verification codes to the log
          (`logger.info`), not to stdout.
        ```

### [Issue 4] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 20-20](backend/EGM.md#L20-L20) (Interface — Local symbols)
*   **Discrepancy Description:** "`run_tests.py` … prints its output, and exits with the subprocess's return code": the script prints stdout always but prints stderr only when the return code is non-zero, and it calls `sys.exit(result.returncode)` only on failure (success exits 0 implicitly).
*   **Rationale:** the script prints stdout always but prints stderr only when the return code is non-zero, and it calls `sys.exit(result.returncode)` only on failure (success exits 0 implicitly).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed against `backend/run_tests.py:7-16`: `print(result.stdout)` is unconditional, the `STDERR:` print and `sys.exit(result.returncode)` are inside `if result.returncode != 0`. The drift's exit-code clause is wrong — the script's observable exit status equals the subprocess's return code in both branches (on success the return code is 0 and the script falls through to exit 0), so that half of the contract sentence stands. Only the printing clause is imprecise ("its output" reads as stdout+stderr). Hence a narrowing, not a rewrite.
*   ***Proposed Edit:***
    *   Location: backend/EGM.md — Interface, Local symbols (line 20)
    *   Change: replace the bullet with
        ```
        - `run_tests.py` — a script that runs `python3 -m pytest tests/ -v --tb=short` in a subprocess, prints the subprocess's stdout (and its stderr only when the run fails), and exits with the subprocess's return code.
        ```

### [Issue 5] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 64-68](backend/courtpay/EGM.md#L64-L68) (Invariants)
*   **Discrepancy Description:** The router enumeration ("auth, webhooks, payments, tenants, member archive, members, cash-outs, bank configs, transfers, settlements, notifications, activity, notes, recurring, reports, agents, events and the iCal feed") omits a second mounted router: `main.py:62` mounts `bank_configs.bank_list_router`, which serves `GET /api/bank-list`.
*   **Rationale:** `main.py:62` mounts `bank_configs.bank_list_router`, which serves `GET /api/bank-list`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/main.py:61-62` mounts both `bank_configs.router` and `bank_configs.bank_list_router`; the latter is declared at `courtpay/services/bank_configs/routes.py` with prefix `/api` and serves `GET /api/bank-list` (documented in `backend/courtpay/services/bank_configs/EGM.md:15-16`). The contract's enumeration is presented as the mounted-router list, so the omission is a factual gap in a list the contract claims is complete. The list is descriptive of the code, so the contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/EGM.md — Invariants, the "main.py is the source of truth" bullet (lines 64-68)
    *   Change: replace the bullet with
        ```
        - **`main.py` is the source of truth for the live router surface.** The
          routers are mounted explicitly there: auth, webhooks, payments, tenants,
          member archive, members, cash-outs, bank configs, the bank list,
          transfers, settlements, notifications, activity, notes, recurring,
          reports, agents, events and the iCal feed.
        ```

### [Issue 6] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 15-15](backend/courtpay/auth/EGM.md#L15-L15) (Interface — `jwt.py`)
*   **Discrepancy Description:** `verify_token(token, expected_type: str | None = None)` is wrong on both counts: the real signature is `verify_token(token: str, expected_type: str = "access")` (`auth/jwt.py:136`), so the type claim is *always* checked and `expected_type=None` would make every token fail.
*   **Rationale:** the real signature is `verify_token(token: str, expected_type: str = "access")` (`auth/jwt.py:136`), so the type claim is *always* checked and `expected_type=None` would make every token fail.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/auth/jwt.py:136-145` — `def verify_token(token: str, expected_type: str = "access")`, and `jwt.py:143-144` raises `InvalidTokenError` whenever `payload.get("type") != expected_type`. There is no `None` path. The contract's parenthetical "(optionally) the `type` claim" is materially false about a token-confusion control: a caller following it would believe a token's `type` claim can go unchecked, and would in fact have every token rejected. The implementation is the correct, stricter behaviour, so the contract is what must change.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/auth/EGM.md — Interface, `jwt.py` (line 15)
    *   Change: replace the bullet with
        ```
        - `verify_token(token: str, expected_type: str = "access") -> dict` — Verify signature and expiry, and require the token's `type` claim to equal `expected_type`; a mismatch raises `InvalidTokenError`. The type claim is always checked.
        ```

### [Issue 7] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 19-19](backend/courtpay/auth/EGM.md#L19-L19) (Interface — `jwt.py`)
*   **Discrepancy Description:** `ghost_member_id_from_token(payload: dict) -> uuid.UUID | None` takes a decoded payload in the contract, but the real function takes the raw token string: `ghost_member_id_from_token(token: str | None)` (`auth/jwt.py:148`).
*   **Rationale:** the real function takes the raw token string: `ghost_member_id_from_token(token: str | None)` (`auth/jwt.py:148`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/auth/jwt.py:148-176` — `def ghost_member_id_from_token(token: str | None) -> uuid.UUID | None`, which internally calls `verify_token(token, expected_type="access")` (`:165`) and returns `None` for anything that does not verify. A caller following the contract and passing a decoded payload would hit `jwt.decode(dict)` inside the `try` at `jwt.py:164-167`, the exception would be swallowed, and the function would return `None` — silently disabling the ghost-row merge the registration flow depends on. The contract's description of the parameter is simply wrong; the implementation is correct and unchanged.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/auth/EGM.md — Interface, `jwt.py` (line 19)
    *   Change: replace the bullet with
        ```
        - `ghost_member_id_from_token(token: str | None) -> uuid.UUID | None` — The member id a ghost access token proves, when it is one. It verifies the raw token itself and returns `None` for anything that is not a ghost token. It is the proof a registration flow uses to merge a ghost row.
        ```

### [Issue 8] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 16-16](backend/courtpay/auth/EGM.md#L16-L16) (Interface — `jwt.py`)
*   **Discrepancy Description:** `revoke_refresh_token(token: str)` — the parameter is named `refresh_token` (`auth/jwt.py:110`).
*   **Rationale:** the parameter is named `refresh_token` (`auth/jwt.py:110`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/auth/jwt.py:110` — `def revoke_refresh_token(refresh_token: str) -> None:`. The contract's parameter name is wrong. Purely cosmetic (the parameter is positional in every call site), so the contract is corrected and no code changes.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/auth/EGM.md — Interface, `jwt.py` (line 16)
    *   Change: replace the bullet with
        ```
        - `revoke_refresh_token(refresh_token: str) -> None` — Synchronous entry point that schedules the async denylist write. Safe to call from a sync context such as a FastAPI handler.
        ```

### [Issue 9] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 5-9](backend/courtpay/middleware/EGM.md#L5-L9) (Overview)
*   **Discrepancy Description:** The Overview scopes the limiter to "the registration surface" and the Side Effects say "The registration route calls these helpers synchronously", but `check_resend_code` is also called by the member PIN-code endpoint (`services/members/members.py:272-274`), which is not part of the registration surface.
*   **Rationale:** but `check_resend_code` is also called by the member PIN-code endpoint (`services/members/members.py:272-274`), which is not part of the registration surface.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/members/members.py:271-278` imports `check_resend_code` from `courtpay/middleware/register_rate_limit.py` and calls it on the `POST /api/tenants/{tenant_id}/members/me/pin/code` path, returning 429 `rate_limited`. The contract's Overview and Side Effects (lines 5-9 and 38-39) both describe the middleware as registration-only. The sharing is deliberate in the code (one `resend_code` bucket keyed by email) and the middleware module's own docstring (`register_rate_limit.py:1-7`) still says "exposed only to the registration endpoint", so the whole family of statements is stale. The contract is the side to correct; the invariant to preserve is that the limiter stays process-local.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/middleware/EGM.md — Overview (lines 5-9) and Side Effects (lines 36-39)
    *   Change: replace the Overview paragraph with
        ```
        Process-local rate limiting for the registration surface and the
        member PIN-code endpoint. The limiter is a sliding-window counter keyed
        by `(action, key)`; it is deliberately *not* a FastAPI middleware class
        but a service object that the routers call directly, because those code
        paths need an action-scoped bucket rather than a per-path one.
        ```
        and replace the Side Effects bullet "The registration route calls these helpers synchronously from the request path." with
        ```
        - The registration router and the member PIN-code route
          (`POST /api/tenants/{tenant_id}/members/me/pin/code`) call these
          helpers synchronously from the request path; the `resend_code` bucket
          is shared by both.
        ```

### [Issue 10] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 32-32](backend/courtpay/models/EGM.md#L32-L32) (Interface — Model modules and their tables)
*   **Discrepancy Description:** "The models package … re-exports only `Base` and `BaseMixin`" holds, but the module/table table omits a second table declared by a listed module: `models/settlement.py` also defines the association table `settlement_batch_transfers` (`models/settlement.py:14`), which is absent from the table list.
*   **Rationale:** `models/settlement.py` also defines the association table `settlement_batch_transfers` (`models/settlement.py:14`), which is absent from the table list.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/models/settlement.py:14-27` declares `settlement_batch_transfers = Table("settlement_batch_transfers", Base.metadata, ...)` — a many-to-many join table between `settlement_batches` and `transfers`, mapped at `settlement.py:70` as the `transfers` relationship's `secondary`. The table list in the contract is a description of the schema, so the contract is the side to correct; the model needs no change.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/models/EGM.md — Interface, the model/table table (line 32)
    *   Change: replace the row with
        ```
        | `settlement.py` | `SettlementBatch`, `settlement_batch_transfers` (association table) | `settlement_batches`, `settlement_batch_transfers` |
        ```

### [Issue 11] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 61-62](backend/courtpay/models/EGM.md#L61-L62) (Invariants)
*   **Discrepancy Description:** The invariant "`Transfer.paid_amount` never exceeds `Transfer.amount`" is not enforced anywhere: there is no DB constraint, and `TransferUpdatesMixin._apply_transfer_amount` (`services/transfers/updates.py:103-112`) lowers `transfer.amount` while leaving `paid_amount` untouched for a `partially_paid` transfer, so a 50 000-paid / 100 000-amount transfer can be edited down to 100 and end up with `paid_amount > amount` (and a negative `remaining_amount`).
*   **Rationale:** there is no DB constraint, and `TransferUpdatesMixin._apply_transfer_amount` (`services/transfers/updates.py:103-112`) lowers `transfer.amount` while leaving `paid_amount` untouched for a `partially_paid` transfer, so a 50 000-paid / 100 000-amount transfer can be edited down to 100 and end up with `paid_amount > amount` (and a negative `remaining_amount`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/transfers/updates.py:103-112` sets `transfer.amount = amount` and only re-derives `paid_amount` when `transfer.status == "completed"`; there is no guard against `amount < paid_amount` for a `partially_paid`/`progressing` transfer, and no DB-level check (the `transfers` columns are plain `Integer`, `courtpay/models/transfer.py:27-30`). The consequence is real money drift: `courtpay/models/transfer.py:37-39` computes `remaining_amount = amount - paid_amount`, and `courtpay/services/members/balance.py:38,49,70` sums `amount - paid_amount` into member balances — a negative remainder credits the wrong side. This is a true and useful invariant that the code violates, so the contract is left as-is and the code is what changes; the check belongs where both fields have been applied so that a simultaneous `status="completed"` (which re-derives `paid_amount`) is not rejected.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/transfers/updates.py — `TransferUpdatesMixin._apply_transfer_changes` (lines 70-85)
    *   Change: append the invariant check to the end of `_apply_transfer_changes`:
        ```python
                if status is not None:
                    self._apply_transfer_status(transfer, status)

                # `remaining_amount` is `amount - paid_amount`; a paid amount
                # above the total would make the remainder negative and
                # corrupt the member balances that sum it.
                if transfer.paid_amount > transfer.amount:
                    raise ValueError(
                        "Transfer amount cannot be lower than the amount already paid"
                    )
        ```

### [Issue 12] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 57-60](backend/courtpay/routers/EGM.md#L57-L60) (Invariants)
*   **Discrepancy Description:** "The registration flow never discloses account existence" contradicts the code: `VerificationCodesMixin.verify_code` calls `_assert_claimable(existing)` *before* any code check (`services/auth/verification_codes.py:229-230`), and that helper raises `EmailAlreadyRegisteredError` purely because `existing.email_verified_at is not None` (`:335-336`). Any request naming a verified account's address gets the `email_taken` discriminator without presenting any code.
*   **Rationale:** `VerificationCodesMixin.verify_code` calls `_assert_claimable(existing)` *before* any code check (`services/auth/verification_codes.py:229-230`), and that helper raises `EmailAlreadyRegisteredError` purely because `existing.email_verified_at is not None` (`:335-336`). Any request naming a verified account's address gets the `email_taken` discriminator without presenting any code.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/verification_codes.py:229-230` calls `self._assert_claimable(existing)` before `_hash_code`/`_claim_and_join`, and `:324-336` raises `EmailAlreadyRegisteredError` solely on `existing.email_verified_at is not None`; `courtpay/routers/registration.py:128-133` maps it to HTTP 401 `email_taken`. The disclosure is deliberate product behaviour, not an accident: the frontend branches on that exact discriminator to route an already-verified user to the app (`frontend/app/(app)/verify-email/page.tsx:99`, `frontend/app/(app)/register/page.tsx:218`), and `backend/courtpay/services/auth/errors.py:39-43` documents the same discriminator. Since the flow is intentionally disclosing for *verified* addresses and the frontend depends on it, changing the code would break a shipped user journey; the contract's blanket "never discloses account existence" is what is wrong. The fix narrows the invariant to the guarantee the code actually provides — an unverified or unknown address is indistinguishable — while keeping the disclosure explicit rather than hiding it.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/routers/EGM.md — Invariants, the registration bullet (lines 57-60)
    *   Change: replace the bullet with
        ```
        - **The registration flow does not disclose whether an address is
          registered.** `send-code` always answers 202, and the error
          discriminators (`code_invalid`, `code_expired`, `rate_limited`,
          `email_taken`) are stable strings a frontend can branch on without
          parsing free text. An unknown address and an unverified account are
          indistinguishable (`code_invalid` / `code_expired`); the one
          exception is an address whose account is already **verified**, which
          answers `email_taken` so the client can send that user to the app.
        ```

### [Issue 13] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 85-86](backend/courtpay/routers/EGM.md#L85-L86) (Side Effects)
*   **Discrepancy Description:** "Logs the plaintext verification code to stdout when `EMAIL_LOG_CODES` is enabled" — the code is logged through `logger.info` (`services/auth/cleanup.py`), not to stdout.
*   **Rationale:** the code is logged through `logger.info` (`services/auth/cleanup.py`), not to stdout.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/cleanup.py:34-37` and `courtpay/services/auth/verification_codes.py:29-38` emit via `logger.info`; neither uses `print`. Same stale wording as `backend/EGM.md:75-76` (Issue 3). The contract is corrected; the logging call sites and the dev-only `EMAIL_LOG_CODES` gate are unchanged.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/routers/EGM.md — Side Effects (lines 85-86)
    *   Change: replace the bullet with
        ```
        - Writes the plaintext verification code to the application log
          (`logger.info`) when `EMAIL_LOG_CODES` is enabled — dev/test only,
          never in production.
        ```

### [Issue 14] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 29-29](backend/courtpay/schemas/EGM.md#L29-L29) (Interface — `cash_out.py`)
*   **Discrepancy Description:** "`CashOutLineItemCreate` — with `validate_participants` (a line item's participants must be a non-empty subset of the cash-out's participants)" — the validator only enforces non-empty and no-duplicates (`schemas/cash_out.py:18-27`); there is no cash-out-level participant set to be a subset of.
*   **Rationale:** the validator only enforces non-empty and no-duplicates (`schemas/cash_out.py:18-27`); there is no cash-out-level participant set to be a subset of.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/schemas/cash_out.py:17-27` — `validate_participants` raises only for an empty list and for duplicate ids. No cash-out-level participant list exists: `CashOutCreate` (`:54-70`) has fields `paid_by`, `title`, `category`, `discount_amount`, `line_items`, `notes` only. The guarantee the contract gestures at is real but enforced one layer up and on a different axis: `courtpay/services/cash_outs/validation.py:44-53,175-186` requires every referenced member to be an active member of the tenant, and `:143-168` requires each line item's split configuration to cover exactly that line item's participants. The contract is describing a rule at the wrong layer with the wrong subject, so the contract is what changes.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/schemas/EGM.md — Interface, `cash_out.py` (line 29)
    *   Change: replace the bullet with
        ```
        - `CashOutLineItemCreate` — with `validate_participants` (a line item must name at least one participant, and no participant twice). The schema does not check that a participant belongs to the tenant; the cash-out service does.
        ```

### [Issue 15] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 96-98](backend/courtpay/schemas/EGM.md#L96-L98) (Invariants)
*   **Discrepancy Description:** "`CashOutCreate` rejects a draft whose line-item participants are not a subset of the cash-out's participants; `CashOutValidateResponse` reports the same class of problem without writing." — `CashOutCreate` has no participant field at all (only `paid_by`, `title`, `category`, `discount_amount`, `line_items`, `notes`; `schemas/cash_out.py:55-70`) and its `validate_line_items` only requires at least one line item (`:63-70`).
*   **Rationale:** `CashOutCreate` has no participant field at all (only `paid_by`, `title`, `category`, `discount_amount`, `line_items`, `notes`; `schemas/cash_out.py:55-70`) and its `validate_line_items` only requires at least one line item (`:63-70`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/schemas/cash_out.py:54-70` — `CashOutCreate` has no participant field, and its only validator (`:63-70`) requires a non-empty `line_items` list. The "same class of problem" half of the sentence is right in spirit — the dry-run does report the tenant-membership problem without writing (`courtpay/services/cash_outs/validation.py:37-53` collects the errors, and `courtpay/services/cash_outs/lifecycle.py` exposes the validate endpoint) — but the problem it reports is "participant is not a member of this tenant", not "participant is not a subset of the cash-out's participants". The invariant as written describes a check that cannot exist at this layer, so the contract is corrected to name the real rule and to keep the dry-run statement.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/schemas/EGM.md — Invariants (lines 96-98)
    *   Change: replace the bullet with
        ```
        - `CashOutCreate` requires at least one line item and takes no participant
          list of its own; the cash-out service rejects a draft whose line-item
          participants are not active members of the tenant, and
          `CashOutValidateResponse` reports that same class of problem without
          writing.
        ```

### [Issue 16] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 39-42](backend/courtpay/services/EGM.md#L39-L42) (Invariants)
*   **Discrepancy Description:** "Domain packages do not import each other's internals. Where one domain needs another, it goes through a *port* module that resolves the other service on demand — `cash_outs/port.py`, `settlements/port.py`, `transfers/port.py`" is violated broadly: `services/members/balance.py` is imported directly by `cash_outs/lifecycle.py`, `cash_outs/updates.py`, `payments/payment_webhooks.py`, `payments/reviews.py`, `settlements/batches.py`, `settlements/net_settlement.py`, `transfers/service.py` and `transfers/recalculate.py`; `settlements/net_settlement.py` imports `debt_calculation.service.DebtCalculationService` directly; `bank_configs/{routes,service}.py` import `payments.bankqr.BANK_LIST`; `cash_outs/transfers.py` and `settlements/bank.py` import `payments.bankqr.build_bank_qr_payload`; `events/conversion.py` imports `cash_outs.service.CashOutService` directly, bypassing `cash_outs/port.py`; `members/members.py` imports `auth.pin_code` / `auth.pin_reset`; `tenants/{service,routes}.py` import `auth.errors.PinRequiredError`; `auth/{service,verification_service,verification_oauth}.py` import `tenants.service.TenantService`; and `recurring/service.py` imports `cash_outs.{custom_split,equal_split,percentage_split,split_normalization}` directly.
*   **Rationale:** `services/members/balance.py` is imported directly by `cash_outs/lifecycle.py`, `cash_outs/updates.py`, `payments/payment_webhooks.py`, `payments/reviews.py`, `settlements/batches.py`, `settlements/net_settlement.py`, `transfers/service.py` and `transfers/recalculate.py`; `settlements/net_settlement.py` imports `debt_calculation.service.DebtCalculationService` directly; `bank_configs/{routes,service}.py` import `payments.bankqr.BANK_LIST`; `cash_outs/transfers.py` and `settlements/bank.py` import `payments.bankqr.build_bank_qr_payload`; `events/conversion.py` imports `cash_outs.service.CashOutService` directly, bypassing `cash_outs/port.py`; `members/members.py` imports `auth.pin_code` / `auth.pin_reset`; `tenants/{service,routes}.py` import `auth.errors.PinRequiredError`; `auth/{service,verification_service,verification_oauth}.py` import `tenants.service.TenantService`; and `recurring/service.py` imports `cash_outs.{custom_split,equal_split,percentage_split,split_normalization}` directly.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Partly confirmed. I verified each cited import site: `courtpay/services/cash_outs/lifecycle.py:9`, `cash_outs/updates.py:7`, `payments/payment_webhooks.py:18`, `payments/reviews.py:10`, `settlements/batches.py:15`, `settlements/net_settlement.py:12`, `transfers/service.py:23`, `transfers/recalculate.py:26` and `transfers/summary.py:127` all import `courtpay.services.members.balance` directly; `settlements/net_settlement.py` imports `debt_calculation.service`; `bank_configs/service.py:14` and `bank_configs/routes.py:16` import `payments.bankqr`; `events/conversion.py:20` imports `cash_outs.service` directly although `cash_outs/port.py` exists for exactly that purpose; `auth/verification_service.py:34` and `auth/verification_oauth.py:15` import `tenants.service`; `members/members.py:18-19` imports `auth.pin_code`/`auth.pin_reset`. However, the import list in the drift rationale is materially wrong in one respect: `tenants/{service,routes}.py` do **not** import `auth.errors.PinRequiredError` — `courtpay/services/auth/errors.py:1-3` states the errors live in their own module precisely so that "the auth and tenant services can both raise `PinRequiredError` without an import cycle". The genuine defects here are (i) `events/conversion.py` bypassing the port that exists for it, and (ii) the blanket "do not import each other's internals" wording, which no longer describes the codebase: cross-domain imports of *stateless leaf* modules (balance arithmetic, split strategies, the static bank list) cannot create a cycle and are harmless, while the ports exist to break the three service-level cycles (recurring→cash-outs, transfers→settlements, cash-outs→transfers). Retrofitting ports onto every leaf import would be a large refactor of working code; the contract is therefore narrowed to the rule the code actually keeps, and the one place where the port convention is genuinely bypassed is fixed in code.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/EGM.md — Invariants, the ports bullet (lines 39-42)
    *   Change: replace the bullet with
        ```
        - **Domain packages do not import each other's *services* directly.** Where
          one domain needs another domain's service, it goes through a *port*
          module that resolves the other service on demand — `cash_outs/port.py`,
          `settlements/port.py`, `transfers/port.py` — which keeps the three
          service-level cycles out of the import graph. Importing a stateless
          helper module from another domain (balance arithmetic, the split
          strategies, the static bank list) is not a port case.
        ```
        and, in the same file, replace `courtpay/services/events/conversion.py:20`
        with
        ```python
        from courtpay.services.cash_outs.port import new_cash_out_service
        ```
        and its call site at `courtpay/services/events/conversion.py:273` with
        ```python
            cash_out_service = new_cash_out_service(db)
        ```

### [Issue 17] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 43-46](backend/courtpay/services/EGM.md#L43-L46) (Invariants)
*   **Discrepancy Description:** "The audit taxonomy is centralised here. Callers go through `write_activity`" — `write_activity` is called from exactly one place (`services/events/ical_routes.py:87`); the `_EVENT_ENTITY` entries `pin.changed` and `pin.reset` are never emitted. PIN changes are written by `services/auth/pin_reset.py` straight to `courtpay.shared.activity.log_activity` with the actions `"pin_set"` / `"pin_reset"` (`:66`, `:116-120`), i.e. outside the dot-notation taxonomy the contract declares.
*   **Rationale:** `write_activity` is called from exactly one place (`services/events/ical_routes.py:87`); the `_EVENT_ENTITY` entries `pin.changed` and `pin.reset` are never emitted. PIN changes are written by `services/auth/pin_reset.py` straight to `courtpay.shared.activity.log_activity` with the actions `"pin_set"` / `"pin_reset"` (`:66`, `:116-120`), i.e. outside the dot-notation taxonomy the contract declares.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/activity_log.py:31-69` defines `write_activity`; the only call site in the tree is `courtpay/services/events/ical_routes.py:87` (share-token rotation). `courtpay/services/auth/pin_reset.py:23` imports `log_activity` from `courtpay.shared.activity` and writes at `:116-127` with `action=action`, where `action` is `"pin_reset"` (`:66`) or the `set_pin` default `"pin_set"` (`:79`) — so the map entries `pin.changed`/`pin.reset` at `courtpay/services/activity_log.py:25-26` are dead. The contract is the side to correct: the useful invariant (audit rows are appended, never committed, and the `entity_type` is derived from a name rather than repeated at each call site) is upheld by `write_activity` and by `courtpay/shared/activity.py:8-42`; what is false is the claim that *all* callers go through it. Aligning the code instead would rename the persisted `action` values — `backend/tests/test_admin_pin_reset.py:269` asserts `ActivityLog.action == "pin_reset"`, and the frontend's label/filter vocabulary (`frontend/components/activity/ActivityEntry.tsx:11-15`) is keyed on the dot-notation names the backend does *not* write for member archive/restore (`courtpay/services/members/service.py:295,341` write `"archived"`/`"restored"`). Renaming those is a coordinated change across the backend, the tests and the frontend and belongs in its own task, not in a doc-drift fix.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/EGM.md — Invariants, the audit-taxonomy bullet (lines 43-46)
    *   Change: replace the bullet with
        ```
        - **The dot-notation audit taxonomy lives here.** `write_activity` is the
          only writer that derives `entity_type` from an event name via
          `_EVENT_ENTITY`; today the share-token rotation
          (`services/events/ical_routes.py`) is its sole caller. Other domains
          write their audit rows through `courtpay.shared.activity.log_activity`
          with their own action names, and append them without committing, so the
          caller's session owns the transaction.
        ```

### [Issue 18] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 21-26](backend/courtpay/services/agents/EGM.md#L21-L26) (Interface — `service.py`)
*   **Discrepancy Description:** `get_session(...)` and `update_session(...)` cannot work as documented: both call `self.repo.get(session_id)` (`services/agents/service.py:52`, `:58`), but `SQLAlchemyRepository` (`shared/repository.py:25-63`) exposes only `get_by_id`, `get_all`, `create`, `update`, `delete`, `get_paginated` — there is no `get`. Both paths raise `AttributeError` (HTTP 500) instead of returning the session described in the contract.
*   **Rationale:** both call `self.repo.get(session_id)` (`services/agents/service.py:52`, `:58`), but `SQLAlchemyRepository` (`shared/repository.py:25-63`) exposes only `get_by_id`, `get_all`, `create`, `update`, `delete`, `get_paginated` — there is no `get`. Both paths raise `AttributeError` (HTTP 500) instead of returning the session described in the contract.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/shared/repository.py:24-80` defines `SQLAlchemyRepository` with `get_by_id` (`:29`), `get_all` (`:33`), `create` (`:40`), `update` (`:46`), `delete` (`:55`) and `get_paginated` (`:63`) — there is no `get` attribute. `courtpay/services/agents/service.py:52` (`return await self.repo.get(session_id)`) and `:58` (`session = await self.repo.get(session_id)`) therefore raise `AttributeError` at call time. The blast radius is the whole documented per-session API: `courtpay/services/agents/routes.py:53` and `:70` and `:87` all call `svc.get_session(...)` for the tenant/member ownership check, so `GET`, `PATCH` and `DELETE /api/t/{tenant_id}/agents/sessions/{session_id}` all 500. The contract is correct and the code is what changes.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/agents/service.py — `AgentService.get_session` (line 52) and `AgentService.update_session` (line 58)
    *   Change: replace the two call sites with the repository's real accessor:
        ```python
            async def get_session(self, session_id: uuid.UUID) -> Optional[AgentSession]:
                """Get a single chat session by ID."""
                return await self.repo.get_by_id(session_id)

            async def update_session(
                self, session_id: uuid.UUID, data: AgentSessionUpdate
            ) -> Optional[AgentSession]:
                """Update session messages or name."""
                session = await self.repo.get_by_id(session_id)
        ```

### [Issue 19] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 119-121](backend/courtpay/services/auth/EGM.md#L119-L121) (Invariants)
*   **Discrepancy Description:** "`EmailAlreadyRegisteredError` is raised only once the caller has actually exhausted a code the service issued — the attacker must already hold one" is false: `_assert_claimable` raises it from the user row alone (`services/auth/verification_codes.py:335-336`), before the submitted code is ever compared.
*   **Rationale:** `_assert_claimable` raises it from the user row alone (`services/auth/verification_codes.py:335-336`), before the submitted code is ever compared.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/verification_codes.py:229-230` calls `self._assert_claimable(existing)` before any code comparison, and `:324-336` raises `EmailAlreadyRegisteredError` solely on `existing.email_verified_at is not None`. The "the attacker must already hold one" clause is therefore materially false as an anti-enumeration guarantee. The behaviour itself is the product's (the frontend routes an already-verified user to the app — `frontend/app/(app)/verify-email/page.tsx:99`), so the contract is what changes; the sibling contract `backend/courtpay/routers/EGM.md:57-60` is narrowed in Issue 12 in the same terms. The same false claim also appears in the source docstring at `courtpay/services/auth/errors.py:39-43` ("The attacker can't enumerate: they must already hold a code that the service issued, then exhausted it, before reaching this path"), which should be corrected in the same pass.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/auth/EGM.md — Invariants, the already-verified-email bullet (lines 119-121)
    *   Change: replace the bullet with
        ```
        - **An already-verified email cannot be claimed.** `EmailAlreadyRegisteredError`
          is raised from the user row alone — before the submitted code is
          compared — so it discloses that the address belongs to a *verified*
          account. An unknown address and an unverified account are
          indistinguishable to the caller.
        ```
        and, in the same pass, replace the `EmailAlreadyRegisteredError` docstring in `backend/courtpay/services/auth/errors.py:39-43` with
        ```python
        class EmailAlreadyRegisteredError(Exception):
            """Raised by verify-code when the email already belongs to a
            verified user. HTTP 401 with discriminator ``email_taken``. The
            check runs on the user row before the submitted code is compared, so
            the discriminator does disclose that the address is a verified
            account; the frontend uses it to route that user to the app."""
        ```

### [Issue 20] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 51-58](backend/courtpay/services/auth/EGM.md#L51-L58) (Interface — `errors.py`)
*   **Discrepancy Description:** `CodeRateLimitedError` and `EmailNotVerifiedError` are listed as members of the error taxonomy (HTTP 429 `rate_limited`, HTTP 403 `email_not_verified`), but neither class is raised or imported anywhere outside `services/auth/errors.py` — the rate limit is enforced by the HTTP layer (`routers/registration.py`, `courtpay/dependencies.py`), so the contract describes two dead error classes.
*   **Rationale:** neither class is raised or imported anywhere outside `services/auth/errors.py` — the rate limit is enforced by the HTTP layer (`routers/registration.py`, `courtpay/dependencies.py`), so the contract describes two dead error classes.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/errors.py:16-20` (`EmailNotVerifiedError`) and `:34-36` (`CodeRateLimitedError`) are defined and never raised; the only importers outside the module are the tests (`backend/tests/test_email_verification.py:37,39,544,546`), which assert the classes are distinct rather than exercising them. The 429 `rate_limited` is raised as an `HTTPException` in `courtpay/routers/registration.py:52-55` and `:207-210`, and the 403 `email_not_verified` in `courtpay/dependencies.py:26-33` — the HTTP statuses the contract promises are real, only the *classes* are unused. Deleting the classes would break `backend/tests/test_email_verification.py:37,39`, so the contract is the side to correct: it should stop presenting them as live members of the taxonomy.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/auth/EGM.md — Interface, `errors.py` (lines 54 and 57)
    *   Change: replace the two bullets with
        ```
        - `EmailNotVerifiedError` — declared but not raised: the 403 `email_not_verified` is produced directly by the `requires_verified_email` dependency in `courtpay/dependencies.py`.
        ```
        and
        ```
        - `CodeRateLimitedError` — declared but not raised: the 429 `rate_limited` is produced directly by the registration router, which checks the process-local bucket before the service is called.
        ```

### [Issue 21] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 69-69](backend/courtpay/services/auth/EGM.md#L69-L69) (Interface — `ghost_login.py`)
*   **Discrepancy Description:** `verify_member_auth_version(payload, member)` — the real signature is `verify_member_auth_version(payload: dict, db: AsyncSession)` (`services/auth/ghost_login.py:150`); it re-reads the member row from the session, it does not take a member object.
*   **Rationale:** the real signature is `verify_member_auth_version(payload: dict, db: AsyncSession)` (`services/auth/ghost_login.py:150`); it re-reads the member row from the session, it does not take a member object.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/ghost_login.py:150-166` — `async def verify_member_auth_version(payload: dict, db: AsyncSession) -> None`, which re-reads the member with `SQLAlchemyRepository(TenantMember, db).get_by_id(...)` (`:161-162`) and raises when `member.auth_version != claimed_version`. The contract's parameter list is wrong; the implementation is correct and is the one the callers use (`courtpay/shared/dependencies.py:121` and `:316`).
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/auth/EGM.md — Interface, `ghost_login.py` (line 69)
    *   Change: replace the bullet with
        ```
        - `verify_member_auth_version(payload, db)` — re-read the member row from the session and raise `InvalidTokenError` when a token's `member_auth_version` claim is behind the live row; a no-op when the payload has no `member_id` claim.
        ```

### [Issue 22] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 99-99](backend/courtpay/services/auth/EGM.md#L99-L99) (Interface — `oauth_client.py`)
*   **Discrepancy Description:** `GoogleOAuthClient.is_configured()` is a **property**, not a method: `@property def is_configured(self) -> bool` (`services/auth/oauth_client.py:53-55`); the router uses it without parentheses.
*   **Rationale:** `@property def is_configured(self) -> bool` (`services/auth/oauth_client.py:53-55`); the router uses it without parentheses.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/oauth_client.py:52-55` — `@property def is_configured(self) -> bool:` — and it is consumed as an attribute at `:56` (`if not self.is_configured:`). The sibling entry at `backend/courtpay/services/auth/EGM.md:92` (`EmailSender`) is correct as written: `courtpay/services/auth/email_sender.py:26` is a genuine `async def is_configured(self)`. Only the OAuth entry is wrong, so only that bullet changes.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/auth/EGM.md — Interface, `oauth_client.py` (line 99)
    *   Change: replace the bullet with
        ```
          - `is_configured` — a read-only property, not a method: whether the Google client id/secret are set.
        ```

### [Issue 23] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 45-48](backend/courtpay/services/bank_configs/EGM.md#L45-L48) (Side Effects)
*   **Discrepancy Description:** Side Effects: "Database reads and writes on `bank_configs` through `SQLAlchemyRepository`" — the repository is instantiated (`services/bank_configs/service.py:23`) but never used; every read is a raw `select()` and every write is `session.add` / `session.delete` + `flush` (`:26-27`, `:32-38`, `:64-66`, `:83-84`, `:107-108`).
*   **Rationale:** the repository is instantiated (`services/bank_configs/service.py:23`) but never used; every read is a raw `select()` and every write is `session.add` / `session.delete` + `flush` (`:26-27`, `:32-38`, `:64-66`, `:83-84`, `:107-108`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/bank_configs/service.py:23` creates `self.repo = SQLAlchemyRepository(BankConfig, session)` and never uses it; the reads at `:26-27` and `:32-38` are raw `select()` statements and the writes at `:64-66`, `:83-84` and `:107-108` go through `session.add` / `session.delete` + `flush`. The behaviour (tenant-scoped reads, flush-only writes) is correct and the contract is the description of it, so the contract is corrected. A repository refactor is possible but is a behaviour-affecting rewrite of a working, tenant-scoped service (the repository's `get_by_id`/`delete` are not tenant-scoped), so it does not belong in a doc-drift fix; the unused `self.repo` attribute at `service.py:23` is dead code that can be dropped in the same pass.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/bank_configs/EGM.md — Side Effects (lines 45-48)
    *   Change: replace the bullet with
        ```
        - Database reads and writes on `bank_configs` through direct SQLAlchemy
          `select()` statements and `session.add` / `session.delete` (flush only;
          the caller's session commits).
        ```
        and, in the same pass, drop the unused repository instance in `backend/courtpay/services/bank_configs/service.py:23`:
        ```python
        class BankConfigService:
            """CRUD over BankConfig rows scoped by tenant."""

            def __init__(self, session: AsyncSession):
                self.session = session
        ```

### [Issue 24] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 39-40](backend/courtpay/services/bank_configs/EGM.md#L39-L40) (Invariants)
*   **Discrepancy Description:** "The service raises `ValueError` for an invalid BIN **or a conflict**" — no conflict detection exists in the service; only the invalid-BIN `ValueError` (`:115`) and the missing-row `LookupError` (`:38`) are raised.
*   **Rationale:** no conflict detection exists in the service; only the invalid-BIN `ValueError` (`:115`) and the missing-row `LookupError` (`:38`) are raised.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/bank_configs/service.py:115` raises `ValueError(f"Invalid bank bin code: {bin_code}")` and `:38` raises `LookupError(f"bank config {bank_config_id} not found")`; there is no conflict check anywhere in the file. What the service does on a conflicting default is *resolve* it rather than reject it — `_clear_defaults` (`:117-127`) un-defaults the other rows (called at `:53` and `:79`). The router maps `ValueError` to 400 and `LookupError` to 404 (`courtpay/services/bank_configs/routes.py:56,77,96-98,112`), so the contract's error taxonomy is what needs fixing, not the code.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/bank_configs/EGM.md — Invariants (lines 39-40)
    *   Change: replace the bullet with
        ```
        - The service raises `ValueError` for an invalid BIN and `LookupError` for
          a missing row; the router maps those to HTTP responses. A second
          default bank config is not a conflict — the service clears the previous
          default.
        ```

### [Issue 25] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 36-37](backend/courtpay/services/cache/EGM.md#L36-L37) (Invariants)
*   **Discrepancy Description:** "`expire` is expressed in seconds and is optional; without it the entry does not expire." `InMemoryCacheService.set` ignores `expire` altogether, so an in-memory entry written **with** an expiry never expires either — the two implementations disagree on the parameter.
*   **Rationale:** `InMemoryCacheService.set` ignores `expire` altogether, so an in-memory entry written **with** an expiry never expires either — the two implementations disagree on the parameter.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/cache/service.py:57-58` — `InMemoryCacheService.set` stores the value and drops `expire` on the floor, while `RedisCacheService.set` (`:121-127`) passes it to Redis as `ex=expire`; the protocol documents `expire` as "an optional TTL (in seconds)" (`:29-31`). The `CacheService` protocol is the contract, and the in-memory backend violates it, so the code is what changes. The exposure is real for the dev/test backend: `courtpay/services/auth/pin_reset.py:106-115` writes the ghost-login lockout and rate-limit windows with `expire=1` and `:118-120` with a wildcard key, and under the in-memory backend those counters would live forever instead of lapsing.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/cache/service.py — `InMemoryCacheService` (lines 42-68)
    *   Change: replace the class body with an implementation that honours the protocol's TTL:
        ```python
        class InMemoryCacheService(CacheService):
            """Zero-dependency, thread-safe In-Memory cache for unit/integration testing."""

            def __init__(self):
                self._store: dict[str, str] = {}
                self._expires_at: dict[str, float] = {}

            async def get(self, key: str) -> Any | None:
                self._drop_if_expired(key)
                raw_val = self._store.get(key)
                if raw_val is None:
                    return None
                try:
                    return json.loads(raw_val)
                except json.JSONDecodeError:
                    return raw_val

            async def set(self, key: str, value: Any, expire: int | None = None) -> None:
                self._store[key] = json.dumps(value)
                if expire is None:
                    self._expires_at.pop(key, None)
                else:
                    self._expires_at[key] = time.monotonic() + expire

            async def delete(self, key: str) -> None:
                self._store.pop(key, None)
                self._expires_at.pop(key, None)

            async def clear_pattern(self, pattern: str) -> None:
                # Simplistic wildcard pattern matching for test cleanup
                clean_pattern = pattern.replace("*", "")
                keys_to_remove = [k for k in self._store.keys() if clean_pattern in k]
                for key in keys_to_remove:
                    self._store.pop(key, None)
                    self._expires_at.pop(key, None)

            def _drop_if_expired(self, key: str) -> None:
                deadline = self._expires_at.get(key)
                if deadline is not None and deadline <= time.monotonic():
                    self._store.pop(key, None)
                    self._expires_at.pop(key, None)
        ```
        and add `import time` to the module's imports at the top of the file (next to `import json`).

### [Issue 26] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 78-80](backend/courtpay/services/cash_outs/EGM.md#L78-L80) (Invariants)
*   **Discrepancy Description:** "A cash-out can be edited or deleted only while it is open" — editing is allowed while `status in {"open", "closed"}` (`services/cash_outs/updates.py:19-20`, "Cannot edit cash out that is not open or closed"); only deletion is restricted to `open` (`services/cash_outs/lifecycle.py:241-246`).
*   **Rationale:** editing is allowed while `status in {"open", "closed"}` (`services/cash_outs/updates.py:19-20`, "Cannot edit cash out that is not open or closed"); only deletion is restricted to `open` (`services/cash_outs/lifecycle.py:241-246`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/cash_outs/updates.py:18-20` raises only when the status is neither `open` nor `closed`, so a closed cash-out is editable; deletion is the operation restricted to `open` — `courtpay/services/cash_outs/lifecycle.py:340-346` (`if cash_out.status != "open": raise ValueError("Cannot delete cash out that is not open")`). The drift's line pointer is off by one module: the deletion guard is at `lifecycle.py:345-346`, not `:241-246` (that range is `close()`). The editing-while-closed behaviour is intentional — `updates.py:31-38` re-syncs the settlement transfers after an edit, which only matters once the cash-out is closed — and the contract's own Interface section repeats the wrong rule at `backend/courtpay/services/cash_outs/EGM.md:25`. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/cash_outs/EGM.md — Invariants, the status-machine bullet (lines 78-80) and the Interface entry (line 25)
    *   Change: replace the Invariants bullet with
        ```
        - **The status machine is respected.** A cash-out can be edited while it
          is open or closed — editing a closed one re-syncs its settlement
          transfers — but it can be deleted only while it is open. Closing
          creates the settlement transfers; closing again is not possible.
        ```
        and replace the Interface line
        ```
        - `PATCH /api/tenants/{tenant_id}/cash-outs/{cash_out_id}` → `CashOutResponse` — only while open and by an authorized member.
        ```
        with
        ```
        - `PATCH /api/tenants/{tenant_id}/cash-outs/{cash_out_id}` → `CashOutResponse` — only while open or closed, and by an authorized member.
        ```

### [Issue 27] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 45-46](backend/courtpay/services/events/EGM.md#L45-L46) (Interface — `votes.py`)
*   **Discrepancy Description:** `cast_vote(db, event_id, member_id, vote_kind, ...)` — the real signature is keyword-only and takes the member row, not the id: `cast_vote(db, *, event_id, voter_member: TenantMember, vote_kind="yes")` (`services/events/votes.py:17-23`). Same for `retract_vote(db, event_id, member_id, ...)` → `retract_vote(db, *, event_id, voter_member: TenantMember)` (`:68-73`).
*   **Rationale:** the real signature is keyword-only and takes the member row, not the id: `cast_vote(db, *, event_id, voter_member: TenantMember, vote_kind="yes")` (`services/events/votes.py:17-23`). Same for `retract_vote(db, event_id, member_id, ...)` → `retract_vote(db, *, event_id, voter_member: TenantMember)` (`:68-73`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/events/votes.py:17-23` — `async def cast_vote(db, *, event_id, voter_member, vote_kind="yes")` — and `:68-73` — `async def retract_vote(db, *, event_id, voter_member)`. Both read `voter_member.tenant_id` and `voter_member.id` off the member row (`:35-36`, `:47-48`), so the id-only signature in the contract would not work against the implementation. The contract's parameter list is the artifact that is wrong.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/events/EGM.md — Interface, `votes.py` (lines 45-46)
    *   Change: replace the two bullets with
        ```
        - `cast_vote(db, *, event_id, voter_member, vote_kind="yes")` — insert a vote row for the given member; idempotent on duplicate `(event_id, voter_member_id)`: an existing row's `vote_kind` is flipped rather than a second row inserted.
        - `retract_vote(db, *, event_id, voter_member)` — delete the voter's row on an open event; idempotent.
        ```

### [Issue 28] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 67-68](backend/courtpay/services/events/EGM.md#L67-L68) (Invariants)
*   **Discrepancy Description:** "Only the host or an admin may create, update, delete or convert an event" — creation is open to any verified tenant member (`services/events/routes.py` uses `get_verified_tenant_member`); only update/delete go through `_ensure_host_or_admin`, and conversion is host **or** owner/admin/tenant_admin (`services/events/conversion.py:_ensure_may_convert`).
*   **Rationale:** creation is open to any verified tenant member (`services/events/routes.py` uses `get_verified_tenant_member`); only update/delete go through `_ensure_host_or_admin`, and conversion is host **or** owner/admin/tenant_admin (`services/events/conversion.py:_ensure_may_convert`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/events/routes.py:33-39` — the create route depends on `get_verified_tenant_member`, so any verified member of the tenant may propose an event (which is what the package Overview describes: "An event is a proposed activity that tenant members vote on"). Update and delete go through `_ensure_host_or_admin` (`courtpay/services/events/service.py:31-40`, used at `:254`), and conversion through `_ensure_may_convert` (`courtpay/services/events/conversion.py:77-86`), which admits the host or a member with role `owner`/`admin`/`tenant_admin` — the same role set as `_ensure_host_or_admin`. The drift's parenthetical about conversion is therefore not a discrepancy; the only real defect is the word "create". The contract is corrected, and the contract's own Interface entry at `backend/courtpay/services/events/EGM.md:37` ("only the host or an admin may mutate an event") stays accurate for the mutating operations.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/events/EGM.md — Invariants, the host-or-admin bullet (lines 67-68)
    *   Change: replace the bullet with
        ```
        - **Any verified tenant member may create an event; only the host or an
          admin may update or delete one, or convert it to a cash-out.** A
          member with role `owner`, `admin` or `tenant_admin` counts as an
          admin.
        ```

### [Issue 29] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 82-83](backend/courtpay/services/members/EGM.md#L82-L83) (Side Effects)
*   **Discrepancy Description:** "Writes an `activity_logs` row for `pin.changed` and `pin.reset` through `../activity_log.py`" — the PIN-change path writes directly through `courtpay.shared.activity.log_activity` with the actions `"pin_set"` / `"pin_reset"` (`services/auth/pin_reset.py:66`, `:116-120`); `services/activity_log.write_activity` is never used, so neither `pin.changed` nor `pin.reset` is emitted.
*   **Rationale:** the PIN-change path writes directly through `courtpay.shared.activity.log_activity` with the actions `"pin_set"` / `"pin_reset"` (`services/auth/pin_reset.py:66`, `:116-120`); `services/activity_log.write_activity` is never used, so neither `pin.changed` nor `pin.reset` is emitted.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/auth/pin_reset.py:23` imports `log_activity` from `courtpay.shared.activity` and writes at `:116-127` with `action=action`, where `action` is `"pin_reset"` (`:66`, from `reset()`) or the `set_pin` default `"pin_set"` (`:79`); `courtpay/services/activity_log.py` is not imported by the PIN path at all. The members package's own PIN endpoints (`courtpay/services/members/members.py:340,374`) call `PinResetService.set_pin`, so the row is written by the auth package, not by this one. The contract is the side to correct; aligning the code to the dot-notation taxonomy would rename the persisted `action` values and break `backend/tests/test_admin_pin_reset.py:269` and the frontend's filter vocabulary — a coordinated change tracked in Issue 17's justification.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/members/EGM.md — Side Effects (lines 82-83)
    *   Change: replace the bullet with
        ```
        - The PIN-change path writes an `activity_logs` row; the write happens in
          the auth package (`services/auth/pin_reset.py`), through
          `courtpay.shared.activity.log_activity`, with the actions `pin_set`
          and `pin_reset`.
        ```

### [Issue 30] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 24-24](backend/courtpay/services/members/EGM.md#L24-L24) (Interface — `members.py`)
*   **Discrepancy Description:** `_pin_matches(candidate, member) -> bool` — the real signature is `_pin_matches(pin_hash: str | None, candidate: str | None) -> bool` (`services/members/members.py:231`).
*   **Rationale:** the real signature is `_pin_matches(pin_hash: str | None, candidate: str | None) -> bool` (`services/members/members.py:231`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/members/members.py:231` — `def _pin_matches(pin_hash: str | None, candidate: str | None) -> bool:` — and the body (`:235-243`) verifies `candidate` against the *hash* and returns `False` for a malformed hash, matching the contract's own invariant at `backend/courtpay/services/members/EGM.md:70-72`. The contract's parameter list is simply out of date; the code is correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/members/EGM.md — Interface, `members.py` (line 24)
    *   Change: replace the bullet with
        ```
        - `_pin_matches(pin_hash, candidate) -> bool` — true when the candidate matches the member's stored PIN hash.
        ```

### [Issue 31] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 25-25](backend/courtpay/services/notifications/EGM.md#L25-L25) (Interface — `worker.py`)
*   **Discrepancy Description:** "`process_notification_outbox(...)` — ARQ cron entry point; drains up to 100 pending rows **in parallel**" — the rows are drained **sequentially** in a `for` loop with a per-row `await session.commit()` (`services/notifications/worker.py:79-81`); only the channels *within* one notification are dispatched in parallel via `asyncio.gather` (`:96`).
*   **Rationale:** the rows are drained **sequentially** in a `for` loop with a per-row `await session.commit()` (`services/notifications/worker.py:79-81`); only the channels *within* one notification are dispatched in parallel via `asyncio.gather` (`:96`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/notifications/worker.py:73-81` — `for notif in rows: await _process_one(...); await session.commit()` — with `claim_pending(limit=100)` (`:76`); the parallelism is inside a single notification, `results = await asyncio.gather(*tasks, return_exceptions=False)` (`:96`). The contract's "in parallel" is materially wrong about the drain, and it hides the per-row commit, which is the fact an operator needs (a failure part-way leaves the rows already processed committed). The contract is the side to correct; the code's behaviour is deliberate (one commit per row so a bad row cannot roll back the whole batch).
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/notifications/EGM.md — Interface, `worker.py` (line 25)
    *   Change: replace the bullet with
        ```
        - `process_notification_outbox(...)` — ARQ cron entry point; drains up to 100 pending rows one at a time, committing after each row, and dispatches the channels of a single notification in parallel.
        ```

### [Issue 32] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 55-55](backend/courtpay/services/payments/EGM.md#L55-L55) (Interface — `payment_webhooks.py`)
*   **Discrepancy Description:** `process_webhook(db, provider, payload, user_id, ...)` — the mixin method takes no `db` and orders the arguments differently: `process_webhook(self, user_id, provider, payload, auth_header=None)` (`services/payments/payment_webhooks.py:162-168`).
*   **Rationale:** the mixin method takes no `db` and orders the arguments differently: `process_webhook(self, user_id, provider, payload, auth_header=None)` (`services/payments/payment_webhooks.py:162-168`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/payments/payment_webhooks.py:162-168` — `async def process_webhook(self, user_id, provider, payload, auth_header=None) -> PaymentWebhook:` — a mixin method on `PaymentService`, which supplies its own session; there is no `db` parameter. The contract's signature would send a caller's `db` into the `user_id` slot. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/payments/EGM.md — Interface, `payment_webhooks.py` (line 55)
    *   Change: replace the bullet with
        ```
          - `process_webhook(user_id, provider, payload, auth_header=None)` — match an incoming bank webhook to the transfer or settlement it settles, and apply it. It is a mixin method on `PaymentService` and uses the service's own session.
        ```

### [Issue 33] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 41-43](backend/courtpay/services/recurring/EGM.md#L41-L43) (Invariants)
*   **Discrepancy Description:** "A percentage split must also cover exactly the selected participants and **total 100%**" — `_validate_percentage_split` only checks that the percentage keys equal the participant set (`services/recurring/service.py:99-105`); the 100 % total is never checked here, so a template with 30 %/30 % is accepted at creation and only fails later inside the cash-out's `PercentageSplit`.
*   **Rationale:** `_validate_percentage_split` only checks that the percentage keys equal the participant set (`services/recurring/service.py:99-105`); the 100 % total is never checked here, so a template with 30 %/30 % is accepted at creation and only fails later inside the cash-out's `PercentageSplit`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/recurring/service.py:99-105` — `_validate_percentage_split` compares only `set(percentages.keys())` with `participant_keys`; the total is never summed. The 100 % rule is real and enforced elsewhere — `courtpay/services/cash_outs/percentage_split.py:1-5` raises `ValueError("Percentages must sum to 100: got {total_pct}")`, and the sibling contract asserts the same rule for cash-outs (`backend/courtpay/services/cash_outs/EGM.md:48,75-77`), as does the event conversion path (`courtpay/services/events/conversion.py:144-149`). A recurring template that can never execute successfully is a defect the contract states as an invariant, so the code is what changes; the check belongs in the recurring validator so the error surfaces at template-creation time (HTTP 400 via `courtpay/services/recurring/routes.py:50-51`) rather than at 3 a.m. in the cron runner.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/recurring/service.py — `_validate_percentage_split` (lines 99-105)
    *   Change: replace the function with
        ```python
        def _validate_percentage_split(
            percentages: dict[str, int] | None, participant_keys: set[str]
        ) -> None:
            """Ensure percentages cover exactly the selected participants and total 100%."""
            if set((percentages or {}).keys()) != participant_keys:
                raise ValueError(
                    "Percentages must be provided for each selected participant"
                )
            total_pct = sum((percentages or {}).values())
            if total_pct != 100:
                raise ValueError(f"Percentages must sum to 100: got {total_pct}")
        ```

### [Issue 34] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 70-71](backend/courtpay/services/reporting/EGM.md#L70-L71) (Side Effects)
*   **Discrepancy Description:** Side Effects: "Read-only database queries over `transfers`, `cash_outs`, `payments` and `activity_logs`" — there is no `payments` table (it was merged into `transfers` in migration `005`), and the reporting service queries only `Transfer` and `CashOut` (`services/reporting/service.py:49-77`, `:137-152`); `activity_logs` is read by the separate activity router, not by this service.
*   **Rationale:** there is no `payments` table (it was merged into `transfers` in migration `005`), and the reporting service queries only `Transfer` and `CashOut` (`services/reporting/service.py:49-77`, `:137-152`); `activity_logs` is read by the separate activity router, not by this service.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Partly confirmed. `services/reporting/service.py:13-15` imports `CashOut`, `Transfer`, `TenantMember` and the summary/breakdown queries at `:49-77` and `:137-152` read exactly those — there is no `payments` table (migration `005_merge_payments_into_transfers.py:51-57` folds the payment columns into `transfers`; the only payment table left is `payment_webhooks`, `courtpay/models/payment.py:11-13`). The drift's last clause is inaccurate for a *package*-level Side Effects section: the activity router **is part of this package** (`courtpay/services/reporting/activity.py:10,43-47,89` reads `ActivityLog`), as the contract's own Interface section says at `backend/courtpay/services/reporting/EGM.md:20-26`. The table list is the factual error, so the contract is corrected to name the tables that are really read.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/reporting/EGM.md — Side Effects (lines 70-71)
    *   Change: replace the bullet with
        ```
        - Read-only database queries over `transfers`, `cash_outs`,
          `tenant_members` and `activity_logs`. There is no `payments` table —
          it was merged into `transfers` in migration `005`.
        ```

### [Issue 35] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 26-26](backend/courtpay/services/settlements/EGM.md#L26-L26) (Interface — `batches.py`)
*   **Discrepancy Description:** `_open_transfers` is listed only under `batches.py`, but a second, different `_open_transfers` helper is defined in `fifo.py` as well; the contract names one of two same-named symbols.
*   **Rationale:** `_open_transfers` is listed only under `batches.py`, but a second, different `_open_transfers` helper is defined in `fifo.py` as well; the contract names one of two same-named symbols.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/settlements/batches.py:52-57` and `courtpay/services/settlements/fifo.py:15-20` each define a module-level `_open_transfers(transfers)` filtering on `("pending", "progressing", "partially_paid")`. The two bodies are in fact identical, so the drift's word "different" is not right — the real problem is that the contract documents one of two identically-named symbols, and a reader looking for the helper in `fifo.py` will not find it. The contract is the side to correct; the duplication is a code-cleanup candidate but is not what this finding is about.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/settlements/EGM.md — Interface, `batches.py` (line 26) and the `fifo.py` section (lines 28-32)
    *   Change: replace the `batches.py` bullet with
        ```
        - `_open_transfers` — filter the transfers that are still pending/progressing/partially paid. A copy of this helper also lives in `fifo.py`.
        ```
        and add to the `fifo.py` section:
        ```
        - `_open_transfers` — the same pending/progressing/partially-paid filter as in `batches.py`.
        ```

### [Issue 36] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 61-63](backend/courtpay/services/tenants/EGM.md#L61-L63) (Side Effects)
*   **Discrepancy Description:** "Rotates the tenant's `share_token` when a new one is minted, and writes an `activity_logs` row for `share_token.rotated`" — the tenants package does neither. `TenantService.create` only forwards a caller-supplied `share_token` (`services/tenants/service.py:111`, `:133`) and never mints or rotates one; the rotation and the `share_token.rotated` audit row live in the events package (`services/events/ical_feed.py`, `services/events/ical_routes.py:87`).
*   **Rationale:** the tenants package does neither. `TenantService.create` only forwards a caller-supplied `share_token` (`services/tenants/service.py:111`, `:133`) and never mints or rotates one; the rotation and the `share_token.rotated` audit row live in the events package (`services/events/ical_feed.py`, `services/events/ical_routes.py:87`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed, with two corrections to the drift rationale. The tenants package indeed never mints or rotates a share token: `courtpay/services/tenants/service.py:64-102` (`create`) sets only `name`, `invite_code` and `invite_pin`, leaving `share_token` NULL (`courtpay/models/tenant.py:16-18`), and the only `share_token` uses in the package are *lookups* — `join()` takes it as a credential at `:111` and `_resolve_join_tenant` uses it at `:133,194-195` — so "forwards a caller-supplied share_token" describes the *join* path, not `create`. The rotation lives in `courtpay/services/events/ical_feed.py:103-110` (`rotate_share_token`) and the audit row in `courtpay/services/events/ical_routes.py:87`; the events contract already claims both (`backend/courtpay/services/events/EGM.md:28-29,95-96`). A share token is a bearer credential, so attributing its rotation to the wrong package is a real documentation defect; the contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/tenants/EGM.md — Side Effects (lines 61-63)
    *   Change: replace the bullet with
        ```
        - Does not mint or rotate the tenant's `share_token`; a new tenant starts
          with a NULL share token. Rotation, and the `share_token.rotated` audit
          row, live in the events package (see `../events/EGM.md`).
        ```

### [Issue 37] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 37-38](backend/courtpay/services/tenants/EGM.md#L37-L38) (Interface — `rate_limit.py`)
*   **Discrepancy Description:** `JoinRateLimiter.check_and_increment(key) -> bool` — the real signature returns a tuple and keys on the user id: `check_and_increment(self, user_id: uuid.UUID) -> tuple[bool, int]` (`services/tenants/rate_limit.py:13-16`); `reset(key)` is likewise `reset(self, user_id)` (`:32`).
*   **Rationale:** the real signature returns a tuple and keys on the user id: `check_and_increment(self, user_id: uuid.UUID) -> tuple[bool, int]` (`services/tenants/rate_limit.py:13-16`); `reset(key)` is likewise `reset(self, user_id)` (`:32`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/services/tenants/rate_limit.py:13-30` — `async def check_and_increment(self, user_id: uuid.UUID) -> tuple[bool, int]:` returning `(False, 0)` or `(True, remaining)` — and `:32` — `async def reset(self, user_id: uuid.UUID) -> None:`. The contract's `-> bool` would make a caller treat a non-empty tuple as truthy and so read "allowed" for every attempt, defeating the 10-attempt cap. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/services/tenants/EGM.md — Interface, `rate_limit.py` (lines 37-38)
    *   Change: replace the two bullets with
        ```
          - `check_and_increment(user_id) -> tuple[bool, int]` — whether the user may try again, and how many attempts remain.
          - `reset(user_id) -> None`
        ```

### [Issue 38] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 37-37](backend/courtpay/shared/EGM.md#L37-L37) (Interface — `service_auth.py`)
*   **Discrepancy Description:** `resolve_service_member(request, tenant_id, ...)` — the real signature is `resolve_service_member(request: Request, db: AsyncSession, tenant_id: uuid.UUID)` (`shared/service_auth.py:108-112`); the `db` parameter is missing from the contract and `tenant_id` is the third argument, not the second.
*   **Rationale:** the real signature is `resolve_service_member(request: Request, db: AsyncSession, tenant_id: uuid.UUID)` (`shared/service_auth.py:108-112`); the `db` parameter is missing from the contract and `tenant_id` is the third argument, not the second.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/shared/service_auth.py:108-112` — `async def resolve_service_member(request: Request, db: AsyncSession, tenant_id: uuid.UUID) -> TenantMember | None:` — and the session is used at `:129` to re-read the member row. The contract's signature omits `db` and puts `tenant_id` second, so a caller following it would pass the tenant id where the session belongs. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/shared/EGM.md — Interface, `service_auth.py` (line 37)
    *   Change: replace the bullet with
        ```
        - `resolve_service_member(request, db, tenant_id) -> TenantMember | None` — Resolve the acting member for an internal service call, re-reading the member row from `db`. Returns `None` when the request is not a service call, so the caller falls back to the JWT path.
        ```

### [Issue 39] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 90-91](backend/courtpay/shared/EGM.md#L90-L91) (Side Effects)
*   **Discrepancy Description:** "Database reads and writes through `SQLAlchemyRepository` is not how the auth dependencies work — `shared/dependencies.py` resolves members/users with direct `select()` statements rather than the repository."
*   **Rationale:** `shared/dependencies.py` resolves members/users with direct `select()` statements rather than the repository.
*   ***AI Suggestion:*** CONTEST
*   ***Justification:*** The drift's premise is wrong on the point it raises. `courtpay/shared/dependencies.py` resolves members and users **through the repository**, not with direct `select()` statements: `:111` `await SQLAlchemyRepository(User, db).get_by_id(sub_uuid)`, `:116` the same for `TenantMember`, `:140-141` `repo = SQLAlchemyRepository(User, db)` + `repo.get_by_id(...)`, `:199` `member_repo.get_all(tenant_id=..., user_id=...)`, `:214` and `:270` `get_by_id`, and `:308-309` construct both repositories. The only `select()` calls in the whole `courtpay/shared/` tree are inside the repository itself (`courtpay/shared/repository.py:34,67,72`); `courtpay/shared/service_auth.py:129` also uses `SQLAlchemyRepository(TenantMember, db).get_by_id(member_id)`. The contract's Side Effects bullet is therefore accurate for the auth dependencies and needs no change. (The one write in the package, `courtpay/shared/activity.py:40-41`, goes through `session.add` + `flush` rather than the repository, but the same bullet already says "flush only — the caller's session owns the commit", and the contract documents that writer separately at `backend/courtpay/shared/EGM.md:45-47,96-97`.)
*   ***Proposed Edit:*** No change. The contract's Side Effects bullet at `backend/courtpay/shared/EGM.md:90-91` is correct as written.

### [Issue 40] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 25-25](backend/courtpay/tasks/EGM.md#L25-L25) (Interface — `recurring_runner.py`)
*   **Discrepancy Description:** `run_recurring_task(...)` takes no arguments: `async def run_recurring_task():` (`tasks/recurring_runner.py:27`).
*   **Rationale:** `async def run_recurring_task():` (`tasks/recurring_runner.py:27`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `courtpay/tasks/recurring_runner.py:27` — `async def run_recurring_task():` — with no parameters; the worker builds its own session from `async_session` at `:13-14`. The contract's `(...)` implies arguments that do not exist. Cosmetic, so the contract is corrected.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/tasks/EGM.md — Interface, `recurring_runner.py` (line 25)
    *   Change: replace the bullet with
        ```
        - `run_recurring_task()` — the main loop for the recurring expense runner; it takes no arguments and opens its own session.
        ```

### [Issue 41] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 17-18](backend/courtpay/utils/EGM.md#L17-L18) (Interface)
*   **Discrepancy Description:** `is_valid_e164(value)` — "True when `value` is already in canonical E.164 form" — the implementation only asks libphonenumber whether the number is *valid* (`utils/phone.py:53-60`, `phonenumbers.parse(value, None)` + `is_valid_number`); an internationally-formatted but non-E.164 string such as `"0044 7911 123456"` is accepted.
*   **Rationale:** the implementation only asks libphonenumber whether the number is *valid* (`utils/phone.py:53-60`, `phonenumbers.parse(value, None)` + `is_valid_number`); an internationally-formatted but non-E.164 string such as `"0044 7911 123456"` is accepted.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Half confirmed. `courtpay/utils/phone.py:40-47` is `is_valid_e164` — `phonenumbers.parse(value, None)` + `phonenumbers.is_valid_number(parsed)`; the *name* says "e164" but the check is validity, and the contract's "already in canonical E.164 form" overstates it. The drift's example is wrong in the details: with `region=None` a string without a leading `+` raises `NumberParseException` and the helper returns `False` — I ran `is_valid_e164("0044 7911 123456")` → `False`, and `is_valid_e164("+44 7911 123456")` → `True`, i.e. the *spaced, non-canonical* international form is the one that is accepted, not the `00`-prefixed one. The behaviour is deliberate — the function is the read-side counterpart to `to_e164` and the model hook (`courtpay/models/base.py:27-31`) — so the contract's wording is what changes.
*   ***Proposed Edit:***
    *   Location: backend/courtpay/utils/EGM.md — Interface (lines 17-18)
    *   Change: replace the bullet with
        ```
        - `is_valid_e164(value: str | None) -> bool` — True when the value parses as an international number (a leading `+` is required) and libphonenumber considers it valid. It checks validity, not the canonical E.164 rendering: `"+44 7911 123456"` is accepted, `"0912345678"` and `"0044 7911 123456"` are not.
        ```

### [Issue 42] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 56-58](backend/e2e/EGM.md#L56-L58) (Invariants)
*   **Discrepancy Description:** "the `live_stack_is_up` fixture asserts `GET /health` answers `200` with `{"status":"ok"}`" — the fixture only asserts `response.status_code == 200`; the response body is never inspected (`e2e/conftest.py:52-60`).
*   **Rationale:** the fixture only asserts `response.status_code == 200`; the response body is never inspected (`e2e/conftest.py:52-60`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/e2e/conftest.py:52-60` — the fixture performs `response = api_client.get("/health")` and asserts only `response.status_code == 200`; the body is never parsed. (The endpoint does return `{"status": "ok"}` — `courtpay/main.py:75-77` — but the fixture does not check it, and the fixture's real job is to fail fast with `pytest.fail` when the stack is unreachable.) The contract describes the fixture, so the contract is corrected to match what it asserts.
*   ***Proposed Edit:***
    *   Location: backend/e2e/EGM.md — Invariants (lines 56-58)
    *   Change: replace the bullet with
        ```
        - **A misconfigured run fails loudly, never vacuously.** The
          `live_stack_is_up` fixture asserts `GET /health` answers `200` — it
          does not inspect the body — and calls `pytest.fail` when the stack is
          unreachable.
        ```

### [Issue 43] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 36-36](backend/migrations/EGM.md#L36-L36) (Interface — `versions/`)
*   **Discrepancy Description:** "The current head reaches revision `038_add_user_email_verification`" — no such revision exists. The head is `038_unique_member_phone` (`migrations/versions/038_unique_member_phone.py:27`), and the email-verification revision is `036_user_email_verification`.
*   **Rationale:** no such revision exists. The head is `038_unique_member_phone` (`migrations/versions/038_unique_member_phone.py:27`), and the email-verification revision is `036_user_email_verification`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/migrations/versions/038_unique_member_phone.py:27-28` — `revision = "038_unique_member_phone"`, `down_revision = "037_ghost_restore"`; there is no `038_add_user_email_verification` file, and the email-verification revision is `036_user_email_verification.py` (`:31-32`). The sibling contract already states the head correctly (`backend/migrations/versions/EGM.md:15`), so the two backend migration contracts currently disagree. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/migrations/EGM.md — Interface, `versions/` (line 36)
    *   Change: replace the sentence with
        ```
          The current head reaches revision `038_unique_member_phone`.
        ```

### [Issue 44] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 54-56](backend/migrations/EGM.md#L54-L56) (Invariants)
*   **Discrepancy Description:** "Revision numbering is sequential and the chain is linear." — the chain is neither: `014`, `016`, `022` and `030` are merge revisions with tuple `down_revision`s, and `020` branches off `029` (`migrations/versions/EGM.md` in the sibling directory says the same).
*   **Rationale:** the chain is neither: `014`, `016`, `022` and `030` are merge revisions with tuple `down_revision`s, and `020` branches off `029` (`migrations/versions/EGM.md` in the sibling directory says the same).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: the merge revisions carry tuple `down_revision`s — `014_add_external_session_key_to_agent_sessions.py:17-20`, `016_add_events_tables.py:16-19`, `022_add_used_at_to_telegram_link_tokens.py:17-20`, `030_agent_profile_cols.py:46-49` — and `020_archived_at_and_fk_set_null.py:28` branches off `029_settlement_unique_pending_pair`. The sibling contract already documents the true topology (`backend/migrations/versions/EGM.md:9-15,113-119`), so the parent contract's "linear" claim is the outlier. The contract is corrected, and the useful guidance it carries (how to append a new revision) is preserved.
*   ***Proposed Edit:***
    *   Location: backend/migrations/EGM.md — Invariants (lines 54-56)
    *   Change: replace the bullet with
        ```
        - **The revision chain is not linear, and the filename prefix is not the
          apply order.** `014`, `016`, `022` and `030` are merge revisions with
          two parents, and `020` branches off `029`. `down_revision` is the
          authoritative ordering (see `versions/EGM.md`); a new revision is
          appended with the next number and declares its parent.
        ```

### [Issue 45] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 45-50](backend/migrations/EGM.md#L45-L50) (Invariants)
*   **Discrepancy Description:** "Revisions that add a column or an index must therefore ask the database what is already there" is not upheld by the code: `025`, `027`, `013`, `015`, `018`, `019`, `020`, `021`, `033`, `034`, `036`, `037` and `038` add columns/indexes with unguarded `op.add_column` / `op.create_index` calls (e.g. `027_add_transfer_paid_amount.py`, `025_add_pin_to_tenant_members.py`, `021_member_search_indexes.py:35,43,62`), so a re-run against a partially-migrated schema fails.
*   **Rationale:** `025`, `027`, `013`, `015`, `018`, `019`, `020`, `021`, `033`, `034`, `036`, `037` and `038` add columns/indexes with unguarded `op.add_column` / `op.create_index` calls (e.g. `027_add_transfer_paid_amount.py`, `025_add_pin_to_tenant_members.py`, `021_member_search_indexes.py:35,43,62`), so a re-run against a partially-migrated schema fails.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed for the cited examples: `backend/migrations/versions/027_add_transfer_paid_amount.py:22` and `025_add_pin_to_tenant_members.py:24` call bare `op.add_column`, and `021_member_search_indexes.py:35,43,62` call bare `op.create_index` (only the trigram index at `:55-59` is guarded, with `CREATE INDEX IF NOT EXISTS`). The drift's list is otherwise accurate — `013:22,43-56`, `015:19-29`, `018:22-31`, `019:27,57,63,70,91`, `020:77-89`, `033:29-78`, `036:40-81`, `037:24-27`, `038:70-76` are likewise unguarded; only `011` (information_schema checks) and `030` (`existing_columns`/`existing_indexes`) implement the guard the contract describes. Two things qualify the finding. First, `034` and `033` are *not* column/index additions in the sense the contract means — `034` adds CHECK constraints through `DO $$ … IF NOT EXISTS` guards (`034_phone_e164_check.py:14-15,58-66`) and `033` adds columns through guarded `ADD COLUMN IF NOT EXISTS`-style raw SQL (`033_notification_delivery_status.py:29-35` uses plain `ALTER TABLE … ADD COLUMN`, so `033` *is* effectively unguarded — the drift's inclusion of `033` is right, `034`'s is wrong). Second, the guard machinery already exists: `backend/migrations/migration_helpers.py:20-32` exposes `existing_columns`/`existing_indexes`, and `030_agent_profile_cols.py:36-42` shows the import pattern (`sys.path.insert(0, …)` + `from migration_helpers import …`) that makes the helpers importable from a revision. The drift is right that the chain is not uniformly idempotent; but re-guarding thirteen historical revisions is a large, risky change to already-applied migrations, and the contract's *purpose* — telling a future author to guard — is better served by stating the rule with its actual coverage than by pretending the chain already satisfies it. The contract is the side to correct, and the residual gap is called out explicitly so it is not silently blessed.
*   ***Proposed Edit:***
    *   Location: backend/migrations/EGM.md — Invariants (lines 45-50)
    *   Change: replace the bullet with
        ```
        - **New revisions that add a column or an index must ask the database
          what is already there** — via `existing_columns` /
          `existing_indexes` (as `030` does) or an explicit `information_schema`
          check (as `011` does) — because the app also creates tables with
          `Base.metadata.create_all` and a migration can meet a schema that is
          already partly up to date. The shared helpers live in
          `migration_helpers.py`; a revision must put the migrations directory on
          `sys.path` to import them. Note that the existing chain is not
          uniformly idempotent: `011`, `030` and `034` guard themselves, while
          the older revisions (`013`, `015`, `018`, `019`, `020`, `021`, `025`,
          `027`, `033`, `036`, `037`, `038`) use bare `op.add_column` /
          `op.create_index` and would fail on a re-run against a
          partially-migrated schema.
        ```

### [Issue 46] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 76-76](backend/migrations/versions/EGM.md#L76-L76) (Interface — What each revision changes)
*   **Discrepancy Description:** "`005` — Merge the payments into the transfers: add `transfers.paid_amount` and `transfers.verified_by`" — `005` adds `transfers.source` and `transfers.verified_by` only (`005_merge_payments_into_transfers.py:53-57`); `transfers.paid_amount` is added by `027`, which the same list already describes.
*   **Rationale:** `005` adds `transfers.source` and `transfers.verified_by` only (`005_merge_payments_into_transfers.py:53-57`); `transfers.paid_amount` is added by `027`, which the same list already describes.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/migrations/versions/005_merge_payments_into_transfers.py:53-57` adds `transfers.source` and `transfers.verified_by`; the revision then rebuilds the table to make `from_member_id` nullable. `transfers.paid_amount` is added by `027_add_transfer_paid_amount.py:22` — and this same contract already says so at line 91 ("`027` — Add `transfers.paid_amount`"), so the contract contradicts itself. The contract is the side to correct; the revision files are accurate.
*   ***Proposed Edit:***
    *   Location: backend/migrations/versions/EGM.md — What each revision changes (line 76)
    *   Change: replace the bullet with
        ```
        - `005` — Merge the payments into the transfers: add `transfers.source` and `transfers.verified_by`, and rebuild the table so `from_member_id` is nullable. (`transfers.paid_amount` arrives later, in `027`.)
        ```

### [Issue 47] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 101-101](backend/migrations/versions/EGM.md#L101-L101) (Interface — What each revision changes)
*   **Discrepancy Description:** "`030` — Create the `user_skill_profiles` table and add the profile columns to `agent_sessions`" — `030` *drops and recreates* an already-existing `user_skill_profiles` table (refusing to run if it holds rows, `030_agent_profile_cols.py:88-99`) and adds `agent_sessions.external_session_key` — which `014` already added — not any "profile column" (`030_agent_profile_cols.py:153-165`). No ORM model for `user_skill_profiles` exists in `courtpay/models/`.
*   **Rationale:** `030` *drops and recreates* an already-existing `user_skill_profiles` table (refusing to run if it holds rows, `030_agent_profile_cols.py:88-99`) and adds `agent_sessions.external_session_key` — which `014` already added — not any "profile column" (`030_agent_profile_cols.py:153-165`). No ORM model for `user_skill_profiles` exists in `courtpay/models/`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/migrations/versions/030_agent_profile_cols.py:88-99` — it inspects `existing_columns(_USER_SKILL_TABLE)`, and when the `profile`/`profile_version` columns are missing it raises `RuntimeError` if the table holds rows and otherwise does `op.drop_table` + `op.create_table` (`:98-99`); the `agent_sessions` part at `:153-171` adds only `external_session_key` (the same column `014_add_external_session_key_to_agent_sessions.py` adds) plus its two indexes. There is no `user_skill_profiles` model in `courtpay/models/` — the table belongs to a separate agents service, as the revision's own docstring says (`030_agent_profile_cols.py:82-87`). "Create" is materially wrong: the revision can **drop** a table. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/migrations/versions/EGM.md — What each revision changes (line 101)
    *   Change: replace the bullet with
        ```
        - `030` — Recreate the `user_skill_profiles` table (owned by the separate agents service, so it has no model here) so that it carries the `profile` / `profile_version` columns; the revision refuses to run if the table holds rows. For `agent_sessions` it adds `external_session_key` — which `014` already added — and its two indexes, skipping what is already present.
        ```

### [Issue 48] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 109-109](backend/migrations/versions/EGM.md#L109-L109) (Interface — What each revision changes)
*   **Discrepancy Description:** "`038` — Add the unique constraint on `(tenant_id, phone)` for members" — it creates a *partial unique index* (`uq_tenant_members_tenant_phone`) with `postgresql_where=archived_at IS NULL AND phone IS NOT NULL` (`038_unique_member_phone.py:70-76`), so archived rows and NULL phones are exempt; there is no table-level constraint.
*   **Rationale:** it creates a *partial unique index* (`uq_tenant_members_tenant_phone`) with `postgresql_where=archived_at IS NULL AND phone IS NOT NULL` (`038_unique_member_phone.py:70-76`), so archived rows and NULL phones are exempt; there is no table-level constraint.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/migrations/versions/038_unique_member_phone.py:70-76` — `op.create_index("uq_tenant_members_tenant_phone", "tenant_members", ["tenant_id", "phone"], unique=True, postgresql_where=sa.text("archived_at IS NULL AND phone IS NOT NULL"), sqlite_where=sa.text("archived_at IS NULL AND phone IS NOT NULL"))`. There is no `UniqueConstraint` on the table; the index is partial, so archived members and NULL phones are exempt. The contract's "unique constraint" wording is materially misleading about what the database enforces. The contract is the side to correct.
*   ***Proposed Edit:***
    *   Location: backend/migrations/versions/EGM.md — What each revision changes (line 109)
    *   Change: replace the bullet with
        ```
        - `038` — Add the partial unique index `uq_tenant_members_tenant_phone` on `(tenant_id, phone)` for members. It is a partial index, not a table constraint: archived members (`archived_at IS NOT NULL`) and rows with a NULL phone are exempt.
        ```

### [Issue 49] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 127-129](backend/migrations/versions/EGM.md#L127-L129) (Invariants)
*   **Discrepancy Description:** "Data migrations must be idempotent" — `011` and `021` both guard their steps explicitly" — `021` guards only the trigram index (`CREATE INDEX IF NOT EXISTS`, `021_member_search_indexes.py:57`); its other three `op.create_index` calls (`:35`, `:43`, `:62`) are unguarded and raise on a re-run.
*   **Rationale:** `011` and `021` both guard their steps explicitly" — `021` guards only the trigram index (`CREATE INDEX IF NOT EXISTS`, `021_member_search_indexes.py:57`); its other three `op.create_index` calls (`:35`, `:43`, `:62`) are unguarded and raise on a re-run.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/migrations/versions/021_member_search_indexes.py:55-59` guards the trigram index with `CREATE INDEX IF NOT EXISTS`, but `:35-40` (`ix_tenant_members_tenant_archived`), `:43-48` (`ix_tenant_members_phone`) and `:62-67` (`ix_activity_logs_tenant_member_created_at`) are bare `op.create_index` calls that raise `DuplicateTable`/`DuplicateObject` on a re-run. `011` does guard itself — `011_webhook_user_based.py` uses `information_schema` checks. The contract's "both guard their steps explicitly" is false for `021`. Two sides are possible here; the guard machinery already exists (`backend/migrations/migration_helpers.py:20-32`, and the import pattern at `030_agent_profile_cols.py:36-42`), so the code can be brought in line with the contract at the cost of a small, local edit to one revision. Because the contract states the intent (idempotent data migrations) and the code deviates, the code is what changes; the contract text stays.
*   ***Proposed Edit:***
    *   Location: backend/migrations/versions/021_member_search_indexes.py — `upgrade()` (lines 33-67)
    *   Change: make the three index creations idempotent using the shared helpers, and add the import bootstrap:
        ```python
        import sys
        from pathlib import Path

        from alembic import op

        # The introspection helpers are shared by every revision that has to
        # check what a table already contains. They live next to the
        # revisions, so the migrations directory has to be importable — alembic
        # only puts the application package on the path, never this one.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

        from migration_helpers import existing_indexes  # noqa: E402
        ```
        and replace the three `op.create_index` calls with guarded ones:
        ```python
            existing = existing_indexes("tenant_members")
            if "ix_tenant_members_tenant_archived" not in existing:
                op.create_index(
                    "ix_tenant_members_tenant_archived",
                    "tenant_members",
                    ["tenant_id", "archived_at"],
                    unique=False,
                )

            if "ix_tenant_members_phone" not in existing:
                op.create_index(
                    "ix_tenant_members_phone",
                    "tenant_members",
                    ["phone"],
                    unique=False,
                )
        ```
        and
        ```python
            if "ix_activity_logs_tenant_member_created_at" not in existing_indexes(
                "activity_logs"
            ):
                op.create_index(
                    "ix_activity_logs_tenant_member_created_at",
                    "activity_logs",
                    ["tenant_id", "member_id", "created_at"],
                    unique=False,
                )
        ```

### [Issue 50] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 21-21](backend/scripts/EGM.md#L21-L21) (Interface — `seed_ghost_test.py`)
*   **Discrepancy Description:** "`seed()` — create or fetch the demo tenant, its default `BankConfig`, a ghost `TenantMember` **with a PIN**, and a pending `Transfer` of 50,000 VND" — the seeded member is created with no PIN at all (`scripts/seed_ghost_test.py:45-52` sets only `tenant_id`, `name`, `phone`, `balance`, `role`); it also has no `pin_hash`, and its phone `"0911111111"` is not E.164 so the `PhoneNormalizedMixin` stores it as `NULL`. The seeded `Transfer` is additionally a self-transfer (`from_member_id == to_member_id == member_id`, `:66-75`).
*   **Rationale:** the seeded member is created with no PIN at all (`scripts/seed_ghost_test.py:45-52` sets only `tenant_id`, `name`, `phone`, `balance`, `role`); it also has no `pin_hash`, and its phone `"0911111111"` is not E.164 so the `PhoneNormalizedMixin` stores it as `NULL`. The seeded `Transfer` is additionally a self-transfer (`from_member_id == to_member_id == member_id`, `:66-75`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Partly confirmed. `backend/scripts/seed_ghost_test.py:45-52` really does create the member with no `pin_hash` and no PIN — the contract's "with a PIN" is untrue, and a ghost member with no PIN cannot exercise the ghost portal the script exists to seed. Two sub-claims of the drift rationale are wrong: the phone is **not** stored as `NULL` — `PhoneNormalizedMixin` calls `to_e164` (`courtpay/models/base.py:27-31`), and `to_e164("0911111111")` returns `"+84911111111"` (VN default region, `courtpay/utils/phone.py:14,30-37`), so the row keeps a valid E.164 phone; and the "self-transfer" is a description of what the script does, not a contract violation, though the domain forbids that shape (`courtpay/services/transfers/validation.py:39-41`, "Cannot transfer to oneself"). The contract's intent — a demo tenant whose ghost member can actually sign in — is a true and useful one the code does not deliver, so the code is what changes.
*   ***Proposed Edit:***
    *   Location: backend/scripts/seed_ghost_test.py — `seed()` (lines 41-77)
    *   Change: give the seeded ghost member a usable PIN, print it, and make the seeded transfer a valid top-up instead of a self-transfer:
        ```python
        # Create or Get Member
        member_id = uuid.UUID("f67650d8-6c86-46ef-921a-e2d97111d083")
        member = await session.get(TenantMember, member_id)
        if not member:
            member = TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="Nguyễn Văn A",
                phone="0911111111",
                balance=150000,
                role="member",
                pin_hash=hash_password(DEMO_PIN),
            )
            session.add(member)
        ```
        and
        ```python
        # Create or Update Pending Transfer (a top-up: the ghost member pays in,
        # so the transfer may not have the same member on both sides)
        from courtpay.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(
            Transfer.to_member_id == member_id, Transfer.status == "pending"
        )
        transfer_result = await session.execute(transfer_stmt)
        transfer = transfer_result.scalar_one_or_none()
        if not transfer:
            transfer = Transfer(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                from_member_id=None,
                to_member_id=member_id,
                amount=50000,
                description="Thanh toán tiền sân tháng 4",
                status="pending",
                created_by=member_id,
                settlement_method="bank_transfer",
            )
            session.add(transfer)
        else:
            transfer.settlement_method = "bank_transfer"
        ```
        and add the imports and the PIN constant at the top of the file:
        ```python
        from courtpay.auth.password import hash_password

        # The demo ghost member's PIN, chosen by the script for the local demo
        # tenant only. Printed at the end of the seed so the operator can sign in.
        DEMO_PIN = "123456"
        ```
        and print it after the commit, replacing `print("Seed complete.")` with
        ```python
        print(f"Seed complete. Ghost member PIN: {DEMO_PIN}")
        ```

### [Issue 51] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 52-53](backend/scripts/EGM.md#L52-L53) (Side Effects)
*   **Discrepancy Description:** "The seed writes a ghost member's PIN hash — the plaintext PIN is chosen by the script for the local demo tenant only" — no PIN hash is ever written by the script.
*   **Rationale:** no PIN hash is ever written by the script.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/scripts/seed_ghost_test.py:45-52` creates the `TenantMember` without a `pin_hash`, and the file imports nothing from `courtpay.auth.password`. This is the same defect as Issue 50 seen from the Side Effects section, and the code change proposed there satisfies it too; the contract's own wording — a PIN hash written, with the plaintext chosen by the script for the local demo tenant only — is a true and useful statement of intent, so the code is what changes and this bullet stays as written.
*   ***Proposed Edit:***
    *   Location: backend/scripts/seed_ghost_test.py — `seed()` (lines 41-53)
    *   Change: covered by the edit in Issue 50 — write `pin_hash=hash_password(DEMO_PIN)` on the seeded member and print `DEMO_PIN` at the end of the seed. With that change this Side Effects bullet becomes true as written, so no contract edit is required.
        ```python
        from courtpay.auth.password import hash_password

        # The demo ghost member's PIN, chosen by the script for the local demo
        # tenant only. Printed at the end of the seed so the operator can sign in.
        DEMO_PIN = "123456"
        ```
        and on the member:
        ```python
                pin_hash=hash_password(DEMO_PIN),
        ```
        and after the commit:
        ```python
        print(f"Seed complete. Ghost member PIN: {DEMO_PIN}")
        ```

### [Issue 52] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 29-31](backend/scripts/EGM.md#L29-L31) (Invariants)
*   **Discrepancy Description:** "The scripts add the backend directory to `sys.path`" — only `setup_db.py` does (`scripts/setup_db.py:7-8`); `seed_ghost_test.py` imports `courtpay.models…` directly with no `sys.path` manipulation, so it only works when the CWD is `backend/`.
*   **Rationale:** only `setup_db.py` does (`scripts/setup_db.py:7-8`); `seed_ghost_test.py` imports `courtpay.models…` directly with no `sys.path` manipulation, so it only works when the CWD is `backend/`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Confirmed: `backend/scripts/setup_db.py:7-8` appends the backend directory to `sys.path`; `backend/scripts/seed_ghost_test.py:5-7` imports `courtpay.models.tenant` with no such bootstrap. I ran it — `./.venv/bin/python scripts/seed_ghost_test.py` from `backend/` fails with `ModuleNotFoundError: No module named 'courtpay'`, and the drift's "it only works when the CWD is `backend/`" is itself inaccurate: Python puts the *script's* directory (`backend/scripts`) on `sys.path`, not the CWD, so the import fails from any directory unless the package is installed. The invariant as written ("so they can import `courtpay.config` regardless of the working directory they are launched from") is a true and useful statement of intent that only one of the two scripts honours, so the code is what changes.
*   ***Proposed Edit:***
    *   Location: backend/scripts/seed_ghost_test.py — module imports (lines 1-7)
    *   Change: add the same bootstrap `setup_db.py` uses, before the `courtpay` imports:
        ```python
        import asyncio
        import os
        import sys
        import uuid

        # Add the backend directory to sys.path so we can import courtpay.models
        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from courtpay.models.tenant import Tenant
        from courtpay.models.tenant_member import TenantMember
        from courtpay.config import settings
        ```

### [Issue 53] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 104-105](frontend/components/EGM.md#L104-L105) (Invariants)
*   **Discrepancy Description:** `DebtGraph` inlines a currency format (`new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' })`, `DebtGraph.tsx:84`), which contradicts this contract's own invariant that "a component in this directory must not inline a currency format".
*   **Rationale:** The shared `formatVnd` exists and is used elsewhere in the tree.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract's invariant is a true and enforceable house rule, and `formatVnd` is the sanctioned formatter (`lib/api/format.ts:37`, re-exported at `lib/api/index.ts:12`, already used by `components/BalanceBadge.tsx:2` in this same directory). The rule is scoped exactly to "this directory", and `components/DebtGraph.tsx` is in it, so the code — not the contract — is what is wrong. Note the sibling contracts `components/dashboard/EGM.md:23-24` and `components/finance/parts/EGM.md:36-37` state the same rule scoped to their own directories and are satisfied; narrowing this contract would break the three-way agreement instead of fixing the one violator.
*   ***Proposed Edit:***
    *   Location: `frontend/components/DebtGraph.tsx:82-88` (source file)
    *   Change: replace the inline formatter with the shared one — add `import { formatVnd } from '@/lib/api'` and render `{formatVnd(debt.amount)}` in place of `{new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' }).format(debt.amount)}`. `frontend/components/EGM.md` stays as written.

### [Issue 54] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 85-86](frontend/components/EGM.md#L85-L86) (Invariants)
*   **Discrepancy Description:** The invariant "The sidebar's collapse is a Tailwind width transition, not a GSAP tween" is not implemented: `AppSidebar.tsx:81-86` applies only `w-20` / `w-72` to the `<aside>` — the `transition-[width]` utility the code comment claims (`AppSidebar.tsx:53-54`) is absent from the class list, so the collapse snaps instead of transitioning.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The rule's stated intent — a CSS width transition rather than a GSAP width tween — is honoured by the code (the GSAP tween was removed), but the transition itself is missing, so the collapse snaps. The code comment at `AppSidebar.tsx:53-54` states the intended mechanism ("Width transition now driven by Tailwind (transition-[width] + w-* classes)"), so the contract and the code both already describe the intended behaviour and only the class list is short one utility. `frontend/components/parts/EGM.md:54-56` states the same invariant for the same `<aside>`; one source edit satisfies both contracts, so they stay in agreement.
*   ***Proposed Edit:***
    *   Location: `frontend/components/AppSidebar.tsx:81-86` (source file)
    *   Change: add the `transition-[width]` utility to the `<aside>` class list — `"... md:flex transition-[width]"` — so the width change animates via CSS. Both `frontend/components/EGM.md:85-86` and `frontend/components/parts/EGM.md:54-56` then read as written.

### [Issue 55] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 17-18](frontend/components/bank-configs/types/EGM.md#L17-L18) (Invariants)
*   **Discrepancy Description:** The invariant "The bank code carried by a `BankOption` is the value persisted on the user bank account and submitted with a transfer" is not grounded: the user bank account persists `bank_bin` (`settings/api/user-bank-account.ts`, `UserBankAccountUpdate.bank_bin`), which is populated from `BankOption.bin` (`settings/profile/BankConfigForm.tsx:135`, `:94`), and `BankOption.code` is not read anywhere in the frontend.
*   **Rationale:** The field named in the contract is the one field that is never persisted or submitted.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract names the wrong field: `BankOption.code` is dead weight, while `BankOption.bin` is the key the bank selector matches on (`components/bank-configs/BankSelector.tsx:35`) and the one persisted as `bank_bin` (`settings/profile/BankConfigForm.tsx:135`, `:94`). The sibling contract `frontend/components/settings/types/EGM.md:28-30` describes the same persisted shape in terms of `bank_bin`, so narrowing this contract to `bin`/`bank_bin` makes the pair agree; renaming the persisted field is out of scope and would break the backend contract.
*   ***Proposed Edit:***
    *   Location: `frontend/components/bank-configs/types/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The bank identifier carried by a `BankOption` is its `bin` field, and that value is what is persisted on the user bank account (`bank_bin`) and submitted with a transfer. `BankOption.code` is a display-only bank code and is never persisted or submitted."

### [Issue 56] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 9-10](frontend/components/bank-configs/types/EGM.md#L9-L10) (Interface)
*   **Discrepancy Description:** The interface description of `BankOption` ("identifier, display name, and the bank code") omits two fields the type declares and the code depends on: `bin` (the actual bank key — matched by `BankSelector` and persisted as `bank_bin`) and `shortName` (rendered in the selector dropdown and in the masked bank summary).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The type declares five fields (`components/bank-configs/types/bank-list.ts:3-9`); the interface text names three and omits the two the code actually depends on. The contract is a description of the module's surface, so the fix belongs in the contract. This is a completeness gap, not a behavioural defect.
*   ***Proposed Edit:***
    *   Location: `frontend/components/bank-configs/types/EGM.md` — Interface
    *   Change: replace the bullet with: "- `BankOption` — a selectable bank entry: `id`, `name`, `code` (display-only bank code), `bin` (the bank identifier matched by the selector and persisted as `bank_bin`), and `shortName` (the short label shown in the selector and the masked bank summary)."

### [Issue 57] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 43-46](frontend/components/cash-out/context/EGM.md#L43-L46) (Side Effects)
*   **Discrepancy Description:** The side effect "Performs network calls: … `/api/auth/register`" is ungrounded.
*   **Rationale:** `register()` (`context/auth.tsx`) calls only `authApi.sendCode(...)`, i.e. `POST /api/auth/register/send-code` (`lib/api/auth.ts:8`), and returns a placeholder response with empty `access_token` / `refresh_token` / `user_id`; no `/api/auth/register` request is ever issued (`lib/api/auth.ts` exposes only `register/send-code`, `register/verify-code`, `register/resend-code`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The endpoint list is stale relative to the API client: `lib/api/auth.ts:6-26` exposes exactly `register/send-code`, `register/verify-code` and `register/resend-code` plus `login` and `me`. The contract's Interface section already calls `register` a "deprecated legacy registration path", so the Side Effects line is the only place still naming a request that is never made. Narrowing the contract is correct here — the code is behaving as the legacy path intends (step 1 only).
*   ***Proposed Edit:***
    *   Location: `frontend/components/cash-out/context/EGM.md` — Side Effects
    *   Change: replace the network-call bullet with: "- Performs network calls: `/api/auth/me` on mount to restore the session, `/api/auth/login`, the two-step sign-up endpoints (`/api/auth/register/send-code`, `/api/auth/register/verify-code`, `/api/auth/register/resend-code`), and the session save/logout calls."

### [Issue 58] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 35-35](frontend/components/cash-out/context/EGM.md#L35-L35) (Invariants)
*   **Discrepancy Description:** The invariant "`logout` is idempotent and clears both tokens plus the persisted user" describes a persisted user that does not exist: the user is only ever React state (`useState<UserResponse | null>`); `logout()` removes the two token keys from `localStorage` and nulls the state.
*   **Rationale:** There is no user record in storage to clear.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract describes a storage record the provider never writes — `components/cash-out/context/auth.tsx:237-244` only removes `accessToken` / `refreshToken` from `localStorage` and resets state. Narrowing the wording keeps the useful half of the rule (logout clears the session and is safe to call twice) and drops the fictional one.
*   ***Proposed Edit:***
    *   Location: `frontend/components/cash-out/context/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `logout` is idempotent: it clears both token keys from `localStorage` and drops the in-memory user. No user record is persisted client-side, so there is nothing else to clear."

### [Issue 59] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 7-9](frontend/components/cash-out/ui/card/EGM.md#L7-L9) (Overview)
*   **Discrepancy Description:** The overview's architectural claim "the members feature ships its own [card primitive] and other features import from whichever tree they live in" is false: `frontend/components/members/ui/` contains only `badge`, `button`, `empty-state`, `member-action-dialog`, `side-panel`, `table`, `tabs` — there is no members card primitive.
*   **Rationale:** The cash-out card is the only card in the tree.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The Overview states an architectural fact that does not hold; `components/members/ui/` has no card, and the cash-out card is consumed by `dashboard`, `finance`, `copilot` and the components root (`components/cash-out/ui/card/index.ts` is the single entry point). The contract is describing the tree, so the fix belongs in the contract. This is also the drift that hides the tension with `frontend/components/EGM.md:79-81` ("A component belongs to the feature that uses it… never into a generic shared bag"); the accurate statement is what the code does.
*   ***Proposed Edit:***
    *   Location: `frontend/components/cash-out/ui/card/EGM.md` — Overview
    *   Change: replace the last two sentences with: "It is the only card primitive in the tree — the members feature ships no card of its own — so the dashboard, finance, copilot and members surfaces import it from here."

### [Issue 60] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 14-15](frontend/components/cash-out/ui/sheet/EGM.md#L14-L15) (Interface)
*   **Discrepancy Description:** `SheetPortal` and `SheetOverlay` are listed as interface members but are not exported: `sheet.tsx` exports only `Sheet, SheetTrigger, SheetClose, SheetContent, SheetHeader, SheetFooter, SheetTitle, SheetDescription`, so `index.ts`'s `export * from './sheet'` does not expose them either.
*   **Rationale:** Both are private helpers of `SheetContent`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The Interface section documents the module's public surface; `SheetPortal` and `SheetOverlay` are private to `SheetContent` (`components/cash-out/ui/sheet/sheet.tsx:23-33`, used only inside `SheetContent`). The contract is wrong about what is exported, and exporting the two helpers would widen the public API for no consumer — so the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/cash-out/ui/sheet/EGM.md` — Interface
    *   Change: delete the `SheetPortal` and `SheetOverlay` bullets and append to the `SheetContent` bullet: "`SheetContent` — the panel surface; accepts a `side` anchor and a `showCloseButton` flag. It renders the portal and overlay internally; `SheetPortal` and `SheetOverlay` are private helpers and are not exported."

### [Issue 61] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 36-39](frontend/components/copilot/EGM.md#L36-L39) (Side Effects)
*   **Discrepancy Description:** The side effect "`BankTransferQrRenderer` issues the follow-up transfer API call when the user confirms the QR … and navigates on some actions" is wrong on two counts: the follow-up calls go to `paymentApi.requestReview / approvePayment / rejectPayment` (`BankTransferQrRenderer.tsx:129-142`), i.e. the payment API, not a transfer API; and the renderer never navigates — it only reads route params via `useParams()` and contains no `router.push`/`replace`.
*   **Rationale:** The clipboard copy also targets `transfer_content`, not the QR payload.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** This is a factual description of a money-moving surface (requesting/approving a payment review) and it names the wrong API. The code is unambiguous: `components/copilot/BankTransferQrRenderer.tsx:100-122` dispatches `paymentApi.requestReview / approvePayment / rejectPayment`, there is no router call anywhere in the file, and the clipboard write at `:69-74` copies `qrResponse.transfer_content`. The contract is what is wrong; no code change is warranted.
*   ***Proposed Edit:***
    *   Location: `frontend/components/copilot/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- `BankTransferQrRenderer` issues the follow-up payment calls when the user confirms the QR — `paymentApi.requestReview` / `approvePayment` / `rejectPayment` for the transfer id — and copies the transfer content to the clipboard on request. It performs no navigation of its own."

### [Issue 62] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 30-31](frontend/components/copilot/EGM.md#L30-L31) (Invariants)
*   **Discrepancy Description:** The invariant "The debug panel is rendered only when `isDevEnv()` is true, so it can never ship to production" is not enforced by the component: `showDebugInfo` is a prop that defaults to `isDevEnv()` but can be passed `true` explicitly (`BaseToolRenderer.tsx:30`, `:57`), so the guarantee is a convention, not a constraint.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The prop is a deliberate, documented part of the renderer's public surface (`components/copilot/BaseToolRenderer.tsx:18`, `:30`) and the test suite drives it explicitly (`components/copilot/__tests__/BaseToolRenderer.test.tsx:16`, `:33`), so forcing `isDevEnv()` in the component would break the documented interface and the tests. The honest fix is to scope the guarantee to what the code actually enforces: off by default outside dev, opt-in by an explicit caller.
*   ***Proposed Edit:***
    *   Location: `frontend/components/copilot/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The debug panel is rendered only when the `showDebugInfo` prop is true. The prop defaults to `isDevEnv()`, so the panel is off in production unless a caller explicitly opts in."

### [Issue 63] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 35-36](frontend/components/copilot/parts/EGM.md#L35-L36) (Invariants)
*   **Discrepancy Description:** The invariant "`extractQrData` is only valid after `isQrResponse` returned true; it throws or returns `null` on a non-QR payload" is not implemented: `extractQrData` (`parts/bank-transfer-qr-payload.ts:62-68`) performs no validation, never throws, and returns `raw as BankTransferQRResponse` for *any* object — a non-QR payload is silently cast, not rejected or nulled.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract's neighbouring invariant already establishes the intended discipline ("`isMcpError` and `isQrResponse` are type guards — they narrow the payload and must be used before the corresponding extractor", `:33-34`), and `extractInitialQrResponse` honours it (`:73-75`). The gap is that `extractQrData` itself does not enforce the precondition, so a future caller can silently obtain a cast payload. Making the helper refuse a payload that is not a QR response is a small, contained change that keeps the stated guarantee true.
*   ***Proposed Edit:***
    *   Location: `frontend/components/copilot/parts/bank-transfer-qr-payload.ts:62-67` (source file)
    *   Change: validate before casting — after extracting `raw`, return `null` unless it carries the QR shape, e.g. `if (!raw || typeof raw !== 'object' || !('transfer_id' in raw) || !('qr_payload' in raw) || !('bank_account_number' in raw)) return null;` before `return raw as BankTransferQRResponse`. `frontend/components/copilot/parts/EGM.md:35-36` then reads as written.

### [Issue 64] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 37-39](frontend/components/copilot/parts/EGM.md#L37-L39) (Invariants)
*   **Discrepancy Description:** The invariant "`extractInitialQrResponse` returns the first QR response only — later responses in the same tool result are ignored, so the renderer always shows the initial QR" does not match the code: `extractInitialQrResponse` (`:73-75`) tests the whole value with `isQrResponse` and returns that single payload or `null`.
*   **Rationale:** It never scans a result for the first QR response among several.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract describes a scanning behaviour the helper never had; it is a guard, not a selector. The Interface entry at `:27-28` carries the same fiction. The contract is what changes; the behaviour (single payload or `null`) is what the single caller `BankTransferQrRenderer.tsx:30` depends on.
*   ***Proposed Edit:***
    *   Location: `frontend/components/copilot/parts/EGM.md` — Interface (`:27-28`) and Invariants (`:37-39`)
    *   Change: replace the Interface bullet with "- `extractInitialQrResponse(result)` — returns the QR payload when the unwrapped value is a QR response, otherwise `null`." and replace the invariant with "- `extractInitialQrResponse` guards with `isQrResponse` and returns that single payload or `null`. It does not scan a result for the first of several QR responses."

### [Issue 65] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 35-36](frontend/components/dashboard/EGM.md#L35-L36) (Side Effects)
*   **Discrepancy Description:** The side effect "The cards animate their entrance with GSAP and revert the timeline on unmount" is true only for `ActionQueue` (the sole `gsap` user under `dashboard/`, via `whenMotionAllowed`).
*   **Rationale:** `MyPositionCard`, `ThisMonthStats`, `QuickActionsCard` and `DashboardCharts` contain no animation code at all — they rely on CSS classes such as `animate-table` / `animate-page-in`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The plural "the cards" overstates a single-component fact; `components/dashboard/ActionQueue.tsx:5` is the only `gsap` import under `dashboard/`. The claim itself is true of `ActionQueue` — only its scope is wrong, so the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/dashboard/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- `ActionQueue` animates its entrance with GSAP through `whenMotionAllowed` and reverts the timeline on unmount; the other dashboard cards rely on CSS animation classes only."

### [Issue 66] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 11-12](frontend/components/events/EGM.md#L11-L12) (Interface)
*   **Discrepancy Description:** The interface entry "`EventModal` — the create / edit event dialog; `EventModalMode` selects between the two" misstates the discriminator: `EventModalMode = "create" | "view"` (`events/EventModal.tsx:39`).
*   **Rationale:** Editing is not a mode — it is a separate `editing` prop, and the view mode is read-only unless that prop is supplied (`event-modal-actions.ts:60`, `EventModal.tsx:203`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract documents a two-valued mode that does not exist; the real discriminator is `"create" | "view"` with an orthogonal `editing` boolean (`components/events/EventModal.tsx:39`, `:47`, `:157`, `:203`). A caller following the contract would pass the wrong mode. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/events/EGM.md` — Interface
    *   Change: replace the bullet with: "- `EventModal` — the create / view event dialog; `EventModalMode` selects between `\"create\"` and `\"view\"`. Editing an existing event is a separate `editing` prop — `\"view\"` is read-only unless `editing` is set."
    *   Change (companion): amend the `EventModalMode` bullet at `:16` to "- `EventModalMode` — the modal's mode discriminator: `\"create\" | \"view\"`."

### [Issue 67] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 35-36](frontend/components/events/api/EGM.md#L35-L36) (Invariants)
*   **Discrepancy Description:** The invariant "Mutating methods (`create`, update, delete, closeVoting, vote, unvote, convert) target a specific event id within the tenant path" does not hold for `create`: it POSTs to the collection endpoint `/api/tenants/{tenantId}/events` with no event id (`events/api/event.ts:23-28`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Creating a resource against the collection is the REST convention and the backend expects it (`components/events/api/event.ts:23-28`); the invariant's list wrongly includes `create`. The contract is wrong; the code needs no change.
*   ***Proposed Edit:***
    *   Location: `frontend/components/events/api/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Mutating methods that act on an existing event (`update`, `delete`, `closeVoting`, `vote`, `unvote`, `convert`) target a specific event id within the tenant path. `create` POSTs to the collection endpoint `/api/tenants/{tenantId}/events`."

### [Issue 68] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 21-22](frontend/components/events/hooks/EGM.md#L21-L22) (Invariants)
*   **Discrepancy Description:** The invariant "The default `delayMs` (260) matches the `SidePanel` exit animation length" is numerically wrong: `SidePanel` exits with a 0.2 s tween and unmounts after a 220 ms timer (`members/ui/side-panel/side-panel.tsx:100-118`), so 260 ms matches nothing.
*   **Rationale:** (The hook's own default is indeed 260 ms — `hooks/use-delayed-unmount.ts:13`.)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The hook's default is correct and matches its own callers; only the contract's explanation of *why* 260 is wrong (the panel's unmount timer is 220 ms, `components/members/ui/side-panel/side-panel.tsx:100-102`). The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/events/hooks/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The default `delayMs` (260) deliberately exceeds the `SidePanel` unmount grace of 220 ms, so the panel is still mounted when the exit tween has finished. Callers that use a different transition must pass an explicit value."

### [Issue 69] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 64-65](frontend/components/events/parts/EGM.md#L64-L65) (Invariants)
*   **Discrepancy Description:** The invariant "The action helpers are dependency-injected through `EventModalActionDeps` and produce their user-facing strings through `EventTranslator`" is violated by the same helpers: `event-modal-actions.ts:42,46` set the user-facing errors `"Invalid start time"` and `"Invalid end time"` as hard-coded English literals instead of going through `deps.t`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The house rule that user-facing copy goes through the locale translator is real and is enforced everywhere else in the feature (`components/events/parts/event-modal-actions.ts:36`, `:57` already call `deps.t(...)`). The two hard-coded English literals are the exception that breaks the translation path for Vietnamese users. The `deps` bag already carries a translator (`components/events/parts/event-modal-actions.ts:7`, `:17`), so the code — not the contract — is what is wrong.
*   ***Proposed Edit:***
    *   Location: `frontend/components/events/parts/event-modal-actions.ts:42` and `:46` (source file), plus the locale dictionaries
    *   Change: replace `deps.setError("Invalid start time")` with `deps.setError(deps.t("events.form.invalidStartTime"))` and `deps.setError("Invalid end time")` with `deps.setError(deps.t("events.form.invalidEndTime"))`; add `"events.form.invalidStartTime"` and `"events.form.invalidEndTime"` to `frontend/lib/i18n/locales/en/events.ts` and `frontend/lib/i18n/locales/vi/events.ts` (e.g. "Start time is invalid." / "Giờ bắt đầu không hợp lệ." and "End time is invalid." / "Giờ kết thúc không hợp lệ."). `frontend/components/events/parts/EGM.md:64-65` then reads as written.

### [Issue 70] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 28-29](frontend/components/finance/EGM.md#L28-L29) (Invariants)
*   **Discrepancy Description:** "`FinanceTabs` — the tab bar; exports the `FinanceTab` union" and the invariant "The tab bar is driven by the `FinanceTab` union; a new tab must be added to the union and to the tab bar together" both describe a discriminated union of tab ids.
*   **Rationale:** `FinanceTab` is an interface `{ value: string; label: string }` (`finance/FinanceTabs.tsx:5-8`) — `value` is an unconstrained `string`, so there is no union to extend and no compile-time link between the tab bar and its tabs.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The tab ids are open strings owned by the page (`app/(app)/t/[tenantId]/finance/page.tsx:342-348` supplies `activity`, `recurring`, `settle`) and the page switches on them itself (`finance/page.tsx:351`, `:357`, `:363`); a literal union in the shared component would not describe the coupling and could not be maintained while the ids stay dynamic. The contract is describing a type that does not exist, so the contract changes. The sibling contract `frontend/components/finance/parts/EGM.md` describes the same feature's status handling with the same "the shared helper is the source of truth" style, so both stay consistent once narrowed.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/EGM.md` — Interface (`:12`) and Invariants (`:28-29`)
    *   Change: replace the Interface bullet with "- `FinanceTabs` — the tab bar; renders the `FinanceTab` descriptors it is given." and replace the invariant with: "- The tab bar renders whatever `FinanceTab` descriptors the page passes it; `FinanceTab.value` is an open string, so the ids live with the finance page, which owns both the descriptor list and the matching tab content."

### [Issue 71] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 30-32](frontend/components/finance/EGM.md#L30-L32) (Invariants)
*   **Discrepancy Description:** The invariant "Every status label and tone in the hub comes from the shared finance status helper — a per-tab mapping would let the same status render differently in two tabs" is contradicted inside the same feature: `FinanceTabViews.tsx:91` defines a feature-local `getTransferStatusColor(status)` mapping (exported at `:604`) that is used for transfer rows, and `finance/parts/RecurringTabItemCard.tsx:52-55` maps the recurring status to its own tone classes.
*   **Rationale:** The per-tab mapping the invariant forbids is exactly what ships.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Two different things are being conflated. For the *transfer* family the helper does model the status (`TONES_BY_KIND["transfer:pending"]` etc., `components/finance/helpers/finance-status.ts:98-102`), so the local `getTransferStatusColor` is a genuine divergence — the same transfer status renders amber in the badge (`FinanceTabViews.tsx:392`) and accent-coloured in the icon (`:390`) — and the fix belongs in the code. For the *recurring* family the shared helper has no kind at all (`StatusKind` is `"cashout" | "payment" | "transfer" | "activity" | "batch"`, `finance-status.ts:9`), so the recurring card's own mapping is legitimate and the contract must be scoped to the families the helper actually covers.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/EGM.md` — Invariants (`:30-32`) **and** `frontend/components/finance/EGM.md` — Interface (`:9-11`)
    *   Change: replace the invariant with: "- Status labels and badge tones for the status families the shared helper covers (cash-out, payment, transfer, activity, batch) come from `finance/helpers/finance-status.ts`. A surface that renders a status outside those families — the recurring template's `active`/`paused` flag — maps it locally."
    *   Change (contract, companion): keep the `FinanceTabViews` bullet but note that `getTransferStatusColor` is a thin wrapper over the shared helper's transfer tone, so the public export stays while the mapping has a single owner.
    *   Change (code, companion): in `frontend/components/finance/FinanceTabViews.tsx` replace the local `getTransferStatusColor` switch (`:91-104`) with a delegation to the shared helper — `export function getTransferStatusColor(status: string) { return statusTone(status, "transfer"); }` (`statusTone` is already imported at `:28`) — so the transfer icon and the transfer badge (`:392`) render the same tone and the export the finance page imports (`app/(app)/t/[tenantId]/finance/page.tsx:16`, `:292`) keeps working. `frontend/components/finance/parts/EGM.md:34-35` is narrowed in the same edit so the two finance contracts agree.

### [Issue 72] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 16-18](frontend/components/finance/helpers/EGM.md#L16-L18) (Interface)
*   **Discrepancy Description:** Every helper signature in the contract has its arguments reversed. The contract documents `statusLabel(kind, raw)`, `statusTone(kind, raw)`, `statusPresentation(kind, raw)`; the implementation is `statusLabel(raw, kind)`, `statusTone(raw, kind)`, `statusPresentation(raw, kind)` (`helpers/finance-status.ts:120,129,134`), and every call site uses the raw status first (`finance/FinanceTabViews.tsx:185,220,279`; `finance/parts/SettleBatchList.tsx:104,139`).
*   **Rationale:** Following the contract would pass the kind as the status.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The implementation and every call site (plus the unit test at `components/finance/helpers/__tests__/finance-status.test.ts:11-33`) agree on `(raw, kind)`; the contract alone is reversed, and following it would break every caller. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/helpers/EGM.md` — Interface
    *   Change: replace the three bullets with: "- `statusLabel(raw, kind)` — the label for a raw status value of the given kind.", "- `statusTone(raw, kind)` — the Tailwind tone class for a raw status value of the given kind.", "- `statusPresentation(raw, kind)` — the combined `{ label, tone }` result." (kind is `StatusKind`; raw is the raw status string.)

### [Issue 73] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 21-22](frontend/components/finance/helpers/EGM.md#L21-L22) (Invariants)
*   **Discrepancy Description:** The invariant "The helper is pure and never calls the translator itself: the caller passes a `t` function so the label stays translatable at the call site" describes a `t` parameter that does not exist.
*   **Rationale:** `statusLabel` takes only `(raw, kind)` and returns hard-coded English strings from module-level tables (`CASH_OUT_LABELS.open = "Open"`, `ACTIVITY_LABELS.CREATE_CASH_OUT = "Created expense"`, …). The labels are not translated at the call site; the file comment at `finance-status.ts:5-6` promises a translator the code never accepts.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The *stated intent* — labels stay translatable — is the one the whole tree depends on, and the code does not honour it: the tables at `components/finance/helpers/finance-status.ts:17-48` are English literals and the helper takes no translator. Rather than bless untranslated user-facing copy with a narrowed contract, the helper should accept the translator the contract already documents. The scope-qualified half of the rule ("never calls the translator itself" — the helper stays pure) is kept; only the missing parameter is added.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/helpers/finance-status.ts:120-137` (source file) and `frontend/components/finance/helpers/EGM.md:21-22`
    *   Change: change the signatures to `statusLabel(raw: string | null | undefined, kind: StatusKind, t?: (key: string) => string)`, `statusTone(raw, kind)` and `statusPresentation(raw, kind, t?)`, and resolve each label through `t` (falling back to the English table when `t` is absent or the key is missing). Change the module tables from English literals to locale keys (`finance.status.cashout.open`, `finance.status.activity.CREATE_CASH_OUT`, …) and add those keys to `frontend/lib/i18n/locales/en/finance.ts` and `.../vi/finance.ts`; pass the caller's `t` at `frontend/components/finance/FinanceTabViews.tsx:185,220,279,313,392,411` and `frontend/components/finance/parts/SettleBatchList.tsx:104,139`.
    *   Change (contract, companion): keep the invariant as written but make the parameter explicit: "- The helper is pure: it never calls the translator itself, it receives one. `statusLabel(raw, kind, t)` resolves the label through `t` (falling back to the English table), so a status label stays translatable at the call site."
    *   Change (companion): replace the stale promise in the file comment at `frontend/components/finance/helpers/finance-status.ts:5-6` with a description of the `t` parameter.

### [Issue 74] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 28-29](frontend/components/finance/helpers/EGM.md#L28-L29) (Invariants)
*   **Discrepancy Description:** The invariant "Activity entity labels are derived from the raw enum names the backend emits for `CREATE_CASH_OUT`-style action enums" conflates two tables: `activityEntityLabel` maps *entity types* (`cash_out`, `payment`, `transfer`, `settlement`, `member`, `tenant`), while the `CREATE_CASH_OUT`-style *action* enums live in the separate `ACTIVITY_LABELS` table used by `statusLabel(raw, "activity")`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Two distinct lookups are documented as one: `activityEntityLabel` reads `ACTIVITY_ENTITY_LABELS` (`components/finance/helpers/finance-status.ts:69-76`, `:78-81`) while the action enums are read from `ACTIVITY_LABELS` (`:50-68`). The contract is a description, so it is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/helpers/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Two tables are involved and must not be conflated: `activityEntityLabel` maps the raw *entity type* (`cash_out`, `payment`, `transfer`, `settlement`, `member`, `tenant`), while `statusLabel(raw, \"activity\")` maps the raw *action* enum (`CREATE_CASH_OUT`, `CLOSE_CASH_OUT`, …) from the separate activity-label table."

### [Issue 75] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 34-35](frontend/components/finance/parts/EGM.md#L34-L35) (Invariants)
*   **Discrepancy Description:** The invariant "Status labels and tones come from the shared finance status helper, not from a per-card mapping — every finance surface renders a status identically" is violated by `RecurringTabItemCard.tsx:52-55,83-84`, which maps the recurring status to its own tone classes and its own translation keys (`recurring.status.active` / `recurring.status.paused`) instead of the shared helper.
*   **Rationale:** (`SettleBatchList.tsx:104,139` does use the shared helper, so the two render paths diverge.)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The recurring template's `active`/`paused` flag is not a status the shared helper models — `StatusKind` has no `recurring` member (`components/finance/helpers/finance-status.ts:9`) — so this surface legitimately keeps a local mapping (and it is localised, unlike the English literals of the shared helper). The absolute "every finance surface" claim cannot be true of a family the helper does not carry, so the contract must be scoped. This is the same edit as the sibling `frontend/components/finance/EGM.md:30-32` bullet; both contracts are narrowed in the same pass so they agree.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/parts/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Status labels and badge tones for the families the shared finance status helper covers (cash-out, payment, transfer, activity, batch) come from that helper, not from a per-card mapping. The recurring template's `active`/`paused` flag is outside those families and is mapped by `RecurringTabItemCard`."

### [Issue 76] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 38-39](frontend/components/finance/parts/EGM.md#L38-L39) (Invariants)
*   **Discrepancy Description:** The invariant "The activity views are two renderings of the same filtered list: the 'all' view and the 'selected filter' view must apply the same filter semantics" describes two renderings of one list.
*   **Rationale:** `ActivityAllView` renders count tiles plus the filter bar (`ActivityCountTiles`, `ActivityFilterBar` — `finance/parts/ActivityAllView.tsx:47-53`); `ActivitySelectedView` renders the four ledger views filtered by `active` (`finance/parts/ActivitySelectedView.tsx:31-35`). One is a count summary, the other a filtered ledger.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The two components have genuinely different jobs — one is a summary with tiles, the other a ledger — so "must apply the same filter semantics" is not a rule the code could satisfy without changing the UI. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/parts/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `ActivityAllView` is the summary tab: count tiles plus the filter bar. `ActivitySelectedView` is the ledger tab: the four ledger views (`ExpensesView`, `PaymentsView`, `TransfersView`, `HistoryView`) rendered for the currently selected filter."

### [Issue 77] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 29-29](frontend/components/finance/ui/dialog/EGM.md#L29-L29) (Invariants)
*   **Discrepancy Description:** The invariant "All slot components are presentational and forward refs and native props" is false for two of the seven slots: `DialogHeader` and `DialogFooter` are plain function components (`finance/ui/dialog/dialog.tsx`, `const DialogHeader = ({ className, ...props }) => …`), while only `DialogTitle` and `DialogDescription` use `React.forwardRef`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The useful half of the rule — the slots are presentational and spread native props — holds for all seven (`components/finance/ui/dialog/dialog.tsx:206-217`, `:247-256` spread `...props`); only ref-forwarding is limited to the four slots that need it. No consumer passes a ref to the header or footer, so the contract should describe that instead of over-claiming.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/ui/dialog/EGM.md` — Invariants
    *   Change: replace the bullet with: "- All slot components are presentational and spread native props. `DialogTrigger`, `DialogContent`, `DialogTitle` and `DialogDescription` additionally forward refs; `DialogHeader` and `DialogFooter` are layout-only wrappers and do not."

### [Issue 78] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 33-36](frontend/components/finance/ui/dialog/EGM.md#L33-L36) (Side Effects)
*   **Discrepancy Description:** The side effect "The open dialog … marks the rest of the document `aria-hidden`" is not implemented: `dialog.tsx` contains no `aria-hidden` handling anywhere (the modal only sets `role="dialog"` and `aria-modal="true"` on the panel).
*   **Rationale:** Focus trapping and focus restoration are implemented.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** `aria-modal="true"` (`components/finance/ui/dialog/dialog.tsx:188`) is the modern equivalent of `aria-hidden`-ing the rest of the document, and the panel also traps Tab and restores focus (`:119-171`), so the *intent* of the bullet is met by a different mechanism. The contract names a mechanism the code never uses; the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/finance/ui/dialog/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- The open dialog exposes the panel with `role=\"dialog\"` and `aria-modal=\"true\"`, traps Tab inside the panel and restores focus to the trigger on close."

### [Issue 79] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 24-25](frontend/components/forms/EGM.md#L24-L25) (Invariants)
*   **Discrepancy Description:** The invariant "`MemberPicker` works with `MemberOption` values — the member id and the display name — and reports the selected id through `onChange`" misstates the component's API.
*   **Rationale:** `MemberPicker` has no `onChange`; its props are `members`, `selected: Set<string>`, `onToggle(id: string)`, `cols` (`forms/MemberPicker.tsx:12-17`). Selection is a `Set` of ids toggled through `onToggle`, not a single id reported upward.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** A consumer following the contract would pass an `onChange` that the component ignores, and would expect a single-selection model the component does not implement. The contract is what changes; the multi-select `Set`/`onToggle` API is the intended one.
*   ***Proposed Edit:***
    *   Location: `frontend/components/forms/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `MemberPicker` works with `MemberOption` values — the member id and the display name — and holds multi-selection as a `Set<string>` of ids; each tile toggles its id through `onToggle(id)`. There is no single-value `onChange`."
    *   Change (companion): amend the Interface bullet at `:10` to "- `MemberPicker` — the member selector; props `members`, `selected: Set<string>`, `onToggle(id)`, optional `cols`; exports `MemberOption`."

### [Issue 80] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 11-12](frontend/components/forms/EGM.md#L11-L12) (Interface)
*   **Discrepancy Description:** "`SplitEditor` — the equal / custom / percentage split editor" names modes that do not exist.
*   **Rationale:** `SplitMode` is `"equal" | "exact" | "percent" | "shares"` (`forms/SplitEditor.tsx:16`); there is no `custom` and no `percentage` mode, and `shares` is undocumented in the contract.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The four mode ids are the real ones (`components/forms/SplitEditor.tsx:16`); only the contract's list is wrong. Naming the wrong modes would mislead a caller about which split semantics the editor supports.
*   ***Proposed Edit:***
    *   Location: `frontend/components/forms/EGM.md` — Interface
    *   Change: replace the bullet with: "- `SplitEditor` — the equal / exact / percent / shares split editor; exports `SplitMember`."

### [Issue 81] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 26-27](frontend/components/forms/EGM.md#L26-L27) (Invariants)
*   **Discrepancy Description:** The invariant "`SplitEditor` edits the split values of one line item and never mutates the item it is given; it emits a new object" describes a line-item-level editor.
*   **Rationale:** `SplitEditor` receives no line item at all — it takes `(members, mode, splits, amount, onChange)` and emits a new *splits record* (`forms/SplitEditor.tsx:18-22`, `:50`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The component is a splits-record editor, not a line-item editor; the contract's "never mutates the item it is given" refers to an input that does not exist. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/forms/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `SplitEditor` edits one member's share in a splits record: it takes `(members, mode, splits, amount, onChange)` and emits a new splits record, never mutating the one it was given."

### [Issue 82] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 22-23](frontend/components/forms/EGM.md#L22-L23) (Invariants)
*   **Discrepancy Description:** The invariant "Numeric fields go through the numeric-input helpers, so the stored value can never contain a non-digit character" does not hold for the feature's own amount field: `AmountInput` (`forms/AmountInput.tsx`) never imports `forms/helpers/numeric-input`; it uses a native `type="number"` input and `Math.floor(Number(raw))`.
*   **Rationale:** The shared helpers are used only by ad-hoc call sites (`cash-out/parts/CashOutBasicInfoCard.tsx:120`, `forms/parts/LineItemHeaderFields.tsx:76,101,129`, `transactions/parts/TransactionFormFields.tsx:129`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The *guarantee* the invariant protects — a non-digit never reaches the state — does hold for `AmountInput`, because it commits a `number` (`Math.floor(Number(raw))`, `components/forms/AmountInput.tsx:39-43`) and a native `type="number"` control cannot emit letters; what is false is the stated *mechanism*. Swapping `AmountInput` to the text helpers would change its rounding semantics (the helpers `parseInt` the stripped digits, `forms/helpers/numeric-input.ts:22-26`), so the contract should state the mechanism that is actually used rather than force a behaviour change.
*   ***Proposed Edit:***
    *   Location: `frontend/components/forms/EGM.md` — Invariants
    *   Change: replace the bullet with: "- A numeric field never stores a non-digit. Free-text numeric inputs use the shared `numeric-input` helpers (`digitsOnly` / `numericInputChange`); `AmountInput` uses a native `type=\"number\"` control and commits `Math.floor(Number(raw))`, so its value is always an integer."

### [Issue 83] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 30-31](frontend/components/forms/EGM.md#L30-L31) (Invariants)
*   **Discrepancy Description:** The invariant "The primitives are fully controlled and hold no state beyond the transient input buffer the amount field needs" presumes a transient buffer in the amount field; `AmountInput` holds no state at all (fully controlled, no buffer).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract invents a state buffer that does not exist (`components/forms/AmountInput.tsx:30-49` renders straight from props; `MemberPicker` and `SplitEditor` are equally stateless apart from `SplitEditor`'s `useMemo`). The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/forms/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The three primitives are fully controlled and hold no internal state of their own — not even a transient input buffer."

### [Issue 84] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 30-32](frontend/components/landing/EGM.md#L30-L32) (Invariants)
*   **Discrepancy Description:** The invariant "The page's scroll choreography lives in `landing-animations.ts`; the section components never start an independent global timeline — they expose their refs and let the controller drive them" is contradicted by the page: `LandingView.tsx` contains its own ~1500-line inline GSAP choreography (`:145` onward) and never imports `landing-animations`.
*   **Rationale:** `runLandingAnimations` and `createHeroParallaxHandler` are exported from `landing-animations.ts` but referenced nowhere in the repository, so the documented controller is dead code and the "single source of choreography" does not exist.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The code is the source of truth for where the choreography lives: `components/landing/LandingView.tsx:145+` drives the page, and `components/landing/landing-animations.ts` exports `runLandingAnimations` (`:482`) and `createHeroParallaxHandler` (`:23`) that no caller uses. Rewriting a 1500-line landing page is out of scope for a contract fix, so the contract is narrowed to the truth and the dead module is called out.
*   ***Proposed Edit:***
    *   Location: `frontend/components/landing/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The landing page's scroll choreography lives inline in `LandingView.tsx`, which drives the sections by class-name selector. The section components under `landing/parts/` start no timeline of their own. `landing-animations.ts` still exports the `runLandingAnimations` / `createHeroParallaxHandler` helpers, but nothing calls them today — they are a dormant controller, not the live source of choreography."

### [Issue 85] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 33-33](frontend/components/landing/EGM.md#L33-L33) (Invariants)
*   **Discrepancy Description:** The invariant "Every animation is skipped when the reader asked for reduced motion" is only partly honoured, and not in the module the contract points at: `landing-animations.ts` contains no `prefers-reduced-motion` check at all, while `LandingView.tsx` reads the media query in two places (`:124`, `:161`) and short-circuits only some of its timelines.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The reduced-motion behaviour is real but partial and lives in the page, not in the module the invariant points at: `components/landing/LandingView.tsx:124` gates the Lenis scroll loop and `:161` gates the matchMedia-driven timelines, while `components/landing/landing-animations.ts` has no check. The absolute "every animation" claim is false and the contract must state the scope that holds.
*   ***Proposed Edit:***
    *   Location: `frontend/components/landing/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The page honours the reduced-motion preference where it starts its own motion: the Lenis smooth-scroll loop and the matchMedia-driven entrance timelines are skipped when the reader asked for reduced motion. The section components under `landing/parts/` hold no timeline of their own, so they add nothing to animate."

### [Issue 86] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 45-46](frontend/components/landing/EGM.md#L45-L46) (Side Effects)
*   **Discrepancy Description:** The side effect "The confetti cannon injects and removes transient DOM nodes for the confetti particles" misstates the mechanism: `landing/ConfettiCannon.ts` is a canvas particle renderer (`ctx.fill…` in `requestAnimationFrame`), it never creates or removes DOM nodes.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** `createConfettiCannon(canvas)` draws into a `<canvas>` the page already renders (`components/landing/LandingView.tsx` holds `confettiCanvasRef`; `components/landing/ConfettiCannon.ts:52-53`, `:160-197`). The contract names a DOM mechanism the code does not use; the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/landing/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- The confetti cannon draws its particles onto a `<canvas>` element with `requestAnimationFrame`; it creates and removes no DOM nodes."

### [Issue 87] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 47-48](frontend/components/landing/EGM.md#L47-L48) (Side Effects)
*   **Discrepancy Description:** The side effect "The view reads the signed-in user through the auth context and can trigger a logout" is not implemented: `LandingView` receives `user` and `onLogout` as props (`landing/LandingView.tsx:50-52,100`) and never imports `useAuth` from the members context.
*   **Rationale:** The logout is a prop callback, not a context-driven action.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The context read happens one level up: `app/page.tsx:18` renders `<LandingView user={user} onLogout={logout} />` from `useAuth()`. The view itself is presentational in this respect, so the contract must say where the read happens.
*   ***Proposed Edit:***
    *   Location: `frontend/components/landing/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- The view receives the signed-in user and a logout callback as props; the page (`app/page.tsx`) reads them from the auth context and passes them down."

### [Issue 88] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 49-49](frontend/components/landing/EGM.md#L49-L49) (Side Effects)
*   **Discrepancy Description:** The side effect "No network calls of its own beyond the copilot/chat surfaces it embeds" names surfaces that do not exist — there is no CopilotKit/copilot surface anywhere under `landing/`; the embedded chat panel is a static mock (`HandoffChatPanel.tsx`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The landing tree has no copilot import at all — `components/landing/` imports only its own sections plus `components/members/ui/button` and the locale context — and `HandoffChatPanel` is a static mock. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/landing/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- The view makes no network calls of its own; the embedded handoff chat panel is a static mock."

### [Issue 89] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 25-26](frontend/components/landing/parts/EGM.md#L25-L26) (Invariants)
*   **Discrepancy Description:** The invariant "Animations are opt-in through the landing animation refs and are skipped under reduced motion (see `../landing-animations.ts`)" rests on a module that is unused (see `landing/EGM.md`): no landing part registers refs with any controller, and `landing-animations.ts` has no reduced-motion branch.
*   **Rationale:** The side effect "The sections that animate register their element refs with the parent's animation controller; no part starts an independent global timeline" is likewise ungrounded — the parts contain no ref registration and no timelines; the parent's `LandingView.tsx` drives the DOM by class-name selectors instead.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** `components/landing/parts/*.tsx` contain no `gsap` import and no ref registration (verified: the only animation code under `landing/` is in `LandingView.tsx`), so the "opt-in through the landing animation refs" mechanism does not exist. The sibling contract `frontend/components/landing/EGM.md:30-32` is narrowed in the same pass (Issue 32), so the two landing contracts describe the same architecture afterwards.
*   ***Proposed Edit:***
    *   Location: `frontend/components/landing/parts/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The parts hold no animation of their own: they expose no animation refs and start no timeline. The page animates them by class-name selector, and honours the reduced-motion preference where it starts its own motion — see `../EGM.md`."
    *   Change (companion): replace the Side Effects bullet at `frontend/components/landing/parts/EGM.md:29-30` with: "- The sections do not register element refs with an animation controller and start no independent global timeline; the parent page drives their DOM directly."

### [Issue 90] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 76-78](frontend/components/members/EGM.md#L76-L78) (Invariants)
*   **Discrepancy Description:** The invariant "The plaintext PIN is shown once, in `PinRevealDialog`, together with the member's phone number so the admin can hand both over" is only half true and misses the main reset path.
*   **Rationale:** `PinRevealDialog` is used solely by `CreateMemberForm` (`members/CreateMemberForm.tsx:54`); the reset flow reveals the new PIN in `ResetPinDialog`'s own success phase (`members/ResetPinDialog.tsx:142-165`, with its own `new-pin` / `copy-new-pin` test ids), and that dialog shows the PIN **without** the member's phone number.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The security-relevant half of the rule — the plaintext PIN is shown once, to the admin, and never persisted — does hold in both paths (`components/members/PinRevealDialog.tsx:86-140`, `components/members/ResetPinDialog.tsx:142-165`; neither writes to storage). What is false is the single-location claim and the "together with the phone number" claim for the reset path: `ResetPinDialog` receives only `tenantId`, `memberId`, `memberName` (`ResetPinDialog.tsx:17-24`), so the phone is simply not available there. The contract is what changes; forcing the phone into the reset dialog would require a new API call and is out of scope.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The plaintext PIN is shown once per issuance and never persisted client-side: after creation in `PinRevealDialog` (PIN together with the member's phone number), and after a reset in `ResetPinDialog`'s success phase (PIN and a copy button; the member's phone number is not shown there — the reset dialog does not receive it)."

### [Issue 91] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 52-53](frontend/components/members/EGM.md#L52-L53) (Interface)
*   **Discrepancy Description:** The interface entry "`PinRevealDialog` — props `pin` (null keeps it closed), optional `memberPhone`, `memberName`, `onClose`" misstates optionality and the open rule: `memberName` is required (`memberName: string`), and a `null` pin does *not* keep the dialog closed when a phone number is present — `open={hasPin || hasPhone}` (`members/PinRevealDialog.tsx:78-81`), in which case the dialog shows the phone-only body.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** `memberName` is a required prop of the component (`components/members/PinRevealDialog.tsx:23`), and the dialog opens on a phone number alone, which the contract's "null keeps it closed" phrasing denies. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/EGM.md` — Interface
    *   Change: replace the bullet with: "- `PinRevealDialog` — props `pin` (null shows no PIN), optional `memberPhone`, required `memberName`, `onClose`. The dialog is open when either a PIN or a phone number is present; with a phone number only it renders the phone-only body."

### [Issue 92] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 97-97](frontend/components/members/EGM.md#L97-L97) (Side Effects)
*   **Discrepancy Description:** The side effect "The side panels animate with GSAP and honour the reduced-motion preference" is half true: `SidePanel` does animate with GSAP, but it contains no `prefers-reduced-motion` branch and no `whenMotionAllowed` call (`members/ui/side-panel/side-panel.tsx` — the only reduced-motion handling in that file is absent), so a reduced-motion reader still gets the slide/scale tweens.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The reduced-motion half of the rule is a genuine accessibility guarantee that every other animated surface in the tree honours through the shared hook (`components/motion/hooks/use-prefers-reduced-motion.ts:25`, used by `components/AppSidebar.tsx:40`, `components/CopilotSidePanel.tsx:27`) or through `whenMotionAllowed` (`components/motion/when-motion-allowed.ts`). `components/members/ui/side-panel/side-panel.tsx` imports `gsap` directly (`:5`) and has no gate at all. The contract states the intent correctly; the code is what violates it.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/ui/side-panel/side-panel.tsx:1-140` (source file)
    *   Change: gate the panel tweens on the shared hook — `import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion"`, read it in `SidePanel`, and when it is true skip the enter/exit tweens (set the panel's final transform/opacity directly instead of animating to it) in both the enter effect (`:118-140`) and the exit effect (`:76-105`). `frontend/components/members/EGM.md:97` then reads as written.

### [Issue 93] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 35-36](frontend/components/members/EGM.md#L35-L36) (Interface)
*   **Discrepancy Description:** The interface lists "`MemberForm` (feature root) — the shared member form" among the members feature's components.
*   **Rationale:** The file is `frontend/components/MemberForm.tsx` — it lives in the components root, not in `frontend/components/members/`, and the root contract (`components/EGM.md`) is the one that owns it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The members contract claims a file it does not contain; the root contract already lists `MemberForm` under Forms (`frontend/components/EGM.md:44-45`). Duplicating the entry in two contracts makes it look like two components; the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/EGM.md` — Interface
    *   Change: delete the `MemberForm` bullet and add to the end of the Forms group: "- The shared member form `MemberForm` lives at the components root (`frontend/components/MemberForm.tsx`) and is documented in [the root contract](../EGM.md) — it is not a members-directory module."

### [Issue 94] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 48-50](frontend/components/members/parts/EGM.md#L48-L50) (Side Effects)
*   **Discrepancy Description:** The side effect "The restore dialog and the settle modal issue their own member / settlement API calls and surface failures through the `sonner` toast" is not true of the parts themselves: `parts/ArchiveRestoreDialog.tsx` only renders the feature-root `RestoreMemberDialog` (which owns `memberApi.restore` and the toast), and `parts/DebtSettleModal.tsx` only renders the transactions-layer `SettlementQrModal` (which owns the settlement calls).
*   **Rationale:** Neither parts module issues an API call or surfaces a toast.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The API calls are real, they are simply owned by the composed dialogs, not by these adapters (`components/members/parts/ArchiveRestoreDialog.tsx:3`, `:22-29`; `components/members/parts/DebtSettleModal.tsx:3`, `:24-35`). The parts are presentational adapters, so the contract must attribute the calls correctly.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/parts/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- The parts issue no API calls of their own: `ArchiveRestoreDialog` renders the feature-root `RestoreMemberDialog`, which owns the `memberApi.restore` call and the `sonner` toast, and `DebtSettleModal` renders the transactions-layer `SettlementQrModal`, which owns the settlement calls."

### [Issue 95] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 38-39](frontend/components/members/parts/EGM.md#L38-L39) (Invariants)
*   **Discrepancy Description:** The invariant "The restore flow always goes through `ArchiveRestoreDialog`; the table's restore trigger only selects the member, the dialog owns the confirmation" names `ArchiveRestoreDialog` as the confirmation owner, but it is a thin adapter: the confirm dialog and the `memberApi.restore` call live in `members/RestoreMemberDialog.tsx` (`RestoreMemberDialog.tsx:33-40`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant attributes ownership of a destructive confirmation to the wrong module, which matters because the restore call and the confirmation live in different files (`components/members/parts/ArchiveRestoreDialog.tsx:19-30` vs `components/members/RestoreMemberDialog.tsx:33-49`). The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/parts/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The restore flow always goes through `ArchiveRestoreDialog`, which is a thin adapter: the table's restore trigger only selects the member, and the confirmation UI plus the `memberApi.restore` call are owned by the feature-root `RestoreMemberDialog`."

### [Issue 96] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 36-38](frontend/components/members/types/EGM.md#L36-L38) (Invariants)
*   **Discrepancy Description:** The invariant "`ActivityLogResponse` uses the raw backend action enums (`CREATE_CASH_OUT`, `CLOSE_CASH_OUT`, …); the friendly labels live in the finance status helper" does not match the type or its consumers: `ActivityLogResponse.action` is an unconstrained `string` (`members/types/activity.ts:12`), and the feature that renders it — the activity feed — labels *dot-notation* event names (`share_token.rotated`, `member.archived`, `member.restored`, `activity/ActivityEntry.tsx:11-15`), which are a different vocabulary from the finance helper's `CREATE_CASH_OUT` table.
*   **Rationale:** (no separate rationale clause in the finding — the drift bullet is a single sentence carrying both the claim and its evidence)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The type is deliberately open (`components/members/types/activity.ts:9`) so it can carry both vocabularies, and the renderer owns its own label table (`components/activity/ActivityEntry.tsx:11-15`). The contract asserts a typing discipline the code does not have and points at the wrong label source; the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/types/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `ActivityLogResponse.action` is an open string: it carries the backend's uppercase action enums (`CREATE_CASH_OUT`, `CLOSE_CASH_OUT`, …) on some rows and the dot-notation event names (`share_token.rotated`, `member.archived`, `member.restored`) on others. The friendly labels live with the component that renders the feed — `components/activity/ActivityEntry.tsx` — not in the finance status helper."

### [Issue 97] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 29-30](frontend/components/members/ui/member-action-dialog/EGM.md#L29-L30) (Invariants)
*   **Discrepancy Description:** The invariant "All user-visible strings come from the caller (and are usually supplied through the locale context by the calling form)" is contradicted by the component's own cancel label: `resolvedCancelLabel = cancelLabel ?? t("common.cancel")` (`members/ui/member-action-dialog/member-action-dialog.tsx:56`) — the dialog supplies its own locale string when the caller omits `cancelLabel`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The fallback is a *localised* string — it goes through `useLocale()`, not a hard-coded literal — so the intent of the rule (no hard-coded copy) still holds; what the contract misses is the single exception. Since `cancelLabel` is optional by design (`member-action-dialog.tsx:21`) and its only caller supplies one anyway (`components/members/RestoreMemberDialog.tsx:62`), the honest fix is to document the fallback rather than change the API.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/ui/member-action-dialog/EGM.md` — Invariants
    *   Change: replace the bullet with: "- All user-visible strings come from the caller (and are usually supplied through the locale context by the calling form). The one exception is the cancel label: when the caller omits `cancelLabel` the dialog falls back to the shared `common.cancel` string from the locale context."

### [Issue 98] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 35-36](frontend/components/members/ui/side-panel/EGM.md#L35-L36) (Side Effects)
*   **Discrepancy Description:** The side effect "Traps focus while open and returns focus to the previously focused element on close" is not implemented.
*   **Rationale:** `side-panel.tsx` handles `Escape` and the body scroll lock and runs the GSAP tweens, but contains no focus trap and no focus restoration.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The panel is a modal surface (`role="dialog"`, `aria-modal="true"` — `components/members/ui/side-panel/side-panel.tsx:183-184`), so focus containment and restoration are a genuine a11y guarantee, and the sibling hand-rolled dialog in this tree already implements exactly that pattern (`components/finance/ui/dialog/dialog.tsx:119-171`). The contract states the intent correctly; the code is what violates it.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/ui/side-panel/side-panel.tsx:43-140` (source file)
    *   Change: implement focus management in the panel — remember `document.activeElement` when the panel opens, move focus to the panel (or its first focusable) on open, cycle `Tab`/`Shift+Tab` inside the panel while it is open, and restore focus to the remembered element when it closes, mirroring the implementation in `components/finance/ui/dialog/dialog.tsx:119-171`. `frontend/components/members/ui/side-panel/EGM.md:35-36` then reads as written.

### [Issue 99] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 27-27](frontend/components/members/ui/side-panel/EGM.md#L27-L27) (Invariants)
*   **Discrepancy Description:** The invariant "An accessible label is required for the panel region (`ariaLabel`)" conflicts with the interface entry that lists `ariaLabel` as optional, and with the code: `aria-label={ariaLabel}` may render `undefined` (`side-panel.tsx`, panel div), and the close button falls back to `aria-label="Close"` — the region is not guaranteed to be labelled.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** `ariaLabel` is optional in the props (`components/members/ui/side-panel/side-panel.tsx:38`) and every current caller passes one (`components/events/DayPanel.tsx:164`, `components/events/EventModal.tsx:227`, `components/members/ArchiveSidePanel.tsx:91`, `components/members/DebtListPanel.tsx:137`, `components/members/MemberDetailSidePanel.tsx:115`), so the panel is labelled in practice — but the contract states it as a guarantee the type does not enforce. The contract is what changes; making the prop required would be a breaking API change for a shared primitive.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/ui/side-panel/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Callers should pass `ariaLabel` so the panel region carries an accessible name; the prop is optional, and when it is omitted the region has no `aria-label` (the close button then falls back to `aria-label=\"Close\"`)."

### [Issue 100] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 13-13](frontend/components/members/ui/side-panel/EGM.md#L13-L13) (Interface)
*   **Discrepancy Description:** The interface section omits three exported members of the module: `SidePanelHeader`, `SidePanelTitle` and `SidePanelDescription` (`side-panel.tsx`, exported at the bottom of the file and used by `members/DebtListPanel.tsx` and other panels).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** All three are exported (`components/members/ui/side-panel/side-panel.tsx:263-267`) and consumed by member surfaces (`components/members/parts/ArchivePanelHeader.tsx:21-26`, `components/members/parts/DebtSummaryHeader.tsx:34-44`), so the public-surface list is incomplete. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/members/ui/side-panel/EGM.md` — Interface
    *   Change: after the `SidePanel` bullet add: "- `SidePanelHeader`, `SidePanelTitle`, `SidePanelDescription` — the panel's header, title and description slots."

### [Issue 101] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 36-37](frontend/components/motion/EGM.md#L36-L37) (Invariants)
*   **Discrepancy Description:** The invariant "The motion primitives are the only sanctioned animation surface — a feature must not import GSAP timelines directly instead of these helpers" is contradicted across the tree: `gsap` is imported directly by feature code — `members/ui/side-panel/side-panel.tsx:4`, `notifications/handlers/TransferApprovalAction.tsx:4`, `notifications/handlers/SettlementConfirmAction.tsx:4`, `parts/copilot-panel-animations.ts`, `cash-out/CashOutDetailPanel.tsx:4`, `landing/LandingView.tsx:7` — bypassing `whenMotionAllowed` and the reduced-motion gate in several cases.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** This is the archetypal house rule stated as an absolute: a ban on *importing* GSAP cannot hold while the sanctioned helper itself is GSAP-based and takes a setup callback that calls `gsap` (`components/motion/when-motion-allowed.ts`). The invariant's real intent — no animation runs without the reduced-motion gate and no timeline outlives its component — is enforceable and is what the neighbouring invariants already state (`:25-28`). The two genuinely ungated call sites are covered by their own issues (Issue 40 for `side-panel.tsx`, Issue 61 for `parts/copilot-panel-animations.ts`); the rest (`TransferApprovalAction`, `SettlementConfirmAction`, `CashOutDetailPanel`) already gate through `whenMotionAllowed` and are compliant. So the contract is narrowed to the enforceable rule, and the two real violations are fixed in code.
*   ***Proposed Edit:***
    *   Location: `frontend/components/motion/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The motion primitives are the sanctioned way to build a shared transition, but GSAP itself is not banned: a feature may import `gsap` directly as long as the tween runs through `whenMotionAllowed` (or behind an explicit `usePrefersReducedMotion` check) and its context is reverted on unmount. No animation may run without the reduced-motion gate."
    *   Change (companion): the sibling `frontend/components/EGM.md:106-107` already states the same narrowed rule for the components root, so the two contracts agree.

### [Issue 102] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 41-42](frontend/components/notifications/EGM.md#L41-L42) (Invariants)
*   **Discrepancy Description:** The invariant "The read state is the notification's own `is_read` flag; the renderer shows the unread badge and the 'mark read' action only while it is false" attributes the badge and the mark-read action to the renderer.
*   **Rationale:** `NotificationActionRenderer` renders no badge and no read control (`notifications/NotificationActionRenderer.tsx`); both live in `NotificationDetail` (`notifications/NotificationDetail.tsx:36-52`, `:80-90`), which additionally gates the renderer itself on `!notification.is_read`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The behavioural guarantee holds — nothing is offered on a read notification, because the gate is one level up (`components/notifications/NotificationDetail.tsx:66`). Only the attribution is wrong, so the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The read state is the notification's own `is_read` flag. `NotificationDetail` shows the unread badge and the 'mark read' action only while it is false, and it mounts the action renderer only in that same window — the renderer itself renders neither."

### [Issue 103] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 43-44](frontend/components/notifications/EGM.md#L43-L44) (Invariants)
*   **Discrepancy Description:** The invariant "The renderer is dispatch-only: it never performs a state-changing request itself, only the registered handler does" is false for the renderer's own fallback path: `LegacyActionButtons`, rendered by `NotificationActionRenderer` when no handler is registered, calls `notificationApi.callAction(...)` (`NotificationActionRenderer.tsx:88-95`), i.e. a state-changing request issued by the renderer.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The fallback is a deliberate, documented feature of the renderer — the same contract says so at `:34-36` ("When no handler applies, the renderer falls back to the legacy action buttons built from `notif_metadata.actions`") and the Side Effects section already lists it (`frontend/components/notifications/EGM.md:47-48`: "The legacy fallback action buttons call the notification action API"). So the *invariant* is the odd one out and contradicts its own contract; the code is behaving as documented elsewhere. The contract is what changes — and the sibling `frontend/components/notifications/handlers/EGM.md:35-36` ("The handlers are the only place where a notification can trigger a state-changing API call; the renderer itself is dispatch-only") states the same absolute and must be narrowed in the same pass so the two agree.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The renderer dispatches to a registered handler and performs no request of its own on that path. Its legacy fallback — rendered when no handler is registered — does issue the generic notification action call (`notificationApi.callAction`) for the action URLs carried in `notif_metadata.actions`."
    *   Change (companion): narrow `frontend/components/notifications/handlers/EGM.md:35-36` to "- The handlers are where a notification action is normally performed; the renderer's legacy fallback path is the one exception, and it only calls the generic notification action endpoint."

### [Issue 104] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 38-40](frontend/components/notifications/handlers/EGM.md#L38-L40) (Side Effects)
*   **Discrepancy Description:** The side effect "`TransferApprovalAction` calls the transfer approve / reject endpoints" is ungrounded: the handler resolves an approve/reject action from `notif_metadata.actions` and posts it through the generic notification action endpoint — `notificationApi.callAction(action.method, action.url, action.payload)` (`notifications/handlers/TransferApprovalAction.tsx:57-58`) — with the URL and method supplied by the notification payload.
*   **Rationale:** It never calls a transfer approve/reject endpoint.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The handler is generic by design — it does not know which endpoint it is hitting; the notification payload does (`components/notifications/handlers/TransferApprovalAction.tsx:35-37`, `:43`). The contract misnames the API of a money-adjacent flow (approving a transfer), so the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/handlers/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- `TransferApprovalAction` resolves the approve/reject action from the notification's `notif_metadata.actions` and posts it through the generic notification action endpoint (`notificationApi.callAction`) with the method, URL and payload the notification carries."

### [Issue 105] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 30-32](frontend/components/notifications/handlers/EGM.md#L30-L32) (Invariants)
*   **Discrepancy Description:** The invariant "A handler component receives `notification`, `onActionComplete`, and the optional `compact` flag, and must call `onActionComplete(notificationId)` after a successful action" is not met by the settlement handler's already-paid branch: `SettlementConfirmAction` renders `<SettlementAlreadyPaid/>` and returns without calling `onActionComplete` (`notifications/handlers/SettlementConfirmAction.tsx:101-104`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant's own qualifier — "after a successful action" — does not cover the already-paid branch: no action is attempted there, so there is nothing to report. The sibling `frontend/components/notifications/handlers/parts/EGM.md:21-23` is the one that overstates it ("the handler reports completion instead of allowing a second confirmation") and is the real defect (Issue 54). So this contract needs no behavioural change — only the wording must stop implying that every branch reports completion, and it must agree with the narrowed sibling.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/handlers/EGM.md` — Invariants
    *   Change: replace the bullet with: "- A handler component receives `notification`, `onActionComplete`, and the optional `compact` flag, and must call `onActionComplete(notificationId)` after a successful action so the notification can be marked as handled. A branch that takes no action — for example the settlement handler when the batch is already paid — reports nothing."
    *   Change (companion): narrow `frontend/components/notifications/handlers/parts/EGM.md:21-23` in the same pass so the two agree (see Issue 54).

### [Issue 106] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 21-23](frontend/components/notifications/handlers/parts/EGM.md#L21-L23) (Invariants)
*   **Discrepancy Description:** The invariant "The 'already paid' state is terminal: once the settlement is paid, the confirm action is no longer offered, and the handler reports completion instead of allowing a second confirmation" — the "reports completion" half is not implemented (see above): the paid branch renders the terminal state but never calls `onActionComplete`, so the notification is never marked handled.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states the intended behaviour and the code misses it — this is the "contract is right, the code is wrong" case: an already-paid settlement leaves the notification permanently actionable-looking and never handled. The fix belongs in the source, and the sibling `frontend/components/notifications/handlers/EGM.md:30-32` is narrowed in the same pass (Issue 53) so the pair agrees.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/handlers/SettlementConfirmAction.tsx:93-107` (source file)
    *   Change: in the already-paid branch, report completion so the notification is handled — call `onActionComplete(notification.id)` once the batch is known to be `paid` (e.g. from an effect keyed on the settled `batch.status`), alongside rendering `<SettlementAlreadyPaid/>`. `frontend/components/notifications/handlers/parts/EGM.md:21-23` then reads as written.

### [Issue 107] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 24-25](frontend/components/notifications/handlers/parts/EGM.md#L24-L25) (Invariants)
*   **Discrepancy Description:** The invariant "The loading state is shown while a request is in flight, and the action buttons are disabled during it so a double submit is impossible" holds only for the *confirm* call (`SettlementConfirmActions` disables on `isConfirming`, `parts/SettlementConfirmParts.tsx:104-106`); the initial batch fetch renders `SettlementLoadingState` and the handler renders no actions at all in that window (`SettlementConfirmAction.tsx:86-88`), so the two states are disjoint rather than the loading state wrapping a disabled action row.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The *guarantee* the invariant protects — a double submit is impossible — holds in both windows: during the initial fetch there is no action row to submit, and during the confirm call the button is disabled (`components/notifications/handlers/parts/SettlementConfirmParts.tsx:104-106`). What is false is the mechanism ("the loading state wraps a disabled action row"). The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/handlers/parts/EGM.md` — Invariants
    *   Change: replace the bullet with: "- A double submit is impossible in both in-flight windows: while the batch is being fetched the handler renders only `SettlementLoadingState` and no action row, and while a confirmation is in flight `SettlementConfirmActions` disables its button on `isConfirming`."

### [Issue 108] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 10-12](frontend/components/notifications/types/EGM.md#L10-L12) (Interface)
*   **Discrepancy Description:** The interface entry "`NotificationMetadata` — the notification's metadata bag, including the optional `actions` array and the optional `batch_id` used by the settlement confirmation action" and the invariant "The settlement-confirmation action is only offered when `NotificationMetadata.batch_id` is a string" name a `batch_id` member the type does not declare: `NotificationMetadata` is `{ actions?: NotificationAction[]; [key: string]: unknown }` (`notifications/types/notification.ts:9-12`).
*   **Rationale:** `batch_id` survives only via the index signature and is read with an unchecked cast — `notification.notif_metadata?.batch_id as string | undefined` (`notifications/handlers/SettlementConfirmAction.tsx:33`), so the contract's "only when it is a string" guarantee is a runtime assertion, not a model constraint.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract names a typed member; the type declares it only implicitly, and the single consumer has to cast it away. Declaring the member makes the documented guarantee a model constraint instead of a runtime assertion — a one-line type change with no behaviour change and no cast needed at the call site.
*   ***Proposed Edit:***
    *   Location: `frontend/components/notifications/types/notification.ts:13-16` (source file)
    *   Change: declare the member explicitly — `export interface NotificationMetadata { actions?: NotificationAction[]; batch_id?: string; [key: string]: unknown }` — and drop the cast at `frontend/components/notifications/handlers/SettlementConfirmAction.tsx:33` (`const batchId = notification.notif_metadata?.batch_id;`, still narrowed by the `if (!batchId) return null;` guard at `:78`). `frontend/components/notifications/types/EGM.md:10-12` and `:20-21` then read as written.

### [Issue 109] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 12-16](frontend/components/onboarding/EGM.md#L12-L16) (Invariants)
*   **Discrepancy Description:** The token and the flow are documented wrong. The contract says the step uses "a single-use, 10-minute group link token produced by `tenantGroupApi.createGroupLinkToken`" and shows "`/link_group <token>`".
*   **Rationale:** The implementation calls `telegramApi.getLinkToken(tenantId)` (`onboarding/LinkTelegramStep.tsx`, imported from `@/lib/api`) — i.e. `GET /api/telegram/link-token?tenant_id=…` (`settings/api/telegram.ts`), a different endpoint and a different token kind — and renders a Telegram deep link `https://t.me/<bot_username>?start=<token>` (`:91`), never a `/link_group` command. `tenantGroupApi.createGroupLinkToken` is used only by `settings/group/TelegramGroupLinkForm.tsx:38`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract describes the settings feature's group-link flow, not the onboarding step's: the group token lives in `frontend/components/settings/group/TelegramGroupLinkForm.tsx` (whose own contract, `frontend/components/settings/group/EGM.md`, describes it correctly), while the onboarding step requests a *Telegram* link token and deep-links into the bot. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/onboarding/EGM.md` — Invariants
    *   Change: replace the two bullets with: "- The step works with a **single-use Telegram link token** obtained on demand from `telegramApi.getLinkToken(tenantId)` (`GET /api/telegram/link-token?tenant_id=…`). The token is never cached across renders or persisted." and "- The link shown to the user is a Telegram deep link `https://t.me/<bot_username>?start=<token>` — the token is the only secret in the flow and it is displayed only while it is valid. The group-link token flow (`tenantGroupApi.createGroupLinkToken` and the `/link_group <token>` command) belongs to the settings group-link form, not to this step."

### [Issue 110] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 24-24](frontend/components/onboarding/EGM.md#L24-L24) (Side Effects)
*   **Discrepancy Description:** The side effect "Copies the `/link_group <token>` command to the clipboard on request" has no implementation: `LinkTelegramStep.tsx` contains no `navigator.clipboard` call and no copy affordance.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The step renders the deep link as a plain anchor (`:117-126`) and offers only "connect" and "skip" (`:128-140`); there is no copy control to describe. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/onboarding/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- Renders the Telegram deep link as an anchor the user can open or copy manually; there is no clipboard call of its own."

### [Issue 111] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 23-23](frontend/components/onboarding/EGM.md#L23-L23) (Side Effects)
*   **Discrepancy Description:** The side effect "Requests a group link token through the settings API client" is inaccurate on both counts: the request goes through `@/lib/api`'s `telegramApi` (not the settings feature's API module), and it is a Telegram link token, not a group link token.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The token kind and the client are both misdescribed; the code path is unambiguous (`components/onboarding/LinkTelegramStep.tsx:18`, `:80`). The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/onboarding/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- Requests a Telegram link token through `@/lib/api`'s `telegramApi.getLinkToken(tenantId)`, and polls `telegramApi.getStatus(tenantId)` until the account is linked."

### [Issue 112] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 54-56](frontend/components/parts/EGM.md#L54-L56) (Invariants)
*   **Discrepancy Description:** The invariant "The sidebar's collapse transition is driven by Tailwind (`transition-[width]` plus the `w-*` classes on the `<aside>`)" is not implemented — see `frontend/components/EGM.md`: the `<aside>` carries only `w-20` / `w-72`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same defect and same fix as Issue 2: the contract states the intended mechanism (and names the exact utility), the code omits one class. The two contracts — `frontend/components/EGM.md:85-86` and `frontend/components/parts/EGM.md:54-56` — describe the same `<aside>`, so one source edit makes the pair agree.
*   ***Proposed Edit:***
    *   Location: `frontend/components/AppSidebar.tsx:81-86` (source file)
    *   Change: add `transition-[width]` to the `<aside>` class list, so the width change animates via CSS and both contracts read as written.

### [Issue 113] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 63-64](frontend/components/parts/EGM.md#L63-L64) (Invariants)
*   **Discrepancy Description:** The invariant "Every animation in this directory respects the reduced-motion preference and is reverted on unmount" is not implemented for the panel animations: `parts/copilot-panel-animations.ts` accepts a `reduced` flag only in `attachHeaderIconHover` (`:98`, `:109`); `animateDesktopPanel` and `animateMobilePanel` (`:8`, `:46`) have no `reduced` parameter and are called without one (`components/CopilotSidePanel.tsx:63-64`), so the panel open/close tweens run regardless of the preference.
*   **Rationale:** No file under `parts/` reads `prefers-reduced-motion` or calls `whenMotionAllowed`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The rule is a genuine accessibility guarantee and the mechanism already exists in this very file (`attachHeaderIconHover` takes `reduced`, `:98`) — the two panel animators simply do not accept it. The contract states the intent correctly; the code is what violates it. (Note `components/CopilotSidePanel.tsx:27` already computes `reduced`, so the plumbing exists at the call site.)
*   ***Proposed Edit:***
    *   Location: `frontend/components/parts/copilot-panel-animations.ts:8` and `:46` (source file)
    *   Change: add a `reduced: boolean` parameter to `animateDesktopPanel` and `animateMobilePanel`; when it is true, skip the tweens and apply the end state directly (set the final transform/opacity with `gsap.set` instead of animating to it). Update the two call sites in `frontend/components/CopilotSidePanel.tsx:63-64` to pass the `reduced` value already available at `:27`. `frontend/components/parts/EGM.md:63-64` then reads as written.

### [Issue 114] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 61-62](frontend/components/parts/EGM.md#L61-L62) (Invariants)
*   **Discrepancy Description:** The invariant "The copilot panel's open state is persisted through the shared `lib/copilot/copilot-panel` helpers" is implemented one level up, not in this directory: the `copilot-panel-open` storage key is read/written by `components/CopilotSidePanel.tsx` (`:10`, `:54`); the `parts/` panel components (`CopilotDesktopPanel`, `CopilotMobileSheet`, …) hold no persistence state.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The claim's substance holds — the persistence does go through the shared helpers, never an ad-hoc storage write (`components/CopilotSidePanel.tsx:7-10`, `:44-46`; the key and the read/write live in `frontend/lib/copilot/copilot-panel.ts:1-27`) — only the *location* is misattributed: the caller is `components/CopilotSidePanel.tsx`, and the root contract already documents it (`frontend/components/EGM.md:121`: "`CopilotSidePanel` persists the panel's open state"). The parts are presentational, so this contract should point at the caller instead of claiming the behaviour.
*   ***Proposed Edit:***
    *   Location: `frontend/components/parts/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The copilot panel's open state is persisted by `components/CopilotSidePanel.tsx` through the shared `lib/copilot/copilot-panel` helpers (`getInitialCopilotPanelOpen` / `persistCopilotPanelOpen`); the panel parts in this directory hold no persistence state."

### [Issue 115] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 27-28](frontend/components/parts/ui/dropdown-menu/EGM.md#L27-L28) (Invariants)
*   **Discrepancy Description:** The invariant "Every part is a forwarded-ref component over the corresponding Radix primitive" does not hold for all parts: `DropdownMenuShortcut` is a plain function component (`parts/ui/dropdown-menu/dropdown-menu.tsx:170`), and `DropdownMenu`, `DropdownMenuTrigger`, `DropdownMenuGroup`, `DropdownMenuPortal` and `DropdownMenuSub` are direct re-exports of the Radix primitives (`:7-17`) rather than styled forward-ref wrappers.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The rule's substance — Radix's ARIA wiring and keyboard handling stay intact — holds, because the structural parts *are* the Radix primitives and the styled parts are forward-ref wrappers (`components/parts/ui/dropdown-menu/dropdown-menu.tsx:19-168`). The claim that every part is a local forward-ref wrapper is what is inaccurate; the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/parts/ui/dropdown-menu/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Every part keeps Radix's ARIA wiring and keyboard handling: the styled parts are forward-ref wrappers over the corresponding Radix primitive, and the structural parts (`DropdownMenu`, `DropdownMenuTrigger`, `DropdownMenuGroup`, `DropdownMenuPortal`, `DropdownMenuSub`) are re-exported from Radix unchanged. `DropdownMenuShortcut` is a plain presentational span."

### [Issue 116] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 37-39](frontend/components/settings/EGM.md#L37-L39) (Side Effects)
*   **Discrepancy Description:** The side effect "The section views issue the settings API calls through the settings API client" misplaces the calls: the four section views (`SettingsGroupView`, `SettingsAiView`, `SettingsTelegramView`, `SettingsDangerView` in `settings/SettingsSectionViews.tsx`) are presentational wrappers that issue no requests; the calls are made by the forms they render (`settings/group/GroupInfoForm.tsx:39` → `tenantApi.update`, `settings/group/AiSettingsForm.tsx` → `aiSettingsApi`, `settings/profile/BankConfigForm.tsx:94` → `userBankAccountApi.update`, `settings/profile/WebhookConfigForm.tsx:72` → `webhookSecretApi.regenerate`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The section views render forms and hold no request state (`components/settings/SettingsSectionViews.tsx` — no API imports), so the calls belong to the forms, whose own contracts already say so (`frontend/components/settings/group/EGM.md:35-37`, `frontend/components/settings/profile/EGM.md:27-28`). The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- The settings API calls are issued by the forms the section views render, through the settings API clients (see [API Client](./api/EGM.md)); the section views themselves are presentational wrappers."

### [Issue 117] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 32-33](frontend/components/settings/EGM.md#L32-L33) (Invariants)
*   **Discrepancy Description:** The invariant "Every settings form is controlled, disables its submit while a request is in flight" does not hold for the forms themselves: they own their own state (`useState`) rather than being controlled by the parent — e.g. `GroupInfoForm.tsx:28` (`const [name, setName] = useState(tenant.name)`), `AiSettingsForm.tsx:26-29`, `MyPinForm.tsx:47-51`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** This is the house rule stated as an absolute — "every settings form is controlled" — while every form in the feature is deliberately self-owning: `GroupInfoForm` seeds from props and then edits its own `useState` (`components/settings/group/GroupInfoForm.tsx:28`, `:31-46`), and the same pattern holds for `AiSettingsForm`, `InvitePinForm`, `MyPinForm`, `BankConfigForm` and `AccountInfoForm`. Rewriting six forms to be parent-controlled would be a large refactor of working code for a documentation claim; the scope-qualified statement keeps the rule that *does* hold (submit is disabled while a request is in flight) and drops the one that does not.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Every settings form owns its own field state (it is seeded from props but not parent-controlled) and disables its submit while a request is in flight, and reports failures through the `sonner` toast."
    *   Change (companion): narrow the two siblings the same way so the three settings contracts agree: `frontend/components/settings/group/EGM.md:19-21` (Issue 67) and `frontend/components/settings/profile/EGM.md:23-24` (Issue 72).

### [Issue 118] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 27-29](frontend/components/settings/api/EGM.md#L27-L29) (Invariants)
*   **Discrepancy Description:** The invariant "The AI settings namespace reads the provider key list and treats the *first* entry as the active key; the raw key is never returned to the client — the server answers with a masked key and a `has_custom_key` flag" describes a `has_custom_key` flag coming from the server.
*   **Rationale:** The client manufactures it: `has_custom_key: Boolean(activeKey)` (`settings/api/ai-settings.ts:19`), i.e. it is true whenever *any* key row exists, regardless of whether it is a custom key; the server's `masked_key` is read from the response and then discarded.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract describes a server contract the agents API does not have — the response type carries only `provider` and `masked_key` (`components/settings/api/ai-settings.ts:6-9`). The client synthesises the flag (`has_custom_key: Boolean(activeKey)`, `:19`) and drops `masked_key`. The contract is what changes; the shape of the flag's meaning should be documented so callers do not read more into it than "a key exists".
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/api/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The AI settings namespace reads the provider key list and treats the *first* entry as the active key; the raw key is never returned to the client — the server answers with a masked key. The `has_custom_key` flag on `AISettings` is derived client-side from the presence of a key row, not supplied by the server."

### [Issue 119] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 19-21](frontend/components/settings/group/EGM.md#L19-L21) (Invariants)
*   **Discrepancy Description:** The invariant "Every form is fully controlled and reports its result through an `onSubmit` callback; the form components own the request lifecycle and the pending state, not the settings page" misstates both halves.
*   **Rationale:** No form here has an `onSubmit` prop — the reporting callbacks are `onNameUpdate` (`GroupInfoForm`), `onStatusChange` (`TelegramSettingsForm`), `onConfigChange` (`AiSettingsForm`), `onChanged` (`MyPinForm`), `onPinUpdate` (`InvitePinForm`), and none for `DangerZoneForm` — and the forms are the opposite of controlled: each owns its own `useState` form state (`GroupInfoForm.tsx:28`, `AiSettingsForm.tsx:26-29`, `InvitePinForm.tsx:24`, `MyPinForm.tsx:47-51`) while performing the API call itself (`GroupInfoForm.tsx:39` → `tenantApi.update`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The second half of the invariant ("the form components own the request lifecycle and the pending state, not the settings page") is the true one — the forms do the calls and track their own pending state. The first half ("fully controlled … through an `onSubmit` callback") is false: no form has `onSubmit`, and each owns `useState`. The scope-qualified fix keeps the true half and drops the false one, and matches the sibling `frontend/components/settings/EGM.md` narrowing (Issue 65) so the settings contracts agree.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/group/EGM.md` — Invariants
    *   Change: replace the bullet with: "- Every form owns its own field state and the request lifecycle — it performs its own API call and tracks its own pending state, not the settings page — and reports the result through its own named callback (`onNameUpdate`, `onStatusChange`, `onConfigChange`, `onChanged`, `onPinUpdate`; `DangerZoneForm` reports nothing). There is no shared `onSubmit` callback."
    *   Change (companion): apply the same narrowing to `frontend/components/settings/EGM.md:32-33` and `frontend/components/settings/profile/EGM.md:23-24`.

### [Issue 120] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 32-32](frontend/components/settings/group/EGM.md#L32-L32) (Invariants)
*   **Discrepancy Description:** The invariant "All user-facing copy is produced through the locale translator" is violated by `TelegramGroupLinkForm`, whose entire UI is hard-coded Vietnamese text: `"Không thể tạo token. Thử lại sau."` (`:44`), `"Tạo token mới"` (`:65`), `"Liên kết group Telegram: …"`, `"Token dùng được một lần."`, `"Lệnh trong group:"` (`:52-90`) — none of it goes through `t()`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** "All user-facing copy comes from the locale translator" is the app's house rule (restated in `frontend/components/EGM.md` and enforced by every other settings form — `GroupInfoForm`, `AiSettingsForm`, `MyPinForm` all use `useLocale()`), and this one form is the exception, which leaves Vietnamese-only copy in an English locale. The contract is right; the code is what violates it.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/group/TelegramGroupLinkForm.tsx:42`, `:52-90` (source file)
    *   Change: replace the hard-coded strings with `t()` calls and add the corresponding keys to `frontend/lib/i18n/locales/en/settings.ts` and `frontend/lib/i18n/locales/vi/settings.ts` — for example `settings.telegram.groupLink.error` ("Unable to create the token. Try again." / "Không thể tạo token. Thử lại sau."), `settings.telegram.groupLink.newToken` ("New token" / "Tạo token mới"), `settings.telegram.groupLink.generating` ("Creating…" / "Đang tạo..."), `settings.telegram.groupLink.hint`, `settings.telegram.groupLink.singleUse`, `settings.telegram.groupLink.command`. `frontend/components/settings/group/EGM.md:32` then reads as written.

### [Issue 121] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 38-38](frontend/components/settings/group/EGM.md#L38-L38) (Side Effects)
*   **Discrepancy Description:** The side effect "`QrCard` and the link forms copy the share link to the clipboard on request" overstates the clipboard behaviour: only `QrCard` copies a share link (`settings/group/QrCard.tsx:84`, the join URL) and `GroupInfoForm` copies the *invite code* (`GroupInfoForm.tsx:54`); `TelegramGroupLinkForm` has no copy affordance at all, so the `/link_group <token>` command it displays cannot be copied.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Two different things are being described as one: `QrCard` copies the tenant's join link (`components/settings/group/QrCard.tsx:84`) while `GroupInfoForm` copies the tenant's invite code (`components/settings/group/GroupInfoForm.tsx:54`), and the group-link form has no copy control at all. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/group/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- `QrCard` copies the group's join link to the clipboard on request; `GroupInfoForm` copies the tenant's invite code. `TelegramGroupLinkForm` has no copy affordance."

### [Issue 122] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 21-22](frontend/components/settings/profile/EGM.md#L21-L22) (Invariants)
*   **Discrepancy Description:** The invariant "Amount fields use the shared numeric-input helpers so a non-numeric value can never reach the form state" describes behaviour that does not exist in this directory: the profile forms contain no amount fields, and no file under `settings/profile/` imports `forms/helpers/numeric-input` (`digitsOnly` / `numericInputChange`).
*   **Rationale:** The forms' text inputs are plain controlled `Input`s whose values are trimmed (`BankConfigForm.tsx:76-78`).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant describes a field type this directory does not have — `BankConfigForm`, `AccountInfoForm` and `WebhookConfigForm` hold only text fields, and their values are trimmed (`components/settings/profile/BankConfigForm.tsx:76-78`) rather than digit-filtered. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/profile/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The profile forms hold no amount fields; their text inputs are plain controlled `Input`s whose values are trimmed before they are submitted, so a non-numeric value cannot reach the form state."

### [Issue 123] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 29-29](frontend/components/settings/profile/EGM.md#L29-L29) (Side Effects)
*   **Discrepancy Description:** The side effect "Copy the webhook secret and the account details to the clipboard on request" promises an account-details copy that does not exist: the only clipboard writes in this directory are the webhook endpoint and the webhook secret (`WebhookConfigForm.tsx:48,59`); `AccountDetailsCard` has no copy affordance.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The clipboard affordances in this directory are exactly the two webhook ones (`components/settings/profile/WebhookConfigForm.tsx:48`, `:59`); `AccountDetailsCard` renders the user id and token but no copy control. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/profile/EGM.md` — Side Effects
    *   Change: replace the bullet with: "- Copies the webhook endpoint and the webhook secret to the clipboard on request (in `WebhookConfigForm`). `AccountDetailsCard` has no copy affordance."

### [Issue 124] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 23-24](frontend/components/settings/profile/EGM.md#L23-L24) (Invariants)
*   **Discrepancy Description:** The invariant "The forms are fully controlled, disable their submit button while a request is in flight" — the forms are not controlled (they hold their own `useState` values, e.g. `BankConfigForm.tsx:24-25,41`), and the submit-disable is present only where `isSaving` is tracked (`BankConfigForm.tsx:37,94`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same house rule as `frontend/components/settings/EGM.md:32-33` (Issue 65) and `frontend/components/settings/group/EGM.md:19-21` (Issue 67): the forms are self-owning by design, and only some of them track a pending flag (`BankConfigForm` and `AccountInfoForm` do; `WebhookConfigForm` tracks `isRegenerating`, not a submit). Narrowing all three contracts in the same pass keeps them in agreement.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/profile/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The forms own their own field state (seeded from props, not parent-controlled) and disable their submit button while a request is in flight — `BankConfigForm` and `AccountInfoForm` track `isSaving`; `WebhookConfigForm` tracks `isRegenerating` on its regenerate action."
    *   Change (companion): apply the same narrowing to `frontend/components/settings/EGM.md:32-33` and `frontend/components/settings/group/EGM.md:19-21`.

### [Issue 125] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 28-30](frontend/components/settings/types/EGM.md#L28-L30) (Invariants)
*   **Discrepancy Description:** The invariant "`UserBankAccountResponse` holds exactly the three fields `isBankAccountConfigured` checks; a new required field must be added to that helper too" is false: `UserBankAccountResponse` has a fourth field, `is_configured: boolean` (`settings/types/user-bank-account.ts:11-16`), which the helper does not check (`settings/helpers/bank-transfer.ts:4-14`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The type is the API response shape and legitimately carries the server's own `is_configured` flag (consumed at `components/settings/profile/BankConfigForm.tsx:63`, `:172`); only the helper narrows to the three fields it needs. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/types/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `UserBankAccountResponse` holds the three fields `isBankAccountConfigured` checks (`bank_bin`, `bank_account_number`, `bank_account_name`) plus the server's `is_configured` flag, which the helper deliberately ignores."

### [Issue 126] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 18-19](frontend/components/settings/ui/input/EGM.md#L18-L19) (Invariants)
*   **Discrepancy Description:** The invariant "The invalid state is expressed through `aria-invalid`, and the base classes style that state — callers must not add a bespoke red border" is not implemented by the primitive: `input.tsx`'s base classes contain no `aria-invalid` variant at all (the only `aria-invalid:` utilities in the tree are in `members/ui/button/button.tsx`), and callers do add bespoke destructive borders — e.g. `MemberSelector.tsx:76` (`border-destructive ring-1 ring-destructive/40`) alongside `aria-invalid`.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The rule is a real a11y house rule and the primitive is the right place to satisfy it: the sibling button primitive already does exactly this (`components/members/ui/button/button.tsx:7` carries `aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20`). The settings `Input` simply never got the variant. The contract is right; the code is what violates it.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/ui/input/input.tsx:21-24` (source file)
    *   Change: add the invalid-state variants to the base class string, mirroring `components/members/ui/button/button.tsx:7` — e.g. append `aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50` — so `aria-invalid` alone styles the invalid state and callers no longer need a bespoke border. `frontend/components/settings/ui/input/EGM.md:18-19` then reads as written.

### [Issue 127] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 12-13](frontend/components/settings/ui/separator/EGM.md#L12-L13) (Invariants)
*   **Discrepancy Description:** The invariant "The component renders a real separator element so it is exposed to assistive technology as such" is contradicted by the implementation: `separator.tsx` defaults `decorative = true`, and Radix renders a decorative separator with `role="none"` and `aria-hidden`, i.e. it is *not* exposed to assistive technology.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant's *mechanism* claim is false, not its intent: the primitive does render a real Radix separator element, but it defaults `decorative = true` (`components/settings/ui/separator/separator.tsx:12`), and Radix renders a decorative separator with `role="none"` and `aria-hidden` — so it is deliberately not exposed to assistive technology. Every caller uses the separator as a visual divider, so nothing in the app depends on the stronger "exposed as such" claim; the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/settings/ui/separator/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The separator is decorative by default (`decorative = true`), so Radix renders it with `role=\"none\"` and `aria-hidden` and assistive technology does not announce it. Pass `decorative={false}` when the rule is meaningful content and should be exposed."

### [Issue 128] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 24-25](frontend/components/share/EGM.md#L24-L25) (Invariants)
*   **Discrepancy Description:** The invariant "`onExpire` fires once, when the countdown reaches zero" does not hold: the effect is `useEffect(() => { if (expired) onExpire?.() }, [expired, onExpire])` (`share/LockoutCountdown.tsx:64-66`).
*   **Rationale:** `onExpire` is in the dependency list, so an inline callback (a new identity on every parent render) re-fires the callback repeatedly while the countdown sits at zero.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states the intended behaviour (fire once) and the code's dependency list defeats it — a classic stale-closure pattern, not a documentation question. The fix belongs in the source: keep `onExpire` in a ref (or drop it from the dependency array and read it through a ref) so the callback fires exactly once per expiry.
*   ***Proposed Edit:***
    *   Location: `frontend/components/share/LockoutCountdown.tsx:64-66` (source file)
    *   Change: fire the callback exactly once — store it in a ref updated on every render (`const onExpireRef = useRef(onExpire); onExpireRef.current = onExpire;`) and depend only on `expired` (`useEffect(() => { if (expired) onExpireRef.current?.(); }, [expired]);`), or guard the call with a "fired" flag. `frontend/components/share/EGM.md:24-25` then reads as written.

### [Issue 129] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 9-10](frontend/components/transactions/EGM.md#L9-L10) (Interface)
*   **Discrepancy Description:** The interface lists `TransactionHistoryTable` as a member of the feature's public surface, but the component is a **default** export (`transactions/TransactionHistoryTable.tsx:50` — `export default function TransactionHistoryTable`), unlike every other component listed in the contract.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract lists the component as part of the feature's surface, and it is — but the export *shape* differs from the rest of the tree, where every feature component is a named export (`components/transactions/TransactionForm.tsx`, `components/transactions/BankTransferQrCard.tsx:115`). Either the export is normalised or the contract records the exception. The contract change is the lower-risk one: it keeps the public surface as it is while telling consumers how to import it.
*   ***Proposed Edit:***
    *   Location: `frontend/components/transactions/EGM.md` — Interface
    *   Change: replace the bullet with: "- `TransactionHistoryTable` — the ledger table; props `TransactionHistoryTableProps`. It is the module's default export (`import TransactionHistoryTable from \"...\"`)."

### [Issue 130] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 13-17](frontend/components/transactions/EGM.md#L13-L17) (Interface)
*   **Discrepancy Description:** The interface entries `BankTransferQrCardProps`, `SettlementQrModalProps` and `SimpleTransferQrModalProps` are documented as props contracts but none of them is exported (`BankTransferQrCard.tsx:106`, `SettlementQrModal.tsx:32`, `SimpleTransferQrModal.tsx:12` — plain `interface` declarations), so they cannot be imported by consumers of the documented interface.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract advertises these three types as part of the feature's public surface, so they must actually be exported — the sibling `TransactionHistoryTableProps` already is (`components/transactions/TransactionHistoryTable.tsx:40`), which shows the intended pattern. The contract is right; the code omits the `export` keyword.
*   ***Proposed Edit:***
    *   Location: `frontend/components/transactions/BankTransferQrCard.tsx:106`, `frontend/components/transactions/SettlementQrModal.tsx:32`, `frontend/components/transactions/SimpleTransferQrModal.tsx:12` (source files)
    *   Change: export the three props interfaces — `export interface BankTransferQrCardProps {`, `export interface SettlementQrModalProps {`, `export interface SimpleTransferQrModalProps {`. `frontend/components/transactions/EGM.md:13-17` then reads as written.

### [Issue 131] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 28-29](frontend/components/transactions/EGM.md#L28-L29) (Invariants)
*   **Discrepancy Description:** The invariant "The type filter and the status filter are applied together, and an unselected filter must not exclude rows" understates the filter set: `filterTransactions` also applies a third, member-scoped filter (`transaction-history-helpers.ts:105-110`), and `TransactionHistoryFilters` renders a member select for it (`parts/TransactionHistoryFilters.tsx:18,76`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant is correct in substance — all three filters are applied together and an unselected one excludes nothing — but it names only two of the three, so a reader would model the history table with two filters. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `frontend/components/transactions/EGM.md` — Invariants
    *   Change: replace the bullet with: "- The type filter, the status filter and the member filter are applied together, and an unselected filter must not exclude rows."

### [Issue 132] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 59-60](frontend/components/transactions/parts/EGM.md#L59-L60) (Invariants)
*   **Discrepancy Description:** The invariant "`getStatusVariant` maps a raw status onto the badge variants used across the app — the tone mapping lives with the shared status helper, not inline here" is contradicted by the helper itself: `getStatusVariant` is an inline `switch` returning `"secondary" | "destructive" | "outline"` (`parts/transaction-history-helpers.ts:32-42`) and does not touch the shared finance status helper at all.
*   **Rationale:** The same two helpers are additionally duplicated in `parts/bank-transfer-helpers.ts:3-25` with their own copies, which the contract's interface list does not mention.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Two distinct defects are in one finding, and both are code-side: the helper is an inline switch rather than a delegation to the shared helper, and it is duplicated in a second module (`components/transactions/parts/bank-transfer-helpers.ts:3-25`) with a divergent copy (`"progressing" → "default"` there, and no `completed` case) — which is exactly the divergence the invariant exists to prevent. The contract's interface list must also name the second copy.
*   ***Proposed Edit:***
    *   Location: `frontend/components/transactions/parts/transaction-history-helpers.ts:32-42` and `frontend/components/transactions/parts/bank-transfer-helpers.ts:3-25` (source files)
    *   Change: make one module the single owner of `getMemberName` / `getStatusVariant` and delete the duplicate — keep `components/transactions/parts/transaction-history-helpers.ts` as the owner, have `components/transactions/parts/bank-transfer-helpers.ts` re-export from it (`export { getMemberName, getStatusVariant } from "./transaction-history-helpers";`) instead of holding its own copies, and move the status→badge-variant mapping into the shared status helper: add `export function statusVariant(raw: string | null | undefined, kind: StatusKind): "default" | "secondary" | "destructive" | "outline"` to `frontend/components/finance/helpers/finance-status.ts` (alongside `statusTone`, whose `TONES_BY_KIND` table it mirrors), and have `getStatusVariant` in `transaction-history-helpers.ts` return `statusVariant(status, "transfer")` instead of switching inline. `frontend/components/transactions/parts/EGM.md:59-60` then reads as written.
    *   Change (companion): amend the Interface list at `frontend/components/transactions/parts/EGM.md:50` to "- `getMemberName` / `getStatusVariant` — row helpers, owned by `transaction-history-helpers.ts` and re-exported by `bank-transfer-helpers.ts`."

### [Issue 133] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 47-49](frontend/components/transactions/parts/EGM.md#L47-L49) (Interface)
*   **Discrepancy Description:** The interface lists "`TypeFilter` / `StatusFilter` — the two history filters" and "`filterTransactions` — applies the type and status filters"; the actual filter contract has three filters (see above), and `filterTransactions`'s signature takes `memberFilter` as a third required argument (`parts/transaction-history-helpers.ts:86-90`).
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract understates the filter set and the helper's signature, in the same way as the sibling `frontend/components/transactions/EGM.md:28-29` (Issue 79). The contract is what changes; both transactions contracts are corrected together so the feature's public description is consistent.
*   ***Proposed Edit:***
    *   Location: `frontend/components/transactions/parts/EGM.md` — Interface
    *   Change: replace the two bullets with: "- `TypeFilter` / `StatusFilter` — the type and status filters of the history table." and "- `filterTransactions(transactions, typeFilter, statusFilter, memberFilter)` — applies the type, status and member filters together."
    *   Change (companion): apply the same correction to `frontend/components/transactions/EGM.md:28-29`.

### [Issue 134] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 21-22](frontend/components/transactions/types/EGM.md#L21-L22) (Invariants)
*   **Discrepancy Description:** The invariant "`TransferResponse.status` is one of the statuses the finance status helper knows (`pending`, `progressing`, `completed`, `rejected`, `cancelled`)" is not expressed in the type: `status: string` (`transactions/types/transfer.ts:18`), so the constraint is documentation only, with nothing stopping an unknown value from reaching the badge mapping.
*   **Rationale:** (no separate rationale clause in the finding)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states a real constraint — the helper only knows these five statuses, and `statusTone` falls back to a neutral slate for anything else (`components/finance/helpers/finance-status.ts:98-102`, `:135`) — but the wire type is an open string, mirroring the backend's `Transfer.status` enum. Narrowing the type would break the API mirror ("canonical mirror of the backend schemas", `frontend/components/transactions/types/transfer.ts:1`); the contract is what changes, and it should say that unknown values degrade rather than being impossible.
*   ***Proposed Edit:***
    *   Location: `frontend/components/transactions/types/EGM.md` — Invariants
    *   Change: replace the bullet with: "- `TransferResponse.status` mirrors the backend's open status string. The finance status helper knows `pending`, `progressing`, `completed`, `rejected` and `cancelled`; any other value falls back to a neutral tone rather than being rejected."

### [Issue 135] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 23-23](frontend/lib/EGM.md#L23-L23) (Global Invariants) — cross-partition reconciliation, owned by the `frontend/lib` partition
*   **Discrepancy Description:** **Major — "`api/` is the only place the frontend performs HTTP" is false.** `frontend/lib/hooks/use-cached-fetch.ts` performs a raw `fetch(url)` outside the API layer (`fetch(url).then(r => r.json())`), and `frontend/lib/hooks/EGM.md` documents that behaviour, so the two sibling contracts contradict each other. (And: **Nit — "The barrels use explicit named re-exports (never `export *`)" is false.** `frontend/lib/i18n/index.ts` ends with `export * from './types'`, and the three in-package primitive barrels `frontend/lib/ui/otp-input/index.ts`, `frontend/lib/ui/scroll-area/index.ts` and `frontend/lib/ui/member-initial-avatar/index.ts` each use `export * from './<primitive>'`. (`frontend/lib/i18n/EGM.md` and the three `lib/ui/*/EGM.md` files document those `export *` statements explicitly.))
*   **Rationale:** The two `frontend/lib` contracts state opposite absolutes about the same code, and both absolutes are false as written.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** This block is a cross-partition reconciliation, not a claim on the `frontend/lib` partition's finding numbering — it is recorded here because the brief requires that a contradictory sibling pair be made to agree, with the changed file named and the other file's post-change reading stated. Both pairs must be resolved by **narrowing the parent contract, not by rewriting the child contract and not by rewriting the 13 `frontend/components` contracts that document `export *` barrels**:
    *   *HTTP pair.* `frontend/lib/hooks/EGM.md:56` ("**Network**: `useCachedFetch` calls `fetch` against the given URL") is **accurate** — `use-cached-fetch.ts` really does call `fetch` on a caller-supplied URL, and `useCachedFetch` is a deliberately URL-based primitive (its own file comment: "SWR-style hook. First render: returns cached (stale OK) data instantly."). Its sibling `frontend/lib/hooks/EGM.md:11` even documents it as "SWR-style fetch against a raw URL". Rewriting that contract to hide the raw fetch would be deleting a true statement about the code. The falsehood is the parent's absolute, which also over-reaches: `api/` is the only place the frontend performs **domain** HTTP, and the parent itself scopes the prohibition to "pages or components" — the shared hook is neither. So the parent is what changes.
    *   *Barrels pair.* `frontend/lib/EGM.md:32` states the rule for "the barrels" without qualification, but 18 barrels under `frontend/components/` use `export *` and **13 of them are documented that way in this partition's own contracts** — `frontend/components/cash-out/ui/sheet/EGM.md:22`, `events/ui/textarea/EGM.md:11`, `finance/ui/dialog/EGM.md:20`, `members/ui/badge/EGM.md:14`, `members/ui/button/EGM.md:14`, `members/ui/table/EGM.md:17`, `members/ui/tabs/EGM.md:14`, `parts/ui/dropdown-menu/EGM.md:24`, `settings/ui/input/EGM.md:11`, `settings/ui/label/EGM.md:9`, `settings/ui/separator/EGM.md:9`, `transactions/ui/qr-modal/EGM.md:16`, `transactions/ui/select/EGM.md:20`. Each is a single-implementation primitive package barrel where `export * from './<primitive>'` re-exports exactly one module. Converting 18 barrels plus 13 contracts to explicit named re-exports is a large mechanical change with no behavioural benefit, so the rule must be scoped to what it can actually guarantee: the `lib/` packages' own barrels use explicit named re-exports; the feature-owned primitive barrels under `components/` re-export their single implementation module, and each such barrel is documented in its own contract.
    *   *Why this partition's 82 findings need no change for this reconciliation.* No `frontend/components` contract asserts the contradicted HTTP rule — the only component contract that mentions HTTP, `frontend/components/finance/hooks/EGM.md:31-32` ("Invokes the caller-supplied `fetcher`, which issues an HTTP request through the shared API client"), is **true** (`finance/page.tsx:93-146` passes `memberApi.list` / `cashOutApi.list` / `paymentApi.list` / `transferApi.list` as its fetchers, and no component in the tree performs a raw `fetch` — verified by search). The barrel rule is likewise never restated in a `frontend/components` contract, so narrowing `frontend/lib/EGM.md:32` leaves all 13 `export *` barrel documents in this partition correct and untouched.
*   ***Proposed Edit:***
    *   Location: `frontend/lib/EGM.md` — Global Invariants (`:23` and `:32`) (source contract; owned by the `frontend/lib` partition)
    *   Change: replace the HTTP bullet with: "- `api/` is the only sanctioned HTTP layer for domain requests: ad-hoc `fetch` calls in pages or components are a contract violation — use a domain client. The shared `useCachedFetch` primitive is the one documented exception — it fetches a caller-supplied URL directly and is documented as such in [Hooks](./hooks/EGM.md)." — and replace the barrel bullet with: "- The `lib/` packages' own barrels (`api/index.ts`, `types/index.ts`, `ui/index.ts`, `i18n/index.ts`) use explicit named re-exports, so the public surface of each package is an explicit, reviewable list. A feature-owned primitive package barrel under `components/` re-exports its single implementation module (`export * from './<primitive>'`); each such barrel is documented in its own contract."
    *   How the sibling reads afterwards: `frontend/lib/hooks/EGM.md` is **unchanged** — `:11` ("SWR-style fetch against a raw URL") and `:56` ("`useCachedFetch` calls `fetch` against the given URL") remain literally true and now read as the documented exception the parent names, instead of contradicting it. `frontend/lib/i18n/EGM.md:17` and `frontend/lib/ui/{otp-input,scroll-area,member-initial-avatar}/EGM.md` are **unchanged** — each keeps documenting its package barrel's `export *` statement, now as a feature-owned primitive barrel rather than a violation. Nothing in `frontend/components/` changes: the 13 contracts that document `export *` barrels stay as they are.

### [Issue 136] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 62-64](frontend/app/EGM.md#L62-L64) (Invariants)
*   **Discrepancy Description:** Major — share token "never in `localStorage`" is false. The invariant states the share token "travels by URL or cookie mirror only — never in `localStorage`, never in a log line"
*   **Rationale:** but `frontend/lib/helpers/share-token.ts` persists it under the localStorage key `cp:share:<tenantId>` (`setShareToken` → `window.localStorage.setItem`), and `frontend/app/(public)/t/[tenantId]/share/page.tsx` calls `captureShareTokenFromUrl`, which writes it. `frontend/lib/EGM.md` documents that same localStorage write, so the two contracts contradict each other.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract is the wrong side, not the code. The localStorage mirror is deliberate and is already documented as the intended design in two sibling contracts in this same partition: `frontend/lib/helpers/EGM.md:36` ("The share token is stored **per tenant**: localStorage key `cp:share:<tenantId>` and cookie `cp_share_<tenantId>`") and `frontend/lib/EGM.md:38` (the share-token helper is listed among the localStorage writers). The source comment in `frontend/lib/helpers/share-token.ts:7-9` gives the rationale ("We still mirror it to localStorage + cookie so non-share pages … can re-read it without forcing the URL to carry it across every navigation"), and `frontend/app/(public)/t/[tenantId]/share/EGM.md:51-52` is already written correctly ("never stored in `localStorage` **by this page directly** — storage writes go through `lib/helpers/share-token`"). So the root app contract is a stale restatement that overstates the guarantee; the code and the three accurate contracts agree. Severity is High because the statement is materially false about where a guest-portal authorization credential is persisted.
*   ***Proposed Edit:***
    *   Location: frontend/app/EGM.md — Invariants
    *   Change: replace the current bullet
        ```
        - The shared share token is the authorization primitive for the guest
          portal. It travels by URL or cookie mirror only — never in
          `localStorage`, never in a log line.
        ```
        with
        ```
        - The shared share token is the authorization primitive for the guest
          portal. It travels by URL and is mirrored per tenant by
          `lib/helpers/share-token.ts` into `localStorage` (`cp:share:<tenantId>`)
          and a `cp_share_<tenantId>` cookie. It is never logged and never crosses
          tenants.
        ```

### [Issue 137] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 67-69](frontend/app/EGM.md#L67-L69) (Invariants)
*   **Discrepancy Description:** Major — "the durations and easings come from the tokens in `lib/motion/tokens` is false. `frontend/app/(app)/t/[tenantId]/dashboard/page.tsx` uses inline `duration: 0.4, stagger: 0.06`; `finance/page.tsx` uses inline `duration: 0.6, delay: 0.2`; `members/page.tsx` uses inline `duration: 0.6, stagger: 0.08, delay: 0.15`; `settings/page.tsx` uses inline `duration: 0.6 / 0.4, stagger: 0.1, delay: 0.2`. None of these come from `D`/`E`/`STAGGER`."
*   **Rationale:** `frontend/lib/motion/EGM.md:16-22` is the design-system contract for timing and was audited clean: it defines `D` (0.1/0.3/0.4/0.6), `STAGGER` (0.04), `STAGGER_MAX_TOTAL` (0.5) and requires "Stagger is 30–60ms per item" and "Durations follow the 100/300/500 rule". The four pages import only `E` from `@/lib/motion/tokens` (dashboard:52, finance:53, members:42, settings:27) and spell durations as literals; `members` (0.08 = 80 ms) and `settings` (0.1 = 100 ms) also exceed the documented 30–60 ms stagger band, so this is a real rule breach and not only a reference-style issue.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states a true intent that is corroborated by `frontend/lib/motion/EGM.md` and `frontend/lib/EGM.md:30` ("Motion timing comes from the `motion/` tokens"), so the source is what deviates and the edit belongs in the pages, not in the contract. `duration: 0.4`/`0.6` are numerically identical to `D.layout`/`D.entrance`, and `stagger: 0.06/0.08/0.1` are all outside or at the edge of the documented band, so replacing them with token references is a value-for-value change for the durations and a compliance fix for the staggers. `delay:` values are deliberately left alone: `frontend/lib/motion/EGM.md` defines no delay token, so there is nothing to reference.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/dashboard/page.tsx:52, frontend/app/(app)/t/[tenantId]/finance/page.tsx:53, frontend/app/(app)/t/[tenantId]/members/page.tsx:42, frontend/app/(app)/t/[tenantId]/settings/page.tsx:27
    *   Change: in each page extend the motion import to `import { D, E, STAGGER } from "@/lib/motion/tokens";` (finance needs only `D`), then replace the literals:
        - dashboard:94 `duration: 0.4,` → `duration: D.layout,`; dashboard:95 `stagger: 0.06,` → `stagger: STAGGER,`
        - finance:182 `duration: 0.6, ease: E.expo }` → `duration: D.entrance, ease: E.expo }`; finance:187 `duration: 0.6, delay: 0.2, ease: E.expo }` → `duration: D.entrance, delay: 0.2, ease: E.expo }`
        - members:215 `duration: 0.6,` → `duration: D.entrance,`; members:221 `duration: 0.6,` → `duration: D.entrance,`; members:224 `stagger: 0.08,` → `stagger: STAGGER,`
        - settings:117 `duration: 0.6,` → `duration: D.entrance,`; settings:128 `stagger: 0.1,` → `stagger: STAGGER,`; settings:129 `duration: 0.4,` → `duration: D.layout,`

### [Issue 138] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 74-75](frontend/app/EGM.md#L74-L75) (Side Effects)
*   **Discrepancy Description:** Nit — stale module path. The API client is named as "the API client in `lib/api.ts`", but no such file exists; the client is the `frontend/lib/api/` package (barrel `frontend/lib/api/index.ts`).
*   **Rationale:** `ls frontend/lib` shows no `api.ts`; `frontend/lib/api/` is a directory whose `index.ts` re-exports every domain client (`activityApi`, `memberApi`, `shareTokenApi`, …) and `frontend/lib/api/EGM.md` describes it as the HTTP layer.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract names a path that does not exist, so this is a documentation fix, not a code change. The referenced component does exist, only the path form is stale.
*   ***Proposed Edit:***
    *   Location: frontend/app/EGM.md — Side Effects
    *   Change: replace
        ```
        - Every tenant-scoped page calls the backend over the network through the
          API client in `lib/api.ts`.
        ```
        with
        ```
        - Every tenant-scoped page calls the backend over the network through the
          API client package `lib/api/` (barrel `lib/api/index.ts`).
        ```

### [Issue 139] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 36-38](frontend/app/(public)/EGM.md#L36-L38) (Invariants)
*   **Discrepancy Description:** Major — `shareApi.*` does not exist. The invariant "Token lifecycle belongs to the `shareApi.*` helpers in `lib/api.ts`" names a namespace and a file that are both absent: there is no `shareApi` export anywhere in the frontend, and `lib/api.ts` does not exist (the API layer is the `frontend/lib/api/` package; `frontend/lib/api/index.ts` exports `shareTokenApi`, and the token storage helpers live in `frontend/lib/helpers/share-token.ts`).
*   **Rationale:** `grep -rn "shareApi" frontend/` matches only `shareTokenApi` (`frontend/lib/api/index.ts:18`, `frontend/components/events/api/share-token.ts:5`); `frontend/lib/helpers/share-token.ts` exports `getShareToken`, `setShareToken`, `clearShareToken`, `captureShareTokenFromUrl`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The intent of the invariant — share-token lifecycle is owned by dedicated share-token helpers, never by the generic `tenantApi` client — is true and is honoured by the code; only the namespace and file names are wrong. That is a wrong-symbol-name / wrong-path defect in the contract text, so the edit belongs in the contract.
*   ***Proposed Edit:***
    *   Location: frontend/app/(public)/EGM.md — Invariants
    *   Change: replace
        ```
        - Token lifecycle belongs to the `shareApi.*` helpers in `lib/api.ts`. The
          authenticated `tenantApi.*` helpers must not be used to authorize a share
          view.
        ```
        with
        ```
        - Token lifecycle belongs to the share-token helpers in
          `lib/helpers/share-token.ts` (`getShareToken`, `setShareToken`,
          `clearShareToken`, `captureShareTokenFromUrl`) and the `shareTokenApi`
          client re-exported from `lib/api/`. The authenticated `tenantApi.*`
          helpers must not be used to authorize a share view.
        ```

### [Issue 140] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 34-35](frontend/app/(public)/EGM.md#L34-L35) (Invariants)
*   **Discrepancy Description:** Major — the "never in `localStorage`" invariant is false. `frontend/lib/helpers/share-token.ts` writes the share token to `localStorage` under `cp:share:<tenantId>`, and `frontend/app/(public)/t/[tenantId]/share/page.tsx` triggers that write via `captureShareTokenFromUrl`.
*   **Rationale:** `frontend/lib/helpers/share-token.ts:62-71` (`setShareToken` → `window.localStorage.setItem`) and `:93-104` (`captureShareTokenFromUrl` → `setShareToken`) are the write path; `frontend/lib/helpers/EGM.md:36` and `frontend/lib/EGM.md:38` both document that write as intended.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same root cause as Issue 1 and the same resolution: the mirror is the designed behaviour of the helper, so the public-group contract is the inaccurate one. High, because the claim is materially false about where the guest-portal authorization credential lives.
*   ***Proposed Edit:***
    *   Location: frontend/app/(public)/EGM.md — Invariants
    *   Change: replace
        ```
        - The share token is the authorization primitive. It travels by URL or cookie
          mirror only — never in `localStorage`, never in a log line.
        ```
        with
        ```
        - The share token is the authorization primitive. It travels by URL and is
          mirrored per tenant by `lib/helpers/share-token.ts` into `localStorage`
          (`cp:share:<tenantId>`) and a `cp_share_<tenantId>` cookie. It is never
          logged and never crosses tenants.
        ```

### [Issue 141] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 31-31](frontend/app/(public)/t/[tenantId]/share/EGM.md#L31-L31) (Interface)
*   **Discrepancy Description:** Nit — `handlePinSignIn()` navigation target differs. The Interface says it "sends the visitor to `./pin` with the same token" and the Side Effects list `./pin?share_token=…` among the destinations. The code pushes the absolute path `/t/${tenantId}/share/pin?share_token=…&name=…` (`router.push(\`/t/${tenantId}/share/pin?${search.toString()}\`)`) — a different path form and an extra `name` parameter that the contract does not mention.
*   **Rationale:** `frontend/app/(public)/t/[tenantId]/share/page.tsx:188-199` builds `search` with `share_token` and, when the tenant name is known, `name`, then pushes the absolute path; the PIN page is `frontend/app/(public)/t/[tenantId]/share/pin/page.tsx`, i.e. `/t/{tenantId}/share/pin` — a relative `./pin` from `/t/{tenantId}/share` would resolve to `/t/{tenantId}/pin`, which is not a route.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The code destination is correct and resolves to a real route; only the contract's description of it is imprecise, so the contract text is what changes. Low, because the behaviour is right and only the wording and one missing query parameter are at fault.
*   ***Proposed Edit:***
    *   Location: frontend/app/(public)/t/[tenantId]/share/EGM.md — Interface (line 31) and Side Effects (line 62)
    *   Change: replace the Interface bullet
        ```
        - `handlePinSignIn()` — sends the visitor to `./pin` with the same token.
        ```
        with
        ```
        - `handlePinSignIn()` — pushes `/t/{tenantId}/share/pin?share_token=…&name=…`
          (the PIN page) with the same share token, adding `name` only when a
          tenant name is known.
        ```
        and in Side Effects replace `./pin?share_token=…` with
        `/t/{tenantId}/share/pin?share_token=…&name=…`

### [Issue 142] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 39-40](frontend/app/(auth)/register/EGM.md#L39-L40) (Invariants)
*   **Discrepancy Description:** Nit — "the disabled control" does not exist. The invariant says the 60-second resend cooldown "is enforced both by the disabled control and by the handler's early return". The handler does have the early return (`if (resendCooldown > 0) return;`), but there is no disabled control: when `resendCooldown > 0` the resend `<button>` is not rendered at all — it is replaced by a `t("auth.verify.resendIn", …)` `<span>`.
*   **Rationale:** `frontend/app/(auth)/register/page.tsx:499-513` renders the countdown `<span>` when `resendCooldown > 0` and the `<button>` (whose only `disabled` prop is `disabled={isSubmitting}`, line 507) otherwise; the handler guard is at `frontend/app/(auth)/register/page.tsx:235`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The substantive rule — the 60 s cooldown is enforced in the UI and in the handler — is true; only the mechanism named in the contract ("the disabled control") does not exist. The code deliberately hides the control and shows a countdown, which enforces the cooldown at least as strictly, so the contract wording is what needs correcting.
*   ***Proposed Edit:***
    *   Location: frontend/app/(auth)/register/EGM.md — Invariants
    *   Change: replace
        ```
        - The resend cooldown is 60 seconds and is enforced both by the disabled
          control and by the handler's early return.
        ```
        with
        ```
        - The resend cooldown is 60 seconds and is enforced both by the UI — while
          it runs, the resend button is replaced by a countdown label
          (`auth.verify.resendIn`) — and by the handler's early return.
        ```

### [Issue 143] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 65-66](frontend/app/EGM.md#L65-L66) (Invariants)
*   **Discrepancy Description:** Major — the localization invariant is violated by pages in this group. "Copy is localized through `useLocale()`. Raw user-facing English strings are not added to page components" does not hold: `frontend/app/(app)/t/[tenantId]/chat/page.tsx` hardcodes "AI Assistant", "Expanded workspace to handle complex badminton costs with Copilot.", "Conversations", "Quick Usage" and three body paragraphs; `frontend/app/(app)/t/[tenantId]/members/archive/page.tsx` hardcodes "Archived members", "Soft-deleted members. Restoring brings their history back.", "Back to members", "Opening archive…"; `frontend/app/(app)/t/[tenantId]/members/[memberId]/page.tsx` hardcodes "Back to members" and "Failed to load member".
*   **Rationale:** The invariant text is in the root app contract (the drift report filed the finding under the `(app)` group because the offending pages are in that group); the same rule is restated per page in `frontend/app/(app)/guide/EGM.md:24` and `frontend/app/(app)/profile/EGM.md:31`, and the whole tree is localized through 24 locale namespaces (`frontend/lib/i18n/locales/en/EGM.md:12-35`), so the rule is a live, project-wide convention.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract is right and the code deviates: three pages are the only page components in the tree that hardcode user-facing English, and `useLocale()` is available in all three. The edit therefore belongs in the source pages plus the two locale dictionaries — no contract text changes are required, and the new keys stay inside existing namespace files (`copilot.ts`, `members.ts`) so the per-file namespace convention holds. `vi/EGM.md:38` requires the `vi` key set to match `en` exactly, so every new key must be added to both dictionaries.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/chat/page.tsx, frontend/app/(app)/t/[tenantId]/members/archive/page.tsx, frontend/app/(app)/t/[tenantId]/members/[memberId]/page.tsx, frontend/lib/i18n/locales/en/{copilot,members}.ts, frontend/lib/i18n/locales/vi/{copilot,members}.ts
    *   Change: add `import { useLocale } from "@/components/members/context/locale-context";` and `const { t } = useLocale();` to each of the three pages, then replace the literals:
        - chat/page.tsx:40 → `{t("copilot.chat.title")}`; :42 → `{t("copilot.chat.subtitle")}`; :59 → `{t("copilot.chat.conversations")}`; :69 → `{t("copilot.chat.quickUsage")}`; the three paragraphs at :73-75, :77-80, :82-84 → `{t("copilot.chat.tip.session")}`, `{t("copilot.chat.tip.member")}`, `{t("copilot.chat.tip.space")}`
        - members/archive/page.tsx:28 → `{t("members.archive.title")}`; :31 → `{t("members.archive.subtitle")}`; :37 → `{t("members.archive.back")}`; :47 → `{t("members.archive.loading")}`
        - members/[memberId]/page.tsx:88 → `|| t("members.detail.loadFailed")`; :118 → `{t("members.detail.back")}`
        - en/copilot.ts: add `'copilot.chat.title': 'AI Assistant'`, `'copilot.chat.subtitle': 'Expanded workspace to handle complex badminton costs with Copilot.'`, `'copilot.chat.conversations': 'Conversations'`, `'copilot.chat.quickUsage': 'Quick Usage'`, `'copilot.chat.tip.session': 'Describe a session just as you would message in a group. Copilot will help separate expenses, participants, and next steps.'`, `'copilot.chat.tip.member': 'If there\'s a new person, just state their name. The assistant may pause for confirmation before creating a new member and proceeding.'`, `'copilot.chat.tip.space': 'Use this page when you want more space than the right panel to handle complex cases or review long chat history.'`
        - en/members.ts: add `'members.archive.title': 'Archived members'`, `'members.archive.subtitle': 'Soft-deleted members. Restoring brings their history back.'`, `'members.archive.back': 'Back to members'`, `'members.archive.loading': 'Opening archive…'`, `'members.detail.back': 'Back to members'`, `'members.detail.loadFailed': 'Failed to load member'`
        - add the identical key names to `frontend/lib/i18n/locales/vi/copilot.ts` and `frontend/lib/i18n/locales/vi/members.ts` with Vietnamese copy.

### [Issue 144] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 60-61](frontend/app/(app)/EGM.md#L60-L61) (Invariants)
*   **Discrepancy Description:** Nit — stale module path for the nav config. "The nav items come from `allNavItems(tenantId, t)` in `lib/nav-config`" — the module is `frontend/lib/helpers/nav-config.ts`; there is no `lib/nav-config`. (`frontend/lib/helpers/EGM.md` places it correctly.)
*   **Rationale:** `frontend/lib/helpers/EGM.md:35-43` documents `allNavItems` under the Navigation (`nav-config.ts`) entry of the helpers package; `frontend/app/(app)/layout.tsx` imports it from `@/lib/helpers/nav-config`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The symbol name is right and only the path form is stale — a stale-detail fix in the contract text.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/EGM.md — Invariants
    *   Change: replace
        ```
        - The nav items come from `allNavItems(tenantId, t)` in `lib/nav-config` —
          the single source of truth. The layout does not build its own list.
        ```
        with
        ```
        - The nav items come from `allNavItems(tenantId, t)` in
          `lib/helpers/nav-config` — the single source of truth. The layout does not
          build its own list.
        ```

### [Issue 145] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 67-69](frontend/app/EGM.md#L67-L69) (Invariants)
*   **Discrepancy Description:** Major — the motion-token invariant is violated in this group's pages. "the durations and easings come from the tokens in `lib/motion/tokens`" fails in `dashboard/page.tsx` (`duration: 0.4, stagger: 0.06`), `finance/page.tsx` (`duration: 0.6, delay: 0.2`), `members/page.tsx` (`duration: 0.6, stagger: 0.08, delay: 0.15`) and `settings/page.tsx` (`duration: 0.6 / 0.4, stagger: 0.1, delay: 0.2`).
*   **Rationale:** `frontend/app/(app)/EGM.md` contains no motion-timing invariant of its own; the sentence quoted is the root app contract's (frontend/app/EGM.md:67-69), and the four pages are exactly the ones listed in Issue 2.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same defect as Issue 2, re-filed by the drift report against the group contract because the affected pages live in the `(app)` group. The contract is right, the pages deviate, and the fix is the source change. Apply the single set of edits from Issue 2 (dashboard/finance/members/settings) — do not apply them twice.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/dashboard/page.tsx:52,94-95; frontend/app/(app)/t/[tenantId]/finance/page.tsx:53,182,187; frontend/app/(app)/t/[tenantId]/members/page.tsx:42,215,221,224; frontend/app/(app)/t/[tenantId]/settings/page.tsx:27,117,128-129
    *   Change: identical to Issue 2 — import `D`/`STAGGER` from `@/lib/motion/tokens` and replace the inline `duration: 0.4|0.6` with `D.layout`/`D.entrance` and `stagger: 0.06|0.08|0.1` with `STAGGER` (one edit set, applied once).

### [Issue 146] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 23-32](frontend/app/(app)/guide/EGM.md#L23-L32) (Invariants)
*   **Discrepancy Description:** Major — the page uses banned GSAP ease names and raw durations instead of the motion tokens. `frontend/app/(app)/guide/page.tsx` sets `ease: "expo.out"` (header reveal) and `ease: "sine.inOut"` (the infinite step-icon float), plus inline `duration: 1.2`, `duration: 1.4`, `duration: 2`, `stagger: { amount: 0.6, … }` and `stagger: { each: 0.2, … }`. `frontend/lib/motion/EGM.md` states "Easings are cubic-bezier strings, **not** GSAP ease names", and `frontend/app/EGM.md` states the durations and easings come from the tokens in `lib/motion/tokens`; `E.expo`/`E.quart` are used only for some tweens on this page.
*   **Rationale:** `frontend/app/(app)/guide/page.tsx:62` (`duration: 1.2, ease: "expo.out"`), `:78-86` (`duration: 1.4`, `stagger: { amount: 0.6 … }`, `delay: 0.2`), `:91-101` (`duration: 2, repeat: -1, yoyo: true, ease: "sine.inOut", stagger: { each: 0.2 … }`), and `frontend/lib/motion/EGM.md:16-22` (`D`, `STAGGER`, `STAGGER_MAX_TOTAL`, `PRESETS.GLOW_PULSE`, and "Easings are cubic-bezier strings, not GSAP ease names").
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The guide contract itself makes no easing/duration claim, so the two contracts that do — `frontend/lib/motion/EGM.md` (audited clean, authoritative for timing) and `frontend/app/EGM.md` — are the ones the page violates. The code is therefore what changes. `E.expo` is literally the `expo.out` curve (`cubic-bezier(0.16, 1, 0.3, 1)`), and `PRESETS.GLOW_PULSE` is the documented recipe for an infinite yoyo ambient float ("600ms expo, infinite yoyo"), so the float tween maps onto an existing token rather than inventing one. Two visible consequences of compliance must be accepted by the approver: the header/card reveals shorten to `D.entrance` (0.6 s) and the icon float runs on the 0.6 s `GLOW_PULSE` cycle instead of 2 s.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/guide/page.tsx:33, 62, 78-86, 91-101
    *   Change: replace the motion import with
        ```
        import { D, E, PRESETS, STAGGER, STAGGER_MAX_TOTAL } from "@/lib/motion/tokens";
        ```
        and rewrite the three tweens as
        ```
        gsap.fromTo(
          ".guide-header-content",
          { y: 60, opacity: 0 },
          { y: 0, opacity: 1, duration: D.entrance, ease: E.expo },
        );
        ```
        ```
        gsap.fromTo(
          ".step-card",
          { y: 100, opacity: 0, rotateX: -15, transformOrigin: "center top" },
          {
            y: 0,
            opacity: 1,
            rotateX: 0,
            duration: D.entrance,
            stagger: { amount: STAGGER_MAX_TOTAL, grid: [2, 3], from: "start" },
            ease: E.quart,
            delay: 0.2,
            clearProps: "transform",
          },
        );
        ```
        ```
        gsap.to(".step-icon", {
          y: -8,
          ...PRESETS.GLOW_PULSE,
          stagger: { each: STAGGER, from: "random" },
        });
        ```

### [Issue 147] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 30-30](frontend/app/(app)/profile/EGM.md#L30-L30) (Invariants)
*   **Discrepancy Description:** Major — "The account details card shows only the first 8 characters of the user id" is false. `frontend/app/(app)/profile/page.tsx` truncates the id to 8 characters only in the *collapsible card summary* (`user.id.slice(0, 8)...`); the account-details card it renders, `AccountDetailsCard` (`frontend/components/settings/profile/AccountDetailsCard.tsx`), prints the complete id (`{userId}`) in the `profile.details.userId` row, and truncates the access token to 10 characters instead.
*   **Rationale:** `frontend/app/(app)/profile/page.tsx:78` renders `ID: {user.id.slice(0, 8)}...` inside `renderDetailsSummary` (the collapsed accordion header), while `frontend/components/settings/profile/AccountDetailsCard.tsx:28-30` renders `{userId}` in full and `:44-47` renders `${accessToken.slice(0, 10)}...` or the literal `"Not available"`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant misattributes the 8-character truncation to the wrong element: the truncation lives in the page's collapsed summary line, and the account-details card deliberately shows the full user id while masking the credential (token → 10 chars). The sensitive value — the access token — is already masked, so this is a wrong-invariant/missing-side-effect defect in the contract text rather than an unpatched exposure; the contract should state both facts.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/profile/EGM.md — Invariants
    *   Change: replace
        ```
        - The account details card shows only the first 8 characters of the user id.
        ```
        with
        ```
        - The collapsible summary line shows only the first 8 characters of the user
          id; the account details card shows the full user id and truncates the
          access token to its first 10 characters.
        ```

### [Issue 148] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 31-31](frontend/app/(app)/profile/EGM.md#L31-L31) (Invariants)
*   **Discrepancy Description:** Major — "All user-facing copy comes from `useLocale()`" is false. The same page hardcodes "Loading profile...", "ID: " and "Joined ", and `AccountDetailsCard` hardcodes "Not available"; none of these go through `t()`.
*   **Rationale:** `frontend/app/(app)/profile/page.tsx:60` (`Loading profile...`), `:78` (`ID: `) and `:80` (`Joined `) are literals; `frontend/components/settings/profile/AccountDetailsCard.tsx:47` is the literal `"Not available"`. The page already imports `useLocale` (`:13`) and holds `t` (`:25`), and `AccountDetailsCard` receives a `t` prop (`AccountDetailsCard.tsx:10`), so both components can localize without new plumbing.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant is true and is the project-wide convention (`frontend/app/EGM.md:65-66`); the components are the deviants, so the edit belongs in the source and the dictionaries. The two new keys live in the existing `profile.ts` namespace, so the per-file namespace convention and the 1:1 en/vi key parity (`frontend/lib/i18n/locales/vi/EGM.md:38`) are preserved; no contract text changes are needed.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/profile/page.tsx:60, 78, 80; frontend/components/settings/profile/AccountDetailsCard.tsx:47; frontend/lib/i18n/locales/en/profile.ts; frontend/lib/i18n/locales/vi/profile.ts
    *   Change: in profile/page.tsx replace `Loading profile...` → `{t("profile.loading")}`, `ID: ` → `{t("profile.summary.id")}: `, `Joined ` → `{t("profile.summary.joined")} `; in AccountDetailsCard.tsx replace `: "Not available"` → `: t("profile.details.tokenUnavailable")`; add to en/profile.ts `'profile.loading': 'Loading profile…'`, `'profile.summary.id': 'ID'`, `'profile.summary.joined': 'Joined'`, `'profile.details.tokenUnavailable': 'Not available'` and the same four key names with Vietnamese copy to vi/profile.ts.

### [Issue 149] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 8-9](frontend/app/(app)/t/EGM.md#L8-L9) (Overview)
*   **Discrepancy Description:** Nit — no route exists at the `/t` level. "Two entry points sit at this level — creating a group, and the redirect shim for a bare tenant URL" describes `/t` as a routable level, but `frontend/app/(app)/t/` contains no `page.tsx`; the only pages beneath it are `/t/new/page.tsx` and `/t/[tenantId]/page.tsx`. The "redirect shim for a bare tenant URL" is the `/t/{tenantId}` page, one segment deeper.
*   **Rationale:** `ls frontend/app/(app)/t` → `EGM.md`, `[tenantId]`, `new`; `frontend/app/(app)/t/[tenantId]/page.tsx:6-9` is the shim that redirects `/t/{tenantId}` → `/t/{tenantId}/dashboard`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The sentence is not describing a route at `/t`; it is describing the two entry points *under* the `/t` prefix, which is what the contract's own Subdirectories section already lists correctly (`frontend/app/(app)/t/EGM.md:12-16`: "the `/t/new` form … " and "the `/t/{tenantId}` routes: the redirect shim plus the dashboard, finance, …"). The wording "at this level" is the only ambiguous part, so a small wording fix (and no behavioural or structural change) settles it.
*   ***Proposed Edit:*** 
    *   Location: frontend/app/(app)/t/EGM.md — Overview
    *   Change: replace
        ```
        Two entry points sit at this level — creating a group, and the redirect
        shim for a bare tenant URL — with the per-tenant pages one level deeper.
        ```
        with
        ```
        Two entry points sit under this prefix — `/t/new` (creating a group) and
        `/t/{tenantId}` (the redirect shim for a bare tenant URL) — with the
        per-tenant pages one level deeper still.
        ```

### [Issue 150] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 25-26](frontend/app/(app)/t/[tenantId]/EGM.md#L25-L26) (Interface)
*   **Discrepancy Description:** Major — the Events sub-route's redirect target does not resolve. The contract lists "Events — the retired events hub, kept as a redirect to the calendar", but `frontend/app/(app)/t/[tenantId]/events/page.tsx` redirects to the absolute path `/calendar`, and no page exists at `/calendar` (the calendar page is `/t/[tenantId]/calendar`).
*   **Rationale:** `frontend/app/(app)/t/[tenantId]/events/page.tsx:19` calls `redirect(\`/calendar\`)` after `void params;`; the only calendar page is `frontend/app/(app)/t/[tenantId]/calendar/page.tsx`, and `frontend/app/(app)/t/[tenantId]/page.tsx:6-9` shows the pattern for a tenant-scoped redirect.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The code is wrong, not the contract: the contract's promise ("kept as a redirect to the calendar") is the intended behaviour, and the code fulfils it with a path that does not exist, so the redirect lands on the 404 boundary instead of the calendar. The fix belongs in the source page, which already receives `params.tenantId` and currently discards it. The same change makes the sibling contract accurate — see Issue 20, whose contract text must be rewritten in the same edit set.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/events/page.tsx:6-19
    *   Change: replace the page body so the redirect is tenant-scoped:
        ```
        export default async function EventsRedirectPage({
          params,
        }: {
          params: Promise<{ tenantId: string }>;
        }) {
          const { tenantId } = await params;
          redirect(`/t/${tenantId}/calendar`);
        }
        ```
        (drop the `void params;` line and the `// Server component — params is a plain object …` comment).

### [Issue 151] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 40-42](frontend/app/(app)/t/[tenantId]/finance/EGM.md#L40-L42) (Side Effects)
*   **Discrepancy Description:** Nit — wrong list count. "Fetches four paginated lists through `usePaginatedData`: `memberApi.list`, `cashOutApi.list`, `paymentApi.list`, `transferApi.list`, and `activityApi.list`" names five clients, and the page indeed makes five `usePaginatedData` calls (members, expenses, payments, transfers, activities) — not four.
*   **Rationale:** `frontend/app/(app)/t/[tenantId]/finance/page.tsx` calls `usePaginatedData` at lines 92 (members), 101 (expenses), 110 (payments), 129 (transfers) and 145 (activities).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The enumeration and the code agree on five; only the word "four" is wrong, so it is a stale count in the contract text.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/finance/EGM.md — Side Effects
    *   Change: replace
        ```
        - Fetches four paginated lists through `usePaginatedData`:
          `memberApi.list`, `cashOutApi.list`, `paymentApi.list`, `transferApi.list`,
          and `activityApi.list`.
        ```
        with
        ```
        - Fetches five paginated lists through `usePaginatedData`:
          `memberApi.list`, `cashOutApi.list`, `paymentApi.list`, `transferApi.list`,
          and `activityApi.list`.
        ```

### [Issue 152] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 45-47](frontend/app/(app)/t/[tenantId]/members/EGM.md#L45-L47) (Invariants)
*   **Discrepancy Description:** Major — `?filter=` is not stripped from the URL. The invariant states "The URL carries the transient state: `?edit={id}` opens the edit slide-over, `?new=1` opens the create slide-over, and `?filter=` seeds the filter. **Each is stripped from the URL after it has been consumed.**" In `frontend/app/(app)/t/[tenantId]/members/page.tsx` only `edit` and `new` are removed via `next.delete(...)` + `router.replace(...)`; the `filter` param is read into `setFilter(filterParam)` and left in the URL.
*   **Rationale:** `frontend/app/(app)/t/[tenantId]/members/page.tsx:86-91` (delete `edit`), `:96-101` (delete `new`), `:103-109` (read `filter`, no delete). The persistence is deliberate: `frontend/components/members/MemberListToolbar.tsx:26-28` documents "mirrors the URL `?filter=` query so the selection is shareable and survives refresh" and writes it at `:38-45`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract is the inaccurate side here: `?filter=` is not transient state at all — it is a durable, shareable selection that the toolbar deliberately mirrors into the URL — so the "each is stripped" rule only holds for `?edit=` and `?new=`. Stripping `?filter=` in the page would break the shareable-filter behaviour the toolbar implements and documents, so the code must not change; the contract sentence must instead distinguish the two groups.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/members/EGM.md — Invariants
    *   Change: replace
        ```
        - The URL carries the transient state: `?edit={id}` opens the edit
          slide-over, `?new=1` opens the create slide-over, and `?filter=` seeds the
          filter. Each is stripped from the URL after it has been consumed.
        ```
        with
        ```
        - The URL carries two kinds of state. `?edit={id}` opens the edit
          slide-over and `?new=1` opens the create slide-over; both are transient
          and are stripped from the URL once consumed. `?filter=` seeds the filter
          and is durable: the toolbar mirrors the active filter back into the URL so
          the selection is shareable and survives a refresh, and it is only dropped
          when the selection returns to "all".
        ```

### [Issue 153] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 48-49](frontend/app/(app)/t/[tenantId]/calendar/EGM.md#L48-L49) (Invariants)
*   **Discrepancy Description:** Major — the header "new event" default is not tomorrow at 19:00 when a day is selected. The Interface says `handleCreateFromHeader()` "opens the create modal defaulting to tomorrow at 19:00" and the Invariant says "The header 'new event' default is tomorrow at 19:00 — the common evening slot — rather than 'now'". In `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` the handler computes `setModalPrefill(selectedDate ?? tomorrow)`, where `selectedDate` is the stale closure value captured before the `setSelectedDate(null)` on the line above takes effect. Whenever a day was already selected, the modal prefills that old day instead of tomorrow at 19:00, so the stated default only holds when no day is selected.
*   **Rationale:** `frontend/app/(app)/t/[tenantId]/calendar/page.tsx:170-183`: line 171 `setSelectedDate(null);`, lines 176-178 build `tomorrow` at 19:00, line 179 `setModalPrefill(selectedDate ?? tomorrow);` (stale `selectedDate`), line 181 `setModalSourceDate(selectedDate);` — the selected day is kept only as the panel to return to, and `selectedDate` is `startOfDay(date)` (`:158`), so the prefill lands on midnight of the old day.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states the intended behaviour and the code's own comment agrees ("Default to tomorrow at 19:00 — most events are scheduled for an evening slot", `calendar/page.tsx:173-175`); the `selectedDate ??` term is a stale-closure slip in an expression whose two branches cannot both be intended — the handler deliberately clears the selection (`setSelectedDate(null)`, line 171) and keeps the day only as `modalSourceDate` for `backFromModal`. The contract is therefore right and the code is wrong, so the edit belongs in the source file.
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/calendar/page.tsx:179
    *   Change: replace
        ```
            setModalPrefill(selectedDate ?? tomorrow);
        ```
        with
        ```
            setModalPrefill(tomorrow);
        ```
        (keep `setModalSourceDate(selectedDate);` on the next line unchanged — it is what restores the day panel on `backFromModal`.)

### [Issue 154] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 24-25](frontend/app/(app)/t/[tenantId]/activity/EGM.md#L24-L25) (Invariants)
*   **Discrepancy Description:** Major — the chip-label fallback can never fire, and the `activity.*` keys are absent from both dictionaries. "The chip labels fall back to the raw event name when the translation key is missing" is not what happens: `t()` in `frontend/lib/i18n/index.ts` returns the **key string itself** on a miss (`if (!message) return key;`), which is truthy, so the `t(\`activity.filter.${event}\`) || event` fallback in `frontend/app/(app)/t/[tenantId]/activity/page.tsx` never yields the raw event name - it yields `activity.filter.<event>`. The same defect makes `t("activity.title") || "Activity Log"` and `t("activity.subtitle") || "Audit trail for tenant mutations."` render the raw key. Verified against the dictionaries: `activity.title`, `activity.subtitle` and `activity.filter.all` are absent from both `frontend/lib/i18n/locales/en/` and `frontend/lib/i18n/locales/vi/` (no `activity.ts` namespace file exists in either locale).
*   **Rationale:** `frontend/lib/i18n/index.ts:34-40` (`createTranslator` returns `key` when the message is missing); `frontend/app/(app)/t/[tenantId]/activity/page.tsx:31, 34, 40, 47`; `ls frontend/lib/i18n/locales/en` shows no `activity.ts`, and `grep -rn "activity\." frontend/lib/i18n/locales/` matches only `finance.activity.*` and `dashboard.recent.empty`. The page therefore renders the literal strings "activity.title", "activity.subtitle" and "activity.filter.all" as its heading, subtitle and "All events" chip.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The dictionaries change, not the contract: the invariant states a behaviour the implementation should have, and the locale system is the project's answer for user-facing copy (24 namespaces, en/vi 1:1 by `frontend/lib/i18n/locales/vi/EGM.md:38`). The `||` idiom is unfixable on its own because `t()` returns a truthy key on a miss, so the page must compare the returned string against the key to detect a miss. Because the activity copy needs its own prefix, a new `activity.ts` namespace file is required, which makes the namespace count 24 → 25 in `frontend/lib/i18n/locales/en/EGM.md:7`, `frontend/lib/i18n/locales/vi/EGM.md:5` and `frontend/lib/i18n/locales/EGM.md:11-12`, and requires an `activity: Dictionary` entry in both locale Interface lists.
*   ***Proposed Edit:***
    *   Location: frontend/lib/i18n/locales/en/activity.ts (new), frontend/lib/i18n/locales/vi/activity.ts (new), frontend/lib/i18n/locales/en/index.ts, frontend/lib/i18n/locales/vi/index.ts, frontend/app/(app)/t/[tenantId]/activity/page.tsx:31-51, frontend/lib/i18n/locales/en/EGM.md:7 and Interface list, frontend/lib/i18n/locales/vi/EGM.md:5 and Interface list, frontend/lib/i18n/locales/EGM.md:11-12
    *   Change: create `frontend/lib/i18n/locales/en/activity.ts`:
        ```
        import { Dictionary } from "../../types";

        export const activity: Dictionary = {
          'activity.title': 'Activity Log',
          'activity.subtitle': 'Audit trail for tenant mutations.',
          'activity.filter.all': 'All events',
          'activity.filter.share_token.rotated': 'Share token rotated',
          'activity.filter.member.archived': 'Member archived',
          'activity.filter.member.restored': 'Member restored',
        };
        ```
        and the Vietnamese mirror with the same six key names; in both `index.ts` files add `import { activity } from "./activity";` and `...activity,` in the spread; in `activity/page.tsx` replace the `||` idiom with a miss-aware helper and use it:
        ```
        const label = (key: string, fallback: string) => {
          const value = t(key);
          return value === key ? fallback : value;
        };
        ```
        then `label("activity.title", "Activity Log")`, `label("activity.subtitle", "Audit trail for tenant mutations.")`, `label("activity.filter.all", "All events")` and, per event, `label(\`activity.filter.${event}\`, event)`; finally update the three namespace counts from 24 to 25 and add `activity: Dictionary` (`activity.ts`) to the Interface lists of `frontend/lib/i18n/locales/en/EGM.md` and `frontend/lib/i18n/locales/vi/EGM.md`.

### [Issue 155] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 13-15](frontend/app/(app)/t/[tenantId]/events/EGM.md#L13-L15) (Invariants)
*   **Discrepancy Description:** Major — the redirect target `/calendar` is not a route, and the stated resolution mechanism does not exist. The contract asserts "The redirect target is the absolute path `/calendar`, not a tenant-scoped path — the calendar route is resolved by the surrounding `(app)` layout, which injects the tenant id from the URL." The code (`redirect(\`/calendar\`)`) does redirect there, but there is no `page.tsx` at `/calendar` (the calendar lives at `/t/{tenantId}/calendar`), and the `(app)` layout cannot supply it: `useCurrentTenant` extracts the tenant id with `/^\/t\/([^/]+)/`, which never matches `/calendar`. The redirect therefore lands on the 404 boundary, not on the calendar.
*   **Rationale:** `frontend/app/(app)/t/[tenantId]/events/page.tsx:19` (`redirect(\`/calendar\`)`); `frontend/lib/hooks/use-current-tenant.ts:14` (`pathname.match(/^\/t\/([^/]+)/)`); no `page.tsx` exists at `frontend/app/calendar/`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states a mechanism that does not exist — the `(app)` layout resolves a tenant only from a `/t/{id}` prefix and never injects one into a redirect — and a target that is not a route. After the code fix in Issue 15 the redirect becomes tenant-scoped, so this contract text must be rewritten in the same edit set to state the real target and the real source of the tenant id (the route's own params).
*   ***Proposed Edit:***
    *   Location: frontend/app/(app)/t/[tenantId]/events/EGM.md — Interface (line 9-10), Invariants (lines 13-17), Side Effects (line 20)
    *   Change: replace the Interface bullet
        ```
        - `EventsRedirectPage` — default export; a Server Component that redirects to
          `/calendar`.
        ```
        with
        ```
        - `EventsRedirectPage` — default export; an async Server Component that awaits
          its params and redirects to `/t/{tenantId}/calendar`.
        ```
        replace the Invariants
        ```
        - The redirect target is the absolute path `/calendar`, not a tenant-scoped
          path — the calendar route is resolved by the surrounding `(app)` layout,
          which injects the tenant id from the URL.
        - The route never renders UI. Any inbound link to the old events URL lands
          on the calendar instead of a 404.
        ```
        with
        ```
        - The redirect target is the tenant-scoped calendar `/t/{tenantId}/calendar`;
          the tenant id comes from the route's own params promise, not from the
          surrounding `(app)` layout, which resolves a tenant only from a `/t/{id}`
          prefix.
        - The route never renders UI. Any inbound link to the old events URL lands
          on that tenant's calendar instead of a 404.
        ```
        and replace the Side Effects line
        ```
        - Issues a server-side `redirect()` to `/calendar`.
        ```
        with
        ```
        - Issues a server-side `redirect()` to `/t/{tenantId}/calendar`.
        ```

### [Issue 156] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 23-25](frontend/app/oauth-callback/EGM.md#L23-L25) (Invariants)
*   **Discrepancy Description:** Major — `/t` is not a route, so the stated fallback destination does not exist. The contract says "When the redirect carries a tenant id the user continues into `/t/{tenantId}/telegram-link` — the share-flow continuation. Otherwise they land on `/t`, the tenant list", and the Side Effects list `/t` among the navigation targets. `frontend/app/(app)/t/` has no `page.tsx`, so `/t` resolves to no page (404), and there is no tenant-list page anywhere in the app.
*   **Rationale:** `frontend/app/oauth-callback/page.tsx:52-54` (`router.replace("/t")`); `ls frontend/app/(app)/t` → `EGM.md`, `[tenantId]`, `new` only; `frontend/app/(app)/t/new/page.tsx:20-23` records that "its tenant-list concern moves to the sidebar"; `frontend/app/(app)/layout.tsx:144-146` redirects an unresolved tenant to `/t/new`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The code must be fixed, not the contract: `/t` is a dead destination that 404s every OAuth sign-in that carries no tenant id, so the contract's stated fallback ("the tenant list") has no implementation to describe. The real destination for a signed-in user without a tenant is `/t/new` — the same target the `(app)` layout uses when the tenant cannot be resolved (`frontend/app/(app)/layout.tsx:145`) — and the tenant list itself now lives in the app sidebar, so "the tenant list" as a route no longer exists. The contract sentence is therefore rewritten in the same edit set.
*   ***Proposed Edit:***
    *   Location: frontend/app/oauth-callback/page.tsx:52-54 (source) and frontend/app/oauth-callback/EGM.md — Invariants (lines 23-25) and Side Effects (lines 35-36)
    *   Change: in the source, replace
        ```
          if (tenantId) {
            router.replace(`/t/${tenantId}/telegram-link`);
          } else {
            router.replace("/t");
          }
        ```
        with
        ```
          if (tenantId) {
            router.replace(`/t/${tenantId}/telegram-link`);
          } else {
            router.replace("/t/new");
          }
        ```
        and in the contract replace
        ```
        - When the redirect carries a tenant id the user continues into
          `/t/{tenantId}/telegram-link` — the share-flow continuation. Otherwise
          they land on `/t`, the tenant list.
        ```
        with
        ```
        - When the redirect carries a tenant id the user continues into
          `/t/{tenantId}/telegram-link` — the share-flow continuation. Otherwise
          they land on `/t/new`, where they create or pick a group; the group list
          itself lives in the app sidebar, and there is no `/t` route.
        ```
        and in Side Effects replace `/t/{tenantId}/telegram-link`, `/t`, or with `/t/{tenantId}/telegram-link`, `/t/new`, or.

### [Issue 157] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 4-6](frontend/app/api/EGM.md#L4-L6) (Overview)
*   **Discrepancy Description:** Nit — stale module path. The shared API client is named as `lib/api.ts`; that file does not exist — the layer is the `frontend/lib/api/` package.
*   **Rationale:** `frontend/lib/api/` is a directory (`index.ts` plus the per-domain clients); `frontend/lib/api/EGM.md` documents it as the HTTP layer.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Stale path detail in the contract text; the component it names exists under a different path form.
*   ***Proposed Edit:***
    *   Location: frontend/app/api/EGM.md — Overview
    *   Change: replace
        ```
        The App Router route-handler tree. Every HTTP endpoint the browser calls
        directly — the ones that do not go through the shared API client in
        `lib/api.ts` — lives here as a `route.ts` file.
        ```
        with
        ```
        The App Router route-handler tree. Every HTTP endpoint the browser calls
        directly — the ones that do not go through the shared API client package
        `lib/api/` — lives here as a `route.ts` file.
        ```

### [Issue 158] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 23-23](frontend/lib/EGM.md#L23-L23) (Global Invariants)
*   **Discrepancy Description:** Major — "`api/` is the only place the frontend performs HTTP" is false. `frontend/lib/hooks/use-cached-fetch.ts` performs a raw `fetch(url)` outside the API layer (`fetch(url).then(r => r.json())`), and `frontend/lib/hooks/EGM.md` documents that behaviour, so the two sibling contracts contradict each other.
*   **Rationale:** `frontend/lib/hooks/use-cached-fetch.ts:59-63` (`fetch(url)`); `frontend/lib/hooks/EGM.md:56` ("**Network**: `useCachedFetch` calls `fetch` against the given URL"); `frontend/lib/hooks/use-tenant-dashboard-data.ts:21-23` ("useCachedFetch is exposed as a primitive for direct URL fetches").
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The general rule and the specific contract are both accurate about their own subject; the general one simply overstates. The rule's operative half ("Ad-hoc `fetch` calls in pages or components are a contract violation — use a domain client") is honoured everywhere in the tree: the only raw `fetch` in `frontend/app` and `frontend/components` is `frontend/components/members/ArchiveSidePanel.tsx:69`, which is a local callback named `fetch`, not the global. The useful part of the invariant must be preserved verbatim; the only change is to name the one sanctioned exception that `frontend/lib/hooks/EGM.md` already documents, so the two sibling contracts stop contradicting each other.
*   ***Proposed Edit:***
    *   Location: frontend/lib/EGM.md — Global Invariants
    *   Change: replace
        ```
        - `api/` is the only place the frontend performs HTTP. Ad-hoc `fetch` calls in pages or components are a contract violation — use a domain client.
        ```
        with
        ```
        - `api/` is the only place the frontend performs backend HTTP. Ad-hoc `fetch` calls in pages or components are a contract violation — use a domain client. The one sanctioned exception is the shared `useCachedFetch` primitive in `lib/hooks/`, which fetches a caller-supplied URL directly (see `lib/hooks/EGM.md`).
        ```

### [Issue 159] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 32-32](frontend/lib/EGM.md#L32-L32) (Global Invariants)
*   **Discrepancy Description:** Nit — "The barrels use explicit named re-exports (never `export *`)" is false. `frontend/lib/i18n/index.ts` ends with `export * from './types'`, and the three in-package primitive barrels `frontend/lib/ui/otp-input/index.ts`, `frontend/lib/ui/scroll-area/index.ts` and `frontend/lib/ui/member-initial-avatar/index.ts` each use `export * from './<primitive>'`. (`frontend/lib/i18n/EGM.md` and the three `lib/ui/*/EGM.md` files document those `export *` statements explicitly.)
*   **Rationale:** `frontend/lib/i18n/index.ts:5` (`export * from './types';`); `frontend/lib/ui/otp-input/index.ts:1`, `frontend/lib/ui/scroll-area/index.ts:1`, `frontend/lib/ui/member-initial-avatar/index.ts:1`; each is documented at `frontend/lib/i18n/EGM.md:18`, `frontend/lib/ui/otp-input/EGM.md:22`, `frontend/lib/ui/scroll-area/EGM.md:11`, `frontend/lib/ui/member-initial-avatar/EGM.md:15`. The package barrels `api/index.ts`, `types/index.ts` and `ui/index.ts` do use explicit named re-exports.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The rule as written is absolute and false, but the four exceptions are deliberate, single-module re-exports that the owning child contracts document one by one — the reviewability goal the rule serves (an explicit, reviewable public surface) is met by a one-module `export *` exactly as it is by a named list. Rewriting the four barrels would contradict four child contracts that are audited as accurate, so the parent rule must state its exceptions instead.
*   ***Proposed Edit:***
    *   Location: frontend/lib/EGM.md — Global Invariants
    *   Change: replace
        ```
        - The barrels use explicit named re-exports (never `export *`), so the public surface of each package is an explicit, reviewable list.
        ```
        with
        ```
        - The package barrels (`api/`, `types/`, `ui/`) use explicit named re-exports, so the public surface of each package is an explicit, reviewable list. The exceptions are the single-primitive in-package barrels — `ui/otp-input/`, `ui/scroll-area/`, `ui/member-initial-avatar/` — and the `i18n` type re-export, each of which re-exports exactly one module and is documented in its own contract.
        ```

### [Issue 160] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 66-66](frontend/lib/api/EGM.md#L66-L66) (Side Effects)
*   **Discrepancy Description:** Nit — wrong console-log prefix. The Side Effects list "`[Auth] Token expired, refreshing...`, `[Auth] Refresh successful, retrying request:`, `[Auth] Refresh failed, logging out` (and the `[API/Agents]` variants)", and warns when a request has no token. The agents-service variants in `frontend/lib/api/http.ts` are prefixed `[Auth/Agents]` (`[Auth/Agents] Token expired, refreshing...`, `[Auth/Agents] Refresh successful, retrying request:`, `[Auth/Agents] Refresh failed, logging out`), not `[API/Agents]`.
*   **Rationale:** `frontend/lib/api/http.ts:177` (`[Auth] Token expired, refreshing...`), `:184` (`[Auth] Refresh successful, retrying request:`), `:199` (`[Auth] Refresh failed, logging out`), `:252`/`:259`/`:270` (the `[Auth/Agents]` trio); the `[API/Agents]` prefix does occur at `:232` (`[API/Agents] No token found for request:`), while the main service uses `[API]` at `:157`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract mislabels the prefix of the three agents-service refresh messages; the code is internally consistent (`[Auth]` for the main service, `[Auth/Agents]` for the agents service). A wrong string in a contract's Side Effects list is a stale detail, so the text is what changes.
*   ***Proposed Edit:***
    *   Location: frontend/lib/api/EGM.md — Side Effects
    *   Change: replace
        ```
        - **Console**: logs `[Auth] Token expired, refreshing...`, `[Auth] Refresh successful, retrying request:`, `[Auth] Refresh failed, logging out` (and the `[API/Agents]` variants), and warns when a request has no token.
        ```
        with
        ```
        - **Console**: logs `[Auth] Token expired, refreshing...`, `[Auth] Refresh successful, retrying request:`, `[Auth] Refresh failed, logging out` (and the `[Auth/Agents]` variants of the same three messages), and warns `[API] No token found for request: <path>` (or `[API/Agents] …` on the agents service) when a request has no token.
        ```

### [Issue 161] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 30-30](frontend/lib/hooks/EGM.md#L30-L30) (Invariants)
*   **Discrepancy Description:** Major — the claimed 60-second cache TTL is never enforced. "The `useCachedFetch` cache is module-level and survives unmount/remount within the same browser session, keyed by URL, with a 60-second TTL." `frontend/lib/hooks/use-cached-fetch.ts` declares `const TTL_MS = 60_000` but never reads it: `read(url)` is a bare `CACHE.get(url)` and `write(url, data)` only stores `{ ts, data }`. No entry is ever expired, so the cache has no TTL at all (and `ts` is dead state).
*   **Rationale:** `frontend/lib/hooks/use-cached-fetch.ts:6-15` (`CACHE`, `TTL_MS`, `read`, `write`); `grep -n "TTL_MS" frontend/lib/hooks/use-cached-fetch.ts` matches only the declaration at line 7.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The contract states a real intent and the code already carries the pieces for it (`TTL_MS` and a `ts` timestamp per entry) — this is an unfinished implementation, not a deliberate design, so the contract is right and the source is what must change. The impact today is bounded because `useCachedFetch` has no production caller (only `frontend/lib/hooks/__tests__/use-cached-fetch.test.tsx`), but the TTL is a data-freshness rule and the contract must not keep promising a behaviour the cache does not have.
*   ***Proposed Edit:***
    *   Location: frontend/lib/hooks/use-cached-fetch.ts:9-11
    *   Change: replace
        ```
        function read(url: string): { ts: number; data: unknown } | undefined {
          return CACHE.get(url);
        }
        ```
        with
        ```
        function read(url: string): { ts: number; data: unknown } | undefined {
          const entry = CACHE.get(url);
          if (!entry) return undefined;
          if (Date.now() - entry.ts > TTL_MS) {
            CACHE.delete(url);
            return undefined;
          }
          return entry;
        }
        ```

### [Issue 162] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 40-40](frontend/lib/i18n/locales/en/EGM.md#L40-L40) (Invariants)
*   **Discrepancy Description:** Major — "Keys are namespaced by their file" is false. `frontend/lib/i18n/locales/en/settlement.ts` owns 17 `settle.*` keys and 11 `debts.*` keys in addition to its `settlement.*` keys; `frontend/lib/i18n/locales/en/cashout.ts` owns both 101 `cashOut.*` keys and 55 `cashout.*` keys; `frontend/lib/i18n/locales/en/quickaction.ts` owns 23 `quickAction.*` keys under a file named `quickaction.ts`. The namespace prefixes do not track the files that hold them.
*   **Rationale:** Per-file key counts: `frontend/lib/i18n/locales/en/settlement.ts` → 39 `settlement.*`, 17 `settle.*`, 11 `debts.*`; `frontend/lib/i18n/locales/en/debts.ts` → 43 `debts.*`; `frontend/lib/i18n/locales/en/cashout.ts` → 101 `cashOut.*`, 55 `cashout.*`; `frontend/lib/i18n/locales/en/quickaction.ts` → 23 `quickAction.*`. The 55 lowercase `cashout.*` keys have **zero** references anywhere in the frontend (`grep -rnE "['\"\`]cashout\." frontend --include=*.ts --include=*.tsx` outside the locale directories returns nothing), while the camel-case `cashOut.*` set is referenced 136 times.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The invariant is worth keeping — a translator must be able to find every key of a prefix in one file — but two of the three cited cases are real and one is not. `debts.*` is genuinely split across `debts.ts` and `settlement.ts` (the 11 `debts.settleAll.*`/`debts.simplified.*` keys sit in the settlement file), and `cashout.ts` holds two spellings of the same namespace, of which the lowercase half is dead. `quickaction.ts`/`quickAction.*` is *not* a violation: it is the house convention that the file name is the namespace in lower case (`quickaction.ts` → `quickAction.*`), exactly as `telegram-link.ts` → `telegramLink.*` already does (`frontend/lib/i18n/locales/en/EGM.md:35`). So the fix is two code moves plus one contract reword that states the convention accurately.
*   ***Proposed Edit:***
    *   Location: frontend/lib/i18n/locales/en/settlement.ts, frontend/lib/i18n/locales/en/debts.ts, frontend/lib/i18n/locales/en/cashout.ts (source) and frontend/lib/i18n/locales/en/EGM.md — Invariants (line 40)
    *   Change: move the 11 `debts.settleAll.*` / `debts.simplified.*` keys from `frontend/lib/i18n/locales/en/settlement.ts` into `frontend/lib/i18n/locales/en/debts.ts` (key strings unchanged, so no call site changes); delete the 55 unused lowercase `cashout.*` keys from `frontend/lib/i18n/locales/en/cashout.ts`, leaving only the live `cashOut.*` set in that file; and in the contract replace
        ```
        - Keys are namespaced by their file: `auth.*` lives only in `auth.ts`, `share.*` only in `share.ts`, and so on.
        ```
        with
        ```
        - Keys are namespaced by their file: `auth.*` lives only in `auth.ts`, `share.*` only in `share.ts`, and so on — a prefix's keys are never split across two files. The file name is the namespace in lower case or kebab-case (`quickaction.ts` holds `quickAction.*`, `telegram-link.ts` holds `telegramLink.*`, `cashout.ts` holds `cashOut.*`); `settlement.ts` additionally holds the `settle.*` settle-tab copy, which lives in no other file.
        ```

### [Issue 163] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 31-31](frontend/lib/i18n/locales/en/EGM.md#L31-L31) (Interface)
*   **Discrepancy Description:** Nit — `guide` is not typed as `Dictionary`. The Interface lists `guide: Dictionary` (`guide.ts`), but `frontend/lib/i18n/locales/en/guide.ts` declares `export const guide = {` with no `: Dictionary` annotation — the only namespace file in the directory that omits it.
*   **Rationale:** `frontend/lib/i18n/locales/en/guide.ts:1` (`export const guide = {`) and no `import { Dictionary }` line, while all 23 other namespace files use `export const <name>: Dictionary = {` with `import { Dictionary } from "../../types";` (e.g. `frontend/lib/i18n/locales/en/profile.ts:1-3`); `frontend/lib/i18n/locales/en/EGM.md:44` already documents `share.ts` as the single typed exception.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The Interface list is the accurate description of the intended shape and matches 23 of the 24 files, so the odd file out is the code, not the contract. Annotating the export is behaviour-preserving: every one of `guide.ts`'s 50 values is a string literal (checked), so `Dictionary` (`Record<string, string>`) is satisfied.
*   ***Proposed Edit:***
    *   Location: frontend/lib/i18n/locales/en/guide.ts:1
    *   Change: replace
        ```
        export const guide = {
        ```
        with
        ```
        import { Dictionary } from "../../types";

        export const guide: Dictionary = {
        ```

### [Issue 164] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 37-39](frontend/lib/i18n/locales/vi/EGM.md#L37-L39) (Invariants)
*   **Discrepancy Description:** Major — "Keys are namespaced by their file" is false. `frontend/lib/i18n/locales/vi/settlement.ts` owns 17 `settle.*` and 11 `debts.*` keys besides `settlement.*`; `frontend/lib/i18n/locales/vi/cashout.ts` owns both `cashOut.*` and `cashout.*` keys; `frontend/lib/i18n/locales/vi/quickaction.ts` owns `quickAction.*` keys under a file named `quickaction.ts`.
*   **Rationale:** Per-file key counts in the `vi` tree mirror `en`: `frontend/lib/i18n/locales/vi/settlement.ts` → 39 `settlement.*`, 17 `settle.*`, 11 `debts.*`; `frontend/lib/i18n/locales/vi/debts.ts` → 43 `debts.*`; `frontend/lib/i18n/locales/vi/cashout.ts` → 101 `cashOut.*`, 55 `cashout.*`; `frontend/lib/i18n/locales/vi/quickaction.ts` → 23 `quickAction.*`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same defect as Issue 27 in the `vi` tree, and it must be fixed there: `frontend/lib/i18n/locales/vi/EGM.md:38` requires "The key set must match the English locale exactly (`../en/`)", so leaving `vi` untouched while `en` moves keys would create a drift of its own. Note that the sentence the drift report quotes ("Keys are namespaced by their file") does **not** exist in `frontend/lib/i18n/locales/vi/EGM.md` — the `vi` contract states no per-file naming rule — so no `vi` contract text needs to change; the `vi` fix is source-only and mirrors the `en` moves exactly.
*   ***Proposed Edit:***
    *   Location: frontend/lib/i18n/locales/vi/settlement.ts, frontend/lib/i18n/locales/vi/debts.ts, frontend/lib/i18n/locales/vi/cashout.ts
    *   Change: mirror the `en` restructuring exactly — move the 11 `debts.settleAll.*` / `debts.simplified.*` keys from `frontend/lib/i18n/locales/vi/settlement.ts` into `frontend/lib/i18n/locales/vi/debts.ts` (key strings unchanged, so no call site changes), and delete the 55 unused lowercase `cashout.*` keys from `frontend/lib/i18n/locales/vi/cashout.ts`, leaving only the live `cashOut.*` set in that file; the `vi` dictionary's key set must stay identical to `en`'s.

### [Issue 165] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 29-29](frontend/lib/i18n/locales/vi/EGM.md#L29-L29) (Interface)
*   **Discrepancy Description:** Nit — `guide` is not typed as `Dictionary`. The Interface lists `guide: Dictionary` (`guide.ts`), but `frontend/lib/i18n/locales/vi/guide.ts` declares `export const guide = {` without the `Dictionary` annotation.
*   **Rationale:** `frontend/lib/i18n/locales/vi/guide.ts:1` (`export const guide = {`) with no `import { Dictionary }` line, while the other 23 `vi` namespace files use `export const <name>: Dictionary = {` with `import { Dictionary } from "../../types";`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same as Issue 28: the Interface list matches the shape used by 23 of 24 files, so the file is the odd one out and the annotation is the fix. All 50 values in `vi/guide.ts` are string literals, so `Dictionary` is satisfied.
*   ***Proposed Edit:***
    *   Location: frontend/lib/i18n/locales/vi/guide.ts:1
    *   Change: replace
        ```
        export const guide = {
        ```
        with
        ```
        import { Dictionary } from "../../types";

        export const guide: Dictionary = {
        ```

### [Issue 166] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 55-55](mcp/EGM.md#L55-L55) (Global Invariants)
*   **Discrepancy Description:** The envelope invariant "`{"success", "message", "data"}`" does not hold for every tool: `validate_cash_out` (`courtpay_mcp/tools/_expense_create.py:89`, reached via `_register_expense.py:196`) returns a flat dict `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` — no `success`/`message`/`data` keys. The register docstring itself documents that flat shape, so the contract and the code disagree about the contract of one of the 56 tools.
*   **Rationale:** The envelope invariant "`{"success", "message", "data"}`" does not hold for every tool: `validate_cash_out` (`courtpay_mcp/tools/_expense_create.py:89`, reached via `_register_expense.py:196`) returns a flat dict `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` — no `success`/`message`/`data` keys. The register docstring itself documents that flat shape, so the contract and the code disagree about the contract of one of the 56 tools.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The drift finding is factually correct: `mcp/courtpay_mcp/tools/_expense_create.py:89-96` returns the flat report and it is the only registered tool that does — every other flat `return {` in `tools/` is a private helper (`_serialize_transfer`, `_serialize_activity`, `_serialize_event`, `_qr_response_data`, `_build_settlement_data`, `_build_line_item_data`), not a tool result. The fix belongs in the contract, not the code, because the model-facing contract for this tool is the register docstring at `mcp/courtpay_mcp/tools/_register_expense.py:227-238`, which explicitly documents the flat shape and keys the workflow off it ("If ok=true and no missing_members → proceed to create_expense"). The envelope cannot carry the report without either dropping the errors/draft on a failed validation or emitting a contradictory `success: true` alongside `data.ok: false`. The invariant stays in force for the 55 operation tools; the contract just has to name the one documented exception instead of claiming a universality that does not exist. (Companion nit, outside the contract: `mcp/courtpay_mcp/tools/_response.py:3-4` also states "Every tool returns a dict envelope" — that module docstring should say "Every tool except the dry-run validator".)
*   ***Proposed Edit:***
    *   Location: `mcp/EGM.md` → `## Global Invariants`
    *   Change: replace the bullet
        `- **Every tool returns the same envelope** — `{"success", "message", "data"}` — with `message` for the LLM and `data` for programmatic chaining.`
      with
        `- **Every tool returns the same envelope** — `{"success", "message", "data"}` — with `message` for the LLM and `data` for programmatic chaining. The single documented exception is `validate_cash_out`, the dry-run validator, which returns a flat validation report — `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` — so the model can read the verdict, the errors and the normalized draft directly (see `courtpay_mcp/tools/_register_expense.py`, "Returns").`

### [Issue 167] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 57-57](mcp/EGM.md#L57-L57) (Global Invariants)
*   **Discrepancy Description:** "otherwise the tool raises `ValueError` (HTTP 400)" is not the actual behaviour for tool-level errors. The MCP SDK converts an exception raised inside a tool into a JSON-RPC result with `isError=True` and HTTP 200 (`mcp/server/mcpserver/server.py:431`, `tools/base.py:156-158`); the repo's own `tests/test_error_handling.py` asserts "tool execution errors return HTTP 200 OK (not 400)". `main.py`'s `value_error_handler`/`general_exception_handler` only see exceptions that escape the MCP request handling, not exceptions raised inside a tool.
*   **Rationale:** "otherwise the tool raises `ValueError` (HTTP 400)" is not the actual behaviour for tool-level errors. The MCP SDK converts an exception raised inside a tool into a JSON-RPC result with `isError=True` and HTTP 200 (`mcp/server/mcpserver/server.py:431`, `tools/base.py:156-158`); the repo's own `tests/test_error_handling.py` asserts "tool execution errors return HTTP 200 OK (not 400)". `main.py`'s `value_error_handler`/`general_exception_handler` only see exceptions that escape the MCP request handling, not exceptions raised inside a tool.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/main.py:69-85` installs `value_error_handler` (400) and `general_exception_handler` (500) on the Starlette app, but the MCP SDK catches exceptions raised inside a tool first — `.venv/lib/python3.13/site-packages/mcp/server/mcpserver/server.py:431-443` returns `CallToolResult(..., is_error=True)` — and `mcp/tests/test_error_handling.py:84-88` asserts "tool execution errors return HTTP 200 OK (not 400)". The contract is the thing that is wrong: the transport-level behaviour is dictated by the MCP streamable-HTTP protocol and asserted by the repo's own test, so the contract must be corrected rather than the SDK behaviour. The authorization invariant itself ("the tool raises `ValueError`") is correct and is preserved verbatim.
*   ***Proposed Edit:***
    *   Location: `mcp/EGM.md` → `## Global Invariants`
    *   Change: replace the bullet
        `- **Mutations are authorized** — creator, transfer party, or tenant `admin`/`owner`; otherwise the tool raises `ValueError` (HTTP 400).`
      with
        `- **Mutations are authorized** — creator, transfer party, or tenant `admin`/`owner`; otherwise the tool raises `ValueError`. A `ValueError` raised inside a tool is caught by the MCP SDK and returned to the client as a JSON-RPC result with `isError=true` over HTTP 200; the `value_error_handler`/`general_exception_handler` installed in `main.py` only see exceptions that escape tool dispatch (see `courtpay_mcp/EGM.md` → Invariants).`

### [Issue 168] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 54-54](mcp/EGM.md#L54-L54) (Global Invariants)
*   **Discrepancy Description:** "Money is integer VND throughout — no floats anywhere in the ledger" is contradicted by the percentage split path: `_percentage_shares` (`courtpay_mcp/tools/_expense_shares.py:141`) computes `round(total_amount * pct / 100)`, i.e. true division producing a float plus Python's banker's rounding, before `_apply_percentage_rounding` pushes the drift onto the first participant.
*   **Rationale:** "Money is integer VND throughout — no floats anywhere in the ledger" is contradicted by the percentage split path: `_percentage_shares` (`courtpay_mcp/tools/_expense_shares.py:141`) computes `round(total_amount * pct / 100)`, i.e. true division producing a float plus Python's banker's rounding, before `_apply_percentage_rounding` pushes the drift onto the first participant.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/tools/_expense_shares.py:141` is `share = round(total_amount * pct / 100)` — the only float operation in the whole money path (`grep` for `round(`/`/ 100`/`float(` across `mcp/courtpay_mcp/` returns this single hit). The invariant "no floats anywhere in the ledger" is true and worth keeping, so the contract is left as-is and the code changes: replace the float division with exact rational arithmetic, which reproduces Python's round-half-to-even result bit-for-bit (the true quotient is always `n/100`, whose `.5` ties are exactly representable, so the float and the rational rounding agree) while removing the binary-float intermediate entirely. `_apply_percentage_rounding` then still absorbs the drift into the first participant, and the shares stay integers in VND.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/_expense_shares.py:141` (source; the contract `mcp/EGM.md:54` is deliberately left unchanged)
    *   Change: add the import at the top of the module
        ```python
        from fractions import Fraction
        ```
        and replace
        ```python
                share = round(total_amount * pct / 100)
        ```
        with
        ```python
                # Exact integer math: no float ever enters the money path.
                share = round(Fraction(total_amount * pct, 100))
        ```

### [Issue 169] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 58-58](mcp/EGM.md#L58-L58) (Global Invariants)
*   **Discrepancy Description:** "Expense balances change only when the expense is closed (or a payment is approved)" is too narrow: balances also change on `cancel_expense`, `reopen_expense` (`_expense_update.py:134`, `_expense_cancel.py:89`), `update_transfer` (`transfer_tools.py:344`) and `delete_transfer` (`transfer_tools.py:247`), each of which calls `services.balance.recalculate`.
*   **Rationale:** "Expense balances change only when the expense is closed (or a payment is approved)" is too narrow: balances also change on `cancel_expense`, `reopen_expense` (`_expense_update.py:134`, `_expense_cancel.py:89`), `update_transfer` (`transfer_tools.py:344`) and `delete_transfer` (`transfer_tools.py:247`), each of which calls `services.balance.recalculate`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** All four citations check out: `mcp/courtpay_mcp/tools/_expense_cancel.py:88-91` (`cancel_expense` → recalculate → commit), `mcp/courtpay_mcp/tools/_expense_update.py:132-141` (`reopen_expense` → recalculate → commit), `mcp/courtpay_mcp/tools/transfer_tools.py:344` (`update_transfer` → recalculate) and `mcp/courtpay_mcp/tools/transfer_tools.py:247` (`delete_transfer` → recalculate). The code is doing the right thing — balances are always *derived* and recomputed whenever a financial record changes — so the contract is the side that is wrong and its wording must be broadened. The load-bearing half of the original claim ("creating an expense leaves balances untouched") stays.
*   ***Proposed Edit:***
    *   Location: `mcp/EGM.md` → `## Global Invariants`
    *   Change: replace the bullet
        `- **Expense balances change only when the expense is closed** (or a payment is approved); creating an expense leaves balances untouched.`
      with
        `- **Creating an expense leaves balances untouched** — an `open` cash out has no ledger impact. Balances are *not* changed only on close/approve: `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` each call `services.balance.recalculate` for the affected members. The rule is "balances are derived and recomputed whenever a financial record is created, updated, cancelled or deleted", never incremented ad hoc.`

### [Issue 170] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 57-57](mcp/courtpay_mcp/EGM.md#L57-L57) (Invariants)
*   **Discrepancy Description:** "`ValueError` from a tool maps to HTTP 400 and any other exception maps to HTTP 500 with a generic message plus the detail" — tool-raised exceptions never reach the Starlette handlers installed in `main.py`; the MCP SDK converts them into `isError=True` results with HTTP 200 (see `tests/test_error_handling.py`, which documents the opposite contract). The 400/500 mapping only applies to errors raised outside tool dispatch.
*   **Rationale:** "`ValueError` from a tool maps to HTTP 400 and any other exception maps to HTTP 500 with a generic message plus the detail" — tool-raised exceptions never reach the Starlette handlers installed in `main.py`; the MCP SDK converts them into `isError=True` results with HTTP 200 (see `tests/test_error_handling.py`, which documents the opposite contract). The 400/500 mapping only applies to errors raised outside tool dispatch.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same verified evidence as Issue 2: `mcp/courtpay_mcp/main.py:78-85` installs the two handlers, but the MCP SDK intercepts tool-raised exceptions (`mcp/server/mcpserver/server.py:431-443`) and `mcp/tests/test_error_handling.py:84-88` asserts HTTP 200 + `isError`. The handlers are not dead code — they still cover exceptions raised outside tool dispatch (middleware, transport) — so the contract should describe both layers rather than delete the 400/500 mapping. The contract is what changes; the code is correct.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- **`ValueError` from a tool maps to HTTP 400** and any other exception maps to HTTP 500 with a generic message plus the detail.`
      with
        `- **A `ValueError` raised inside a tool never reaches the Starlette handlers**: the MCP SDK catches it and returns a JSON-RPC result with `isError=true` over HTTP 200 (asserted by `tests/test_error_handling.py`). The `value_error_handler`/`general_exception_handler` installed in `main.py` — HTTP 400 for a `ValueError`, HTTP 500 with a generic message plus the detail for anything else — apply only to exceptions raised outside tool dispatch (middleware, transport).`

### [Issue 171] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 69-69](mcp/courtpay_mcp/EGM.md#L69-L69) (Side Effects)
*   **Discrepancy Description:** "Logs warnings and exceptions for invalid API keys" — the invalid-API-key path in `ApiKeyMiddleware.dispatch` returns `JSONResponse(status_code=401, ...)` without calling `logger`; the middleware's `logger.warning`/`logger.exception` calls cover only JWT expiry/malformation, missing membership, invalid UUID format and membership-validation failure.
*   **Rationale:** "Logs warnings and exceptions for invalid API keys" — the invalid-API-key path in `ApiKeyMiddleware.dispatch` returns `JSONResponse(status_code=401, ...)` without calling `logger`; the middleware's `logger.warning`/`logger.exception` calls cover only JWT expiry/malformation, missing membership, invalid UUID format and membership-validation failure.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/middleware.py:44-45` returns `JSONResponse(status_code=401, ...)` on a missing/invalid `X-MCP-API-Key` without touching `logger`, while every other failure path in the same file does log (`middleware.py:132, 136, 139, 158, 162, 172, 186, 194`). The contract lists four logged failure classes and a fifth (invalid API key) that the code forgot — a logging omission in an authentication path, not an over-statement by the contract. Failed service authentication is exactly the event an operator needs to see, so the contract is right and the code is what changes.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/middleware.py:44-45` (source; the contract `mcp/courtpay_mcp/EGM.md:69` is deliberately left unchanged)
    *   Change: replace
        ```python
                # Validate service auth (API key)
                if not self._has_valid_api_key(request):
                    return JSONResponse(status_code=401, content={"error": "Unauthorized"})
        ```
        with
        ```python
                # Validate service auth (API key)
                if not self._has_valid_api_key(request):
                    logger.warning(
                        "Rejected request with a missing or invalid MCP API key: %s %s",
                        request.method,
                        request.url.path,
                    )
                    return JSONResponse(status_code=401, content={"error": "Unauthorized"})
        ```

### [Issue 172] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 40-41](mcp/courtpay_mcp/EGM.md#L40-L41) (Interface → Subdirectories)
*   **Discrepancy Description:** The `models`/`repositories` lines present `Tenant`, `User`, `Transfer`, `Event`, `Notification`, `RecurringCashOut`, `SettlementBatch`, `CashOutLineItem`, `CashOutLineSplit`, `EventVote`, `ActivityLog`, `BankConfig`, `NotificationRepo`, `RecurringRepo` and `EventRepo` as the interface of those packages, but none of them is importable from the package root: `models/__init__.py` exports only `Base`/`BaseMixin` (`__all__ = ["Base", "BaseMixin"]`) and `repositories/__init__.py` exports only `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo`, `TransferRepo`, even though its own docstring says "exports all repositories".
*   **Rationale:** The `models`/`repositories` lines present `Tenant`, `User`, `Transfer`, `Event`, `Notification`, `RecurringCashOut`, `SettlementBatch`, `CashOutLineItem`, `CashOutLineSplit`, `EventVote`, `ActivityLog`, `BankConfig`, `NotificationRepo`, `RecurringRepo` and `EventRepo` as the interface of those packages, but none of them is importable from the package root: `models/__init__.py` exports only `Base`/`BaseMixin` (`__all__ = ["Base", "BaseMixin"]`) and `repositories/__init__.py` exports only `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo`, `TransferRepo`, even though its own docstring says "exports all repositories".
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The finding's blanket claim "none of them is importable from the package root" is inaccurate: `Base` and `BaseMixin` *are* root-importable (`mcp/courtpay_mcp/models/__init__.py:34`), as are `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo` and `TransferRepo` (`mcp/courtpay_mcp/repositories/__init__.py:3-6`). The surviving, real ambiguity is that the `## Interface` section reads like a list of package-root exports, while `models/EGM.md:11-13` already tells the reader to import model classes from their defining module — `models/__init__.py:3-10` gives the reason (re-exporting the model classes would make the package import its own submodules while they import back into it, i.e. an import cycle), so widening the models re-export is not an option. The fix is therefore to state the import path explicitly in the parent contract rather than to change the packages. Companion nit outside the contract: `mcp/courtpay_mcp/repositories/__init__.py:1` docstring "Repositories package - exports all repositories." is false — it exports four of the seven — and should be corrected to name the four (or the three remaining repositories should be added to the re-export).
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/EGM.md` → `## Interface` → `### Subdirectories`
    *   Change: replace the two bullets
        `- `models/` — [ORM models](./models/EGM.md) — `Base`, `BaseMixin`, `Tenant`, `User`, `TenantMember`, `CashOut`, `CashOutLineItem`, `CashOutLineSplit`, `CashOutNote`, `Transfer`, `SettlementBatch`, `Event`, `EventVote`, `Notification`, `RecurringCashOut`, `BankConfig`, `ActivityLog`.`
        `- `repositories/` — [tenant-scoped data access](./repositories/EGM.md) — `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo`, `TransferRepo`, `NotificationRepo`, `RecurringRepo`, `EventRepo`.`
      with
        `- `models/` — [ORM models](./models/EGM.md) — `Base` and `BaseMixin` are re-exported from the package root; the model classes (`Tenant`, `User`, `TenantMember`, `CashOut`, `CashOutLineItem`, `CashOutLineSplit`, `CashOutNote`, `Transfer`, `SettlementBatch`, `Event`, `EventVote`, `Notification`, `RecurringCashOut`, `BankConfig`, `ActivityLog`) live in their defining modules and are imported from there, not from the package root (see `models/__init__.py`).`
        `- `repositories/` — [tenant-scoped data access](./repositories/EGM.md) — `SQLAlchemyRepository`, `MemberRepo`, `CashOutRepo` and `TransferRepo` are re-exported from the package root; `NotificationRepo`, `RecurringRepo` and `EventRepo` live in their defining modules and are imported from there (see `repositories/__init__.py`).`

### [Issue 173] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 26-36](mcp/courtpay_mcp/models/EGM.md#L26-L36) (Interface)
*   **Discrepancy Description:** The per-model field lists are incomplete for the ledger-critical models. `CashOut` also has `tenant_id`, `created_by`, `paid_by`, `title`, `category`; `Transfer` also has `tenant_id`, `cash_out_id`, `from_member_id`, `to_member_id`, `description`, `created_by`, `verified_by`, `settled_by_webhook_id` (the `from_member_id`/`to_member_id` pair is what `services.balance.recalculate` aggregates over); `Event` also has `tenant_id`, `title`, `description`, `created_by_member_id`, `host_paid_by_member_id`; `Notification` also has `tenant_id`, `member_id`; `SettlementBatch` also has `tenant_id`, `created_by` and the `transfers` relationship; `RecurringCashOut` also has `tenant_id`, `created_by`, `paid_by`, `title`, `category`, `total_amount`, `discount_amount`; `CashOutLineItem` also has `cash_out_id`, `description`; `CashOutLineSplit` also has `cash_out_line_item_id`, `member_id`; `EventVote` also has `event_id`, `voter_member_id`, `voted_at`.
*   **Rationale:** The per-model field lists are incomplete for the ledger-critical models. `CashOut` also has `tenant_id`, `created_by`, `paid_by`, `title`, `category`; `Transfer` also has `tenant_id`, `cash_out_id`, `from_member_id`, `to_member_id`, `description`, `created_by`, `verified_by`, `settled_by_webhook_id` (the `from_member_id`/`to_member_id` pair is what `services.balance.recalculate` aggregates over); `Event` also has `tenant_id`, `title`, `description`, `created_by_member_id`, `host_paid_by_member_id`; `Notification` also has `tenant_id`, `member_id`; `SettlementBatch` also has `tenant_id`, `created_by` and the `transfers` relationship; `RecurringCashOut` also has `tenant_id`, `created_by`, `paid_by`, `title`, `category`, `total_amount`, `discount_amount`; `CashOutLineItem` also has `cash_out_id`, `description`; `CashOutLineSplit` also has `cash_out_line_item_id`, `member_id`; `EventVote` also has `event_id`, `voter_member_id`, `voted_at`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Every field listed in the finding was verified against the ORM: `mcp/courtpay_mcp/models/cash_out.py:16-25` (`CashOut`), `:32-38` (`CashOutLineItem`), `:45-50` (`CashOutLineSplit`), `models/transfer.py:13-29` (`Transfer`), `models/event.py:22-49` (`Event`) and `:55-66` (`EventVote`), `models/notification.py:15-21` (`Notification`), `models/settlement.py:25-35` (`SettlementBatch`, including the `transfers` relationship at `:35`), `models/recurring_cash_out.py:15-27` (`RecurringCashOut`). The contract's field lists are simply out of date — the source is the authority here, so the contract text is what changes. The omission is material: `Transfer.from_member_id`/`to_member_id` are exactly the columns `services.balance.recalculate` aggregates over, and `tenant_id` is the column every tenant-scoped query filters on, yet neither appears in the lists.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/models/EGM.md` → `## Interface`
    *   Change: replace the affected bullets with
        `- `CashOut` (`models/cash_out.py`) — table `cash_outs`; the shared expense root with `tenant_id` FK, `created_by` FK, `paid_by` FK, `title`, `category`, `total_amount`, `discount_amount`, `status`, `notes`, `closed_at`.`
        `- `CashOutLineItem` (`models/cash_out.py`) — table `cash_out_line_items`; invoice-style line with `cash_out_id` FK, `description`, `quantity`, `unit_price`, `discount_amount`, `amount`, `sort_order`.`
        `- `CashOutLineSplit` (`models/cash_out.py`) — table `cash_out_line_splits`; per-member allocation of a line item via `cash_out_line_item_id` FK, `member_id` FK and `share_amount`.`
        `- `Event` (`models/event.py`) — table `events`; RSVP/plan event with `tenant_id` FK, `title`, `description`, `start_time`, `end_time`, `location`, `created_by_member_id` FK, `host_paid_by_member_id` FK, `status`, `voting_closed_at`, `converted_at`, `cash_out_id` FK.`
        `- `EventVote` (`models/event.py`) — table `event_votes`; one row per voter with `event_id` FK, `voter_member_id` FK, `voter_kind`, `voter_name_snapshot`, optional `voter_user_id`, `voted_at`.`
        `- `Notification` (`models/notification.py`) — table `notifications`; `tenant_id` FK, `member_id` FK, `type`, `title`, `message`, JSON `notif_metadata`, `is_read`.`
        `- `RecurringCashOut` (`models/recurring_cash_out.py`) — table `recurring_cash_outs`; template with `tenant_id` FK, `created_by` FK, `paid_by` FK, `title`, `category`, `total_amount`, `discount_amount`, JSON `line_items`, `cron_pattern`, `next_run`, `is_active`.`
        `- `SettlementBatch` (`models/settlement.py`) — table `settlement_batches`; `tenant_id` FK, `from_member_id` FK, `to_member_id` FK, `total_amount`, `transfer_count`, `status`, optional `bank_config_id`, `paid_at`, `created_by` FK, plus the `transfers` relationship.`
        `- `Transfer` (`models/transfer.py`) — table `transfers`; money movement with `tenant_id` FK, optional `cash_out_id` FK, `from_member_id` FK (nullable — a top-up has no sender), `to_member_id` FK, `amount`, `paid_amount`, `description`, `created_by` FK, `status`, `settlement_method`, `source`, `completed_at`, optional `verified_by` FK, optional `settled_by_webhook_id`, optional `split_id`.`

### [Issue 174] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 43-43](mcp/courtpay_mcp/models/EGM.md#L43-L43) (Invariants)
*   **Discrepancy Description:** "`CashOut.status` moves `open` → `closed`" — the code also uses `cancelled` (`_expense_cancel.py:89` sets it, `_expense_update.py:125` reopens from it), and `Transfer.status` moves `pending` → `progressing` → `completed` / `rejected` — but `cancelled` is written by `_expense_update.py:248` and `_settlement_batches.py:163` and is an accepted target of `update_transfer` (`transfer_tools.py:404`), while `partially_paid` is treated as live debt by the settlement paths. Neither status is in the documented state machines.
*   **Rationale:** "`CashOut.status` moves `open` → `closed`" — the code also uses `cancelled` (`_expense_cancel.py:89` sets it, `_expense_update.py:125` reopens from it), and `Transfer.status` moves `pending` → `progressing` → `completed` / `rejected` — but `cancelled` is written by `_expense_update.py:248` and `_settlement_batches.py:163` and is an accepted target of `update_transfer` (`transfer_tools.py:404`), while `partially_paid` is treated as live debt by the settlement paths. Neither status is in the documented state machines.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/tools/_expense_cancel.py:89` sets `cash_out.status = "cancelled"`, `mcp/courtpay_mcp/tools/_expense_update.py:125-128` accepts `("closed", "cancelled")` and writes back `"open"`, `mcp/courtpay_mcp/tools/_expense_update.py:248` writes `status="cancelled"` on the pending settlement transfers, `mcp/courtpay_mcp/tools/_settlement_batches.py:163` sets `existing.status = "cancelled"` on a stale batch, and `mcp/courtpay_mcp/tools/transfer_tools.py:404` accepts `"cancelled"` as a target status of `update_transfer`. `partially_paid` is a first-class status across the settlement paths (`tools/_settlement_debts.py:61`, `tools/_settlement_transfers.py:27`, `tools/settlement_tools.py:62`, `tools/payment_tools.py:39`) and is also what the backend writes (`backend/courtpay/services/settlements/fifo.py:59`). The code is the authority; the contract's state machines are incomplete and must be corrected. The backend's own model comment agrees (`backend/courtpay/models/cash_out.py:31` — `# open, closed, cancelled`).
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/models/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- `CashOut.status` moves `open` → `closed`; `Transfer.status` moves `pending` → `progressing` → `completed` / `rejected`.`
      with
        `- `CashOut.status` moves `open` → `closed`; a closed cash out can also move to `cancelled` (`cancel_expense`) or back to `open` (`reopen_expense`). `Transfer.status` moves `pending` → `progressing` → `completed` / `rejected`, and `cancelled` is written when a pending settlement transfer is withdrawn (`_expense_update.py`) or a stale settlement batch is replaced (`_settlement_batches.py`). `partially_paid` is a live status: it marks a transfer whose `paid_amount` is below its `amount`, and the settlement paths treat it as outstanding debt of `amount - paid_amount`.`

### [Issue 175] [`codebase-details`] - Severity: Low
*   **Affected Scope:** [Lines 41-41](mcp/courtpay_mcp/models/EGM.md#L41-L41) (Invariants)
*   **Discrepancy Description:** "All monetary values are integers in VND — no floats, no rounding" is false for the share computation that produces these integer columns: `_expense_shares.py:141` uses float division and `round()` (banker's rounding), and `_apply_percentage_rounding` then rewrites the first participant's share to absorb the drift.
*   **Rationale:** "All monetary values are integers in VND — no floats, no rounding" is false for the share computation that produces these integer columns: `_expense_shares.py:141` uses float division and `round()` (banker's rounding), and `_apply_percentage_rounding` then rewrites the first participant's share to absorb the drift.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The drift is right that a float enters the share computation, but it mis-scopes the invariant: this contract is the *models* package, and every monetary column in it is declared `Integer` (`models/cash_out.py:21-22`, `models/transfer.py:17-18`, `models/settlement.py:28`, `models/recurring_cash_out.py:20-21`) — no float column exists. The single float in the money path lives in the tools layer (`_expense_shares.py:141`), so the contract is right as written and the code is what changes: the same one-line replacement as Issue 3 (exact rational arithmetic instead of float division) makes the computation float-free, after which "no floats" holds for the whole path, not just for the columns. The contract is left unchanged.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/_expense_shares.py:141` (source; the contract `mcp/courtpay_mcp/models/EGM.md:41` is deliberately left unchanged — same change as Issue 3)
    *   Change: add the import at the top of the module
        ```python
        from fractions import Fraction
        ```
        and replace
        ```python
                share = round(total_amount * pct / 100)
        ```
        with
        ```python
                # Exact integer math: no float ever enters the money path.
                share = round(Fraction(total_amount * pct, 100))
        ```

### [Issue 176] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 23-23](mcp/courtpay_mcp/repositories/EGM.md#L23-L23) (Invariants)
*   **Discrepancy Description:** "Every repository method that reads tenant-owned rows takes the `tenant_id` as an explicit filter — tenant scoping is never inferred from the caller" is contradicted by the repository code the same contract documents: `EventRepo.get(event_id)` and `EventRepo.list_voters(event_id)` take no tenant filter, `NotificationRepo.mark_read(notification_id, member_id)` filters on member only, and the inherited `SQLAlchemyRepository.get_by_id(id)` (used as `MemberRepo.get_by_id` throughout the tools) has no tenant column. Tenant scoping for by-id lookups is actually enforced in the tool layer (`event_tools._load_tenant_event`, `member_tools._resolve_member_or_raise`), not by the repository.
*   **Rationale:** "Every repository method that reads tenant-owned rows takes the `tenant_id` as an explicit filter — tenant scoping is never inferred from the caller" is contradicted by the repository code the same contract documents: `EventRepo.get(event_id)` and `EventRepo.list_voters(event_id)` take no tenant filter, `NotificationRepo.mark_read(notification_id, member_id)` filters on member only, and the inherited `SQLAlchemyRepository.get_by_id(id)` (used as `MemberRepo.get_by_id` throughout the tools) has no tenant column. Tenant scoping for by-id lookups is actually enforced in the tool layer (`event_tools._load_tenant_event`, `member_tools._resolve_member_or_raise`), not by the repository.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/repositories/event_repo.py:20-21` (`get(event_id)` → `session.get(Event, event_id)`, no tenant predicate) and `:74-81` (`list_voters(event_id)`), `mcp/courtpay_mcp/repositories/notification_repo.py:39-52` (`mark_read(notification_id, member_id)` — member only), and `mcp/courtpay_mcp/repositories/base.py:18-20` (`SQLAlchemyRepository.get_by_id(id)` → `session.get(self.model, id)`), which `MemberRepo` inherits and the tools call all over. The tenant-scoped methods do take an explicit filter: `member_repo.py:15-23, 25-32`, `cash_out_repo.py` `list_by_tenant`, `transfer_repo.py` `list_by_tenant`, `notification_repo.py:9-30, 54-70`, `recurring_repo.py:49-58`, `event_repo.py:23-38`. Tenant scoping for the by-id lookups is enforced one layer up, in the tools (`mcp/courtpay_mcp/tools/event_tools.py:177` `_load_tenant_event`, `mcp/courtpay_mcp/tools/member_tools.py:171` `_resolve_member_or_raise`). This is a materially false statement about a security rule (tenant isolation), so it must be fixed; the fix is in the contract because the contract's own `## Interface` section already documents the signatures truthfully (`repositories/EGM.md:19` lists `EventRepo.get(event_id)` and `list_voters(event_id)` with no tenant parameter) — it is the `## Invariants` blanket claim that over-reaches.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/repositories/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- Every repository method that reads tenant-owned rows takes the `tenant_id` as an explicit filter — tenant scoping is never inferred from the caller.`
      with
        `- The repository methods that read tenant-owned *collections* take the `tenant_id` as an explicit filter (`MemberRepo.get_by_tenant`, `MemberRepo.get_by_name`, `CashOutRepo.list_by_tenant`, `TransferRepo.list_by_tenant`, `NotificationRepo.list_by_member`, `NotificationRepo.mark_all_read`, `RecurringRepo.list_by_tenant`, `RecurringRepo.get_by_id_tenant`, `EventRepo.list_by_tenant`) — tenant scoping is never inferred from the caller. The *by-id* lookups do not carry a tenant predicate: `SQLAlchemyRepository.get_by_id(id)` (also `MemberRepo.get_by_id`), `EventRepo.get(event_id)`, `EventRepo.list_voters(event_id)` read by primary key, and `NotificationRepo.mark_read(notification_id, member_id)` reads by member (a member belongs to exactly one tenant). For those, tenant scoping is enforced in the tool layer *before* the repository call — `event_tools._load_tenant_event`, `member_tools._resolve_member_or_raise` — and never inferred from the repository alone.`

### [Issue 177] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 15-15](mcp/courtpay_mcp/repositories/EGM.md#L15-L15) (Interface)
*   **Discrepancy Description:** `CashOutRepo.update_payer(cash_out_id, new_payer_id, tenant_id=None)` and `close_and_update_balances(cash_out_id, tenant_id=None)` accept `tenant_id` as an optional argument with a `None` default, so the "explicit tenant filter" is not always present on the row read itself; the `None` value is only caught afterwards by the `cash_out.tenant_id != tenant_id` comparison.
*   **Rationale:** `CashOutRepo.update_payer(cash_out_id, new_payer_id, tenant_id=None)` and `close_and_update_balances(cash_out_id, tenant_id=None)` accept `tenant_id` as an optional argument with a `None` default, so the "explicit tenant filter" is not always present on the row read itself; the `None` value is only caught afterwards by the `cash_out.tenant_id != tenant_id` comparison.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/repositories/cash_out_repo.py:141-142` (`tenant_id: uuid.UUID | None = None`), `:157-159` (the `SELECT` is filtered on `CashOut.id` only) with the tenant compared afterwards at `:165-166`; and `:248-249` with the same pattern in `_load_closable_cash_out` (`:186-196`). The contract's `## Interface` line already documents `tenant_id=None`, so the contract matches the code — the defect is that the code allows a tenant-less call at all, which is exactly what the repositories contract's tenant-scoping invariant forbids. Both callers already pass the tenant explicitly (`tools/_expense_update.py:83`, `tools/_expense_close.py:77`), so making the parameter required and scoping the `SELECT` by tenant is safe. The contract's Interface line is updated in the same change so it does not go stale.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/repositories/cash_out_repo.py:141-142, 157-166, 186-196, 248-249` (source) and `mcp/courtpay_mcp/repositories/EGM.md:15` (the Interface line, updated in the same change so the documented signature does not go stale)
    *   Change: in `cash_out_repo.py`
        - `update_payer`: change the signature to
          ```python
              async def update_payer(
                  self, cash_out_id: uuid.UUID, new_payer_id: uuid.UUID, tenant_id: uuid.UUID
              ) -> CashOut:
          ```
          and replace the row read
          ```python
              stmt = select(CashOut).where(CashOut.id == cash_out_id)
              result = await self.session.execute(stmt)
              cash_out = result.scalar_one_or_none()

              if not cash_out:
                  raise ValueError(f"Cash out {cash_out_id} not found")

              # Verify tenant_id matches
              if cash_out.tenant_id != tenant_id:
                  raise ValueError("Expense not found or access denied.")
          ```
          with
          ```python
              stmt = select(CashOut).where(
                  CashOut.id == cash_out_id, CashOut.tenant_id == tenant_id
              )
              result = await self.session.execute(stmt)
              cash_out = result.scalar_one_or_none()

              if not cash_out:
                  raise ValueError(f"Cash out {cash_out_id} not found")
          ```
        - `_load_closable_cash_out` (used by `close_and_update_balances`): change the signature to `tenant_id: uuid.UUID` (no `| None`, no default) and apply the same scoped `SELECT` as above, dropping the now-redundant `if cash_out.tenant_id != tenant_id` comparison; change `close_and_update_balances` to `async def close_and_update_balances(self, cash_out_id: uuid.UUID, tenant_id: uuid.UUID) -> CashOut:`
        - in `mcp/courtpay_mcp/repositories/EGM.md:15`, replace
          `- `CashOutRepo` (`cash_out_repo.py`) — `list_by_tenant(tenant_id, status=None, category=None, title_search=None, paid_by=None)`, `create_with_line_items(...)`, `update_payer(cash_out_id, new_payer_id, tenant_id=None)`, `close_and_update_balances(cash_out_id, tenant_id=None)`.`
          with
          `- `CashOutRepo` (`cash_out_repo.py`) — `list_by_tenant(tenant_id, status=None, category=None, title_search=None, paid_by=None)`, `create_with_line_items(...)`, `update_payer(cash_out_id, new_payer_id, tenant_id)`, `close_and_update_balances(cash_out_id, tenant_id)`. Both take a required `tenant_id` and scope the row read by it.`

### [Issue 178] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 18-18](mcp/courtpay_mcp/schemas/EGM.md#L18-L18) (Invariants)
*   **Discrepancy Description:** "`EventCreate.title` must be between 1 and 200 characters — an empty or oversized title is rejected by the schema, not by the tool" — the tool rejects it first and never lets the schema see it: `event_tools.create_event` raises `ValueError("title must be 1-200 characters.")` from its own `len(title.strip()) == 0 or len(title) > 200` check before constructing `EventCreate`. The tool's check is also stricter than the schema's `min_length=1` (a whitespace-only title passes Pydantic but is rejected by the tool).
*   **Rationale:** "`EventCreate.title` must be between 1 and 200 characters — an empty or oversized title is rejected by the schema, not by the tool" — the tool rejects it first and never lets the schema see it: `event_tools.create_event` raises `ValueError("title must be 1-200 characters.")` from its own `len(title.strip()) == 0 or len(title) > 200` check before constructing `EventCreate`. The tool's check is also stricter than the schema's `min_length=1` (a whitespace-only title passes Pydantic but is rejected by the tool).
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/tools/event_tools.py:73-74` raises `ValueError("title must be 1-200 characters.")` from `if len(title.strip()) == 0 or len(title) > 200:` *before* `EventCreate(...)` is constructed at `:76-82`; the schema's own constraint is `title: str = Field(min_length=1, max_length=200)` (`mcp/courtpay_mcp/schemas/event.py:17`), which does accept a whitespace-only title. The rule itself (1–200 chars) is stated correctly by the contract — only the clause "rejected by the schema, not by the tool" is false. The tool's stricter guard is deliberate and worth keeping (it rejects a blank title that Pydantic would accept), so the contract is what changes.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/schemas/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- `EventCreate.title` must be between 1 and 200 characters — an empty or oversized title is rejected by the schema, not by the tool.`
      with
        `- `EventCreate.title` must be between 1 and 200 characters. The tool layer enforces the rule first, and more strictly: `event_tools.create_event` raises `ValueError("title must be 1-200 characters.")` for a blank or whitespace-only title and for a title longer than 200 characters before it ever constructs an `EventCreate`, so the schema's `min_length=1`/`max_length=200` is the second line of defence rather than the first.`

### [Issue 179] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 21-21](mcp/courtpay_mcp/schemas/EGM.md#L21-L21) (Invariants)
*   **Discrepancy Description:** "`EventSplitType` is the single source of truth for the split strategies the event domain accepts" — the same set is duplicated as a literal in `event_tools._validate_event_convert_arguments` (`allowed_splits = {"equal", "custom", "percentage", "host_pays_all"}`), so the Literal is not the only definition and can drift from it.
*   **Rationale:** "`EventSplitType` is the single source of truth for the split strategies the event domain accepts" — the same set is duplicated as a literal in `event_tools._validate_event_convert_arguments` (`allowed_splits = {"equal", "custom", "percentage", "host_pays_all"}`), so the Literal is not the only definition and can drift from it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/schemas/event.py:22` defines `EventSplitType = Literal["equal", "custom", "percentage", "host_pays_all"]`, and `mcp/courtpay_mcp/tools/event_tools.py:287` re-declares the same set as `allowed_splits = {"equal", "custom", "percentage", "host_pays_all"}`. The "single source of truth" invariant is a good one and worth keeping, so the contract is left as-is and the duplicated literal in the code is what changes: `event_tools.py` already imports from `courtpay_mcp.schemas.event` (`:14`), so deriving the set from the Literal is a one-line change that removes the drift risk entirely.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/event_tools.py:287` (source; the contract `mcp/courtpay_mcp/schemas/EGM.md:21` is deliberately left unchanged)
    *   Change: add `get_args` to the typing import at the top of the module
        ```python
        from typing import get_args
        ```
        extend the existing schema import at `event_tools.py:14` to
        ```python
        from courtpay_mcp.schemas.event import EventConvertRequest, EventCreate, EventSplitType
        ```
        and replace
        ```python
            allowed_splits = {"equal", "custom", "percentage", "host_pays_all"}
        ```
        with
        ```python
            # Single source of truth: the EventSplitType Literal.
            allowed_splits = set(get_args(EventSplitType))
        ```

### [Issue 180] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 14-18](mcp/courtpay_mcp/services/EGM.md#L14-L18) (Interface) and [Lines 25-25](mcp/courtpay_mcp/services/EGM.md#L25-L25) (Invariants)
*   **Discrepancy Description:** The balance formula and the "only `pending` and `progressing` count" invariant omit a fourth status that the rest of the system treats as outstanding debt: `partially_paid` transfers are counted as debt by `_settlement_debts.py` and `settlement_tools.get_simplified_debts` (summed as `amount - paid_amount`) but are excluded from `recalculate` entirely, so a partially-paid transfer shows up as unsettled debt in the settlement views while contributing nothing to `TenantMember.balance`. The contract documents neither the exclusion nor the asymmetry.
*   **Rationale:** The balance formula and the "only `pending` and `progressing` count" invariant omit a fourth status that the rest of the system treats as outstanding debt: `partially_paid` transfers are counted as debt by `_settlement_debts.py` and `settlement_tools.get_simplified_debts` (summed as `amount - paid_amount`) but are excluded from `recalculate` entirely, so a partially-paid transfer shows up as unsettled debt in the settlement views while contributing nothing to `TenantMember.balance`. The contract documents neither the exclusion nor the asymmetry.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/services/balance.py:33-48` sums `Transfer.amount` for `status.in_(["pending", "progressing"])` only, while `mcp/courtpay_mcp/tools/_settlement_debts.py:55-64` and `mcp/courtpay_mcp/tools/settlement_tools.py:56-62` sum `Transfer.amount - Transfer.paid_amount` for `["pending", "progressing", "partially_paid"]`. The decisive evidence is that the MCP `recalculate` is a stale copy of the backend's reference implementation: `backend/courtpay/services/members/balance.py:36-55` already sums `Transfer.amount - Transfer.paid_amount` over `["pending", "progressing", "partially_paid"]` for both the received and the sent side. The contract states the right *intent* (a balance must reflect outstanding debt) but its formula/invariant text is the stale pre-`partially_paid` version, so **both** the code and that text are corrected here: the code is the primary fix, and the contract's formula and invariant are updated in the same change so they no longer describe the bug.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/services/balance.py:33-48` (primary — the code is what changes) and `mcp/courtpay_mcp/services/EGM.md` → `## Interface` (formula block) + `## Invariants` (the status bullet), which document the buggy behaviour and must be corrected alongside
    *   Change: in `balance.py`, replace the two settlement aggregates with
        ```python
            # Pending/progressing/partially_paid settlements received (from_member_id IS NOT NULL)
            received_stmt = select(
                func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
            ).where(
                Transfer.to_member_id == member_id,
                Transfer.from_member_id.isnot(None),
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
        ```
        and
        ```python
            # Pending/progressing/partially_paid settlements sent
            sent_stmt = select(
                func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
            ).where(
                Transfer.from_member_id == member_id,
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
        ```
        (and update the `recalculate` docstring's formula comment at `:10-16` to match). In `mcp/courtpay_mcp/services/EGM.md`, replace the formula block
        ```text
        balance = SUM(completed topups to member)
                + SUM(pending/progressing settlements received by member)
                - SUM(pending/progressing settlements sent by member)
        ```
        with
        ```text
        balance = SUM(completed topups to member)
                + SUM(remaining amount of pending/progressing/partially_paid settlements received by member)
                - SUM(remaining amount of pending/progressing/partially_paid settlements sent by member)
        ```
        and replace the invariant
        `- Only `pending` and `progressing` settlement transfers count toward an unsettled balance; `completed`, `rejected`, and `cancelled` transfers do not.`
        with
        `- Only `pending`, `progressing` and `partially_paid` settlement transfers count toward an unsettled balance, and a `partially_paid` transfer contributes only its remaining amount (`amount - paid_amount`), the same amount the settlement views report; `completed`, `rejected`, and `cancelled` transfers do not.`

### [Issue 181] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 61-61](mcp/courtpay_mcp/tools/EGM.md#L61-L61) (Invariants)
*   **Discrepancy Description:** "Every tool returns the same envelope: `{"success": bool, "message": str, "data": dict | None}`" — `validate_cash_out` returns `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` (`_expense_create.py:89`), so one of the 56 tools does not use the envelope at all.
*   **Rationale:** "Every tool returns the same envelope: `{"success": bool, "message": str, "data": dict | None}`" — `validate_cash_out` returns `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` (`_expense_create.py:89`), so one of the 56 tools does not use the envelope at all.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/tools/_expense_create.py:89-96` returns the flat report; `mcp/courtpay_mcp/tools/_register_expense.py:196` is the registered tool and its docstring at `:227-238` documents exactly that flat shape. Same reasoning as Issue 1: the model-facing contract (the register docstring) and the code agree, so the invariant in the contract needs a named exception rather than the code needing to change. The envelope cannot carry the report without either losing the errors/normalized draft on a failed validation or emitting a contradictory `success: true` next to `data.ok: false`.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- **Every tool returns the same envelope**: `{"success": bool, "message": str, "data": dict | None}`. `message` is human-readable for the LLM, `data` is machine-parseable for action chaining.`
      with
        `- **Every tool returns the same envelope**: `{"success": bool, "message": str, "data": dict | None}`. `message` is human-readable for the LLM, `data` is machine-parseable for action chaining. The single exception is `validate_cash_out`, the dry-run validator, which returns a flat validation report — `{"ok", "missing_members", "computed_total", "errors", "warnings", "normalized_draft"}` — because the verdict, the errors and the normalized draft are all consumed directly by the model's next step (see `_register_expense.py`, "Returns" and "Next steps").`

### [Issue 182] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 69-69](mcp/courtpay_mcp/tools/EGM.md#L69-L69) (Invariants)
*   **Discrepancy Description:** "A `ValueError` raised by a tool becomes a 400 response via the exception handler installed in `main.py`; other exceptions become 500" — tool exceptions are caught by the MCP SDK and returned as `isError=True` results with HTTP 200 (`mcp/server/mcpserver/server.py:431`); `tests/test_error_handling.py` asserts exactly that ("tool execution errors return HTTP 200 OK (not 400)"). The Starlette handlers in `main.py` are never reached by a tool-raised `ValueError`.
*   **Rationale:** "A `ValueError` raised by a tool becomes a 400 response via the exception handler installed in `main.py`; other exceptions become 500" — tool exceptions are caught by the MCP SDK and returned as `isError=True` results with HTTP 200 (`mcp/server/mcpserver/server.py:431`); `tests/test_error_handling.py` asserts exactly that ("tool execution errors return HTTP 200 OK (not 400)"). The Starlette handlers in `main.py` are never reached by a tool-raised `ValueError`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Same verified evidence as Issues 2 and 5: the MCP SDK catches tool-raised exceptions (`mcp/server/mcpserver/server.py:431-443`) and `mcp/tests/test_error_handling.py:84-88` asserts "tool execution errors return HTTP 200 OK (not 400)". The 400/500 handlers exist at `mcp/courtpay_mcp/main.py:78-85` and still apply outside tool dispatch, so the contract must describe both layers. The contract is wrong; the code is right.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- **A `ValueError` raised by a tool becomes a 400 response** via the exception handler installed in `main.py`; other exceptions become 500.`
      with
        `- **A `ValueError` raised by a tool does not become a 400 response**: the MCP SDK catches the exception and returns a JSON-RPC result with `isError=true` over HTTP 200 (`tests/test_error_handling.py` asserts "tool execution errors return HTTP 200 OK (not 400)"). The exception handlers installed in `main.py` — 400 for a `ValueError`, 500 for anything else — only apply to exceptions raised outside tool dispatch.`

### [Issue 183] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 66-66](mcp/courtpay_mcp/tools/EGM.md#L66-L66) (Invariants)
*   **Discrepancy Description:** "`custom` splits must sum to `total_amount`" is not enforced on the write path. The sum check lives only in the dry-run validator (`_expense_validation._validate_custom_split_total` / `_validate_split_config`, used by `validate_cash_out`), while `create_expense` and `create_multi_line_expense` call `calculate_shares` → `_custom_shares` (`_expense_shares.py:104-110`), which takes the amounts verbatim. Verified live: `create_expense` with `total_amount=100000` and `custom_splits={"A": 1000, "B": 2000}` succeeds and persists splits that do not sum to the cash-out total. (`percentage` *is* enforced on the write path, via `_percentage_shares`.)
*   **Rationale:** "`custom` splits must sum to `total_amount`" is not enforced on the write path. The sum check lives only in the dry-run validator (`_expense_validation._validate_custom_split_total` / `_validate_split_config`, used by `validate_cash_out`), while `create_expense` and `create_multi_line_expense` call `calculate_shares` → `_custom_shares` (`_expense_shares.py:104-110`), which takes the amounts verbatim. Verified live: `create_expense` with `total_amount=100000` and `custom_splits={"A": 1000, "B": 2000}` succeeds and persists splits that do not sum to the cash-out total. (`percentage` *is* enforced on the write path, via `_percentage_shares`.)
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: the sum check exists only in `mcp/courtpay_mcp/tools/_expense_validation.py:128-140` (`_validate_custom_split_total`), reached only through `_validate_split_config` (`:153-179`) on the dry-run path; the write path goes `create_expense` (`_expense_create.py:171-177`) and `create_multi_line_expense` (`_expense_members.py:81-86`) into `calculate_shares` (`_expense_shares.py:149-168`) → `_custom_shares` (`:103-110`), which is `return {pid: custom_splits.get(pid, 0) for pid in participant_ids}` — no sum check. `percentage` *is* checked on the write path (`_percentage_shares`, `:134-137`), so `custom` is the odd one out. The contract states the correct intent ("Split math is validated before persistence") and must not be weakened to bless the hole, so the **code** changes: the check is added to `calculate_shares`, which is the single entry point every write path uses (`_expense_create.py:171`, `_expense_members.py:81`, `recurring_tools.py:318`), so it covers `create_expense`, `create_multi_line_expense` and the recurring template alike. The contract is left as-is.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/_expense_shares.py:167-168` (source; the contract `mcp/courtpay_mcp/tools/EGM.md:66` is deliberately left unchanged)
    *   Change: in `calculate_shares`, replace
        ```python
            if split_type == "custom":
                return _custom_shares(participant_ids, custom_splits)
        ```
        with
        ```python
            if split_type == "custom":
                shares = _custom_shares(participant_ids, custom_splits)
                # The custom split must account for the whole total, exactly as
                # the dry-run validator requires (_validate_custom_split_total).
                total_split = sum(shares.values())
                if total_split != total_amount:
                    raise ValueError(
                        f"Custom split must sum to {total_amount:,} VND; got {total_split:,} VND."
                    )
                return shares
        ```

### [Issue 184] [`codebase-details`] - Severity: High
*   **Affected Scope:** [Lines 70-70](mcp/courtpay_mcp/tools/EGM.md#L70-L70) (Invariants) and [Lines 82-82](mcp/courtpay_mcp/tools/EGM.md#L82-L82) (Side Effects)
*   **Discrepancy Description:** The "Payment state machine" invariant does not hold in practice because the payment implementation never commits: `request_payment_review`, `approve_payment_review` and `reject_payment_review` (`payment_tools.py:267`, `:315`, `:363`) only `await db.flush()`, and `payment_tools.py` contains zero `db.commit()` calls — which also contradicts the Side-Effects claim "implementations own the transaction and call `db.commit()` at the end of a successful mutation". Since the production session factory (`server._default_session_factory`) closes the session on exit, the flushed status change and the `recalculate` balance write are rolled back. Verified live: after `request_payment_review` returned `success: True`, a fresh session still read `status = 'pending'`.
*   **Rationale:** The "Payment state machine" invariant does not hold in practice because the payment implementation never commits: `request_payment_review`, `approve_payment_review` and `reject_payment_review` (`payment_tools.py:267`, `:315`, `:363`) only `await db.flush()`, and `payment_tools.py` contains zero `db.commit()` calls — which also contradicts the Side-Effects claim "implementations own the transaction and call `db.commit()` at the end of a successful mutation". Since the production session factory (`server._default_session_factory`) closes the session on exit, the flushed status change and the `recalculate` balance write are rolled back. Verified live: after `request_payment_review` returned `success: True`, a fresh session still read `status = 'pending'`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/tools/payment_tools.py` contains **zero** `db.commit()` calls (the only `await db.flush()` calls are at `:268`, `:315` and `:363`), while every other mutating tool module in the same package commits (`transfer_tools.py:121, 249, 346`; `event_tools.py:92, 232, 272, 452, 532`; `member_tools.py:65, 98, 132`; `notification_tools.py:60, 79`; `_expense_close.py:78`; `_expense_cancel.py:96, 170`; `_expense_create.py:199, 319`; `_expense_update.py:84, 141`; `settlement_tools.py:135, 180, 217, 319`; `recurring_tools.py`; `note_tools.py:95, 118`). The production session factory `mcp/courtpay_mcp/server.py:22-26` closes the session on exit without committing, so a flushed-but-uncommitted payment approval is rolled back — the tool reports `success: True` while the ledger is unchanged. The contract states the correct intent (both the "Payment state machine" invariant and the Side-Effects rule "implementations own the transaction and call `db.commit()`"), so the **code** changes and the contract is left as-is.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/payment_tools.py:268, 315, 363` (source; the contract `mcp/courtpay_mcp/tools/EGM.md:70` and `:82` are deliberately left unchanged)
    *   Change: in `request_payment_review`, replace
        ```python
            transfer.status = "progressing"
            await db.flush()
        ```
        with
        ```python
            transfer.status = "progressing"
            await db.flush()
            await db.commit()
        ```
        in `approve_payment_review`, replace
        ```python
            transfer.status = "completed"
            transfer.paid_amount = transfer.amount
            transfer.completed_at = datetime.now(timezone.utc)
            await db.flush()

            # Recalculate balances for both members
            await _recalculate_transfer_balances(db, transfer)
        ```
        with
        ```python
            transfer.status = "completed"
            transfer.paid_amount = transfer.amount
            transfer.completed_at = datetime.now(timezone.utc)
            await db.flush()

            # Recalculate balances for both members
            await _recalculate_transfer_balances(db, transfer)

            await db.commit()
        ```
        and in `reject_payment_review`, replace
        ```python
            transfer.status = "rejected"
            await db.flush()
        ```
        with
        ```python
            transfer.status = "rejected"
            await db.flush()
            await db.commit()
        ```

### [Issue 185] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 81-81](mcp/courtpay_mcp/tools/EGM.md#L81-L81) (Side Effects)
*   **Discrepancy Description:** The Side-Effects table list includes `activity_logs` among the tables that tool implementations "insert, update, and delete rows" in — no MCP code writes an `ActivityLog` row anywhere (`ActivityLog` is only read, by `activity_tools.get_activity_log`). `notifications` are likewise only updated (`is_read`); no notification is ever inserted by the MCP server.
*   **Rationale:** The Side-Effects table list includes `activity_logs` among the tables that tool implementations "insert, update, and delete rows" in — no MCP code writes an `ActivityLog` row anywhere (`ActivityLog` is only read, by `activity_tools.get_activity_log`). `notifications` are likewise only updated (`is_read`); no notification is ever inserted by the MCP server.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `ActivityLog` appears in the MCP code only as a read model — `mcp/courtpay_mcp/tools/activity_tools.py:8` imports it and `:26-31` selects from it; there is no `ActivityLog(...)` construction anywhere in the package, so no MCP tool writes an activity row (the activity trail is written by the backend REST API). `Notification` is likewise never constructed: `mcp/courtpay_mcp/tools/notification_tools.py:60` and `:79` only flip `is_read` / issue a bulk `UPDATE`. The contract's table list is therefore wrong in two places, and it is also missing two tables the tools do write (`cash_out_notes` — `tools/note_tools.py:89`; `settlement_batch_transfers` — `tools/_settlement_batches.py:241` and `tools/_settlement_transfers.py:98`). `bank_configs` is read-only here (`tools/_settlement_bank.py:54, 68-70`), so it is not added. The contract is what changes.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/EGM.md` → `## Side Effects`
    *   Change: replace the bullet
        `- **Database writes**: tool implementations insert, update, and delete rows across `cash_outs`, `cash_out_line_items`, `cash_out_line_splits`, `transfers`, `tenant_members`, `notifications`, `events`, `event_votes`, `recurring_cash_outs`, `settlement_batches`, `activity_logs`, and `tenants`.`
      with
        `- **Database writes**: tool implementations insert, update, and delete rows across `cash_outs`, `cash_out_line_items`, `cash_out_line_splits`, `cash_out_notes`, `transfers`, `tenant_members`, `events`, `event_votes`, `recurring_cash_outs`, `settlement_batches`, `settlement_batch_transfers`, and `tenants` (the `tenants.share_token` column). The MCP server only *updates* `notifications` (the `is_read` flag) and never inserts one, and it never writes an `activity_logs` row — `ActivityLog` is read-only here and the activity trail is written by the backend REST API.`

### [Issue 186] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 75-75](mcp/courtpay_mcp/tools/EGM.md#L75-L75) (Invariants)
*   **Discrepancy Description:** "`delete_transfer` and `delete_expense` are destructive: they reverse financial impact and recalculate the affected members' balances" — `delete_transfer` does recalculate (`transfer_tools.py:247`), but `delete_expense` (`_expense_cancel.py:139-170`) only deletes the cash-out, line items and splits and commits; it performs no balance recalculation.
*   **Rationale:** "`delete_transfer` and `delete_expense` are destructive: they reverse financial impact and recalculate the affected members' balances" — `delete_transfer` does recalculate (`transfer_tools.py:247`), but `delete_expense` (`_expense_cancel.py:139-170`) only deletes the cash-out, line items and splits and commits; it performs no balance recalculation.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/tools/transfer_tools.py:241-249` deletes the transfer, recalculates both members and commits, while `mcp/courtpay_mcp/tools/_expense_cancel.py:168-170` deletes the rows and commits with no recalculation. The contract states the correct intent — a destructive tool must reverse the financial impact and recompute the affected balances — so the contract must not be weakened to bless the gap; the **code** changes. The helpers are already imported in `_expense_cancel.py:14` (`from courtpay_mcp.tools._expense_members import _collect_affected_member_ids, _recalculate_member_balances`), and `cancel_expense` uses exactly this pair at `:88-91`, so the fix mirrors the sibling path. The affected members have to be collected *before* the rows (and any linked transfers) are deleted, because `_collect_affected_member_ids` queries the transfers of the cash out.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/_expense_cancel.py:168-170` (source; the contract `mcp/courtpay_mcp/tools/EGM.md:75` is deliberately left unchanged)
    *   Change: in `delete_expense`, replace
        ```python
            # Delete splits -> line items -> cash out (cascade)
            await _delete_expense_rows(db, cash_out_uuid)

            await db.commit()
        ```
        with
        ```python
            # Collect the affected members before the rows (and their transfers) are gone
            affected_ids = await _collect_affected_member_ids(db, cash_out, cash_out_uuid)

            # Delete splits -> line items -> cash out (cascade)
            await _delete_expense_rows(db, cash_out_uuid)

            # Recalculate the balance of every affected member
            await _recalculate_member_balances(db, affected_ids)

            await db.commit()
        ```

### [Issue 187] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 65-65](mcp/courtpay_mcp/tools/EGM.md#L65-L65) (Invariants)
*   **Discrepancy Description:** "Balances change only on close/approve, never on create" — `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` all call `services.balance.recalculate`, so balances change outside close/approve as well.
*   **Rationale:** "Balances change only on close/approve, never on create" — `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` all call `services.balance.recalculate`, so balances change outside close/approve as well.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** All four citations check out: `mcp/courtpay_mcp/tools/_expense_cancel.py:88-91` (`cancel_expense`), `mcp/courtpay_mcp/tools/_expense_update.py:132-141` (`reopen_expense`), `mcp/courtpay_mcp/tools/transfer_tools.py:344` (`update_transfer`) and `mcp/courtpay_mcp/tools/transfer_tools.py:247` (`delete_transfer`) each call `services.balance.recalculate`. The code behaves correctly — the balances are always derived and recomputed — so the contract's wording is what is wrong and must be broadened. The "never on create" half is correct and is preserved.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/tools/EGM.md` → `## Invariants`
    *   Change: replace the bullet
        `- **Balances change only on close/approve, never on create.** `create_expense` and `create_multi_line_expense` produce an `open` cash out with no balance impact; `close_expense` creates the pending settlement transfers.`
      with
        `- **Balances never change on create.** `create_expense` and `create_multi_line_expense` produce an `open` cash out with no balance impact; `close_expense` creates the pending settlement transfers. Balances *do* also change outside close/approve: `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` each call `services.balance.recalculate` for the affected members, and `approve_payment_review` recalculates both sides of the transfer.`

### [Issue 188] [`codebase-details`] - Severity: Medium
*   **Affected Scope:** [Lines 11-11](mcp/courtpay_mcp/utils/EGM.md#L11-L11) (Interface) and [Lines 16-16](mcp/courtpay_mcp/utils/EGM.md#L16-L16) (Invariants)
*   **Discrepancy Description:** "`parse_iso_datetime(value)` ... returns `None` for `None` or empty input" and the invariant "`None` and the empty string both map to `None` rather than raising" are false. `datetime_utils.parse_iso_datetime` special-cases only `None`; for `""` the first `datetime.fromisoformat("")` raises `ValueError`, the `except` branch retries `datetime.fromisoformat("".replace("Z", "+00:00"))`, which raises `ValueError` again and propagates. Verified live: `parse_iso_datetime("")` raises `ValueError: Invalid isoformat string: ''`, not `None`.
*   **Rationale:** "`parse_iso_datetime(value)` ... returns `None` for `None` or empty input" and the invariant "`None` and the empty string both map to `None` rather than raising" are false. `datetime_utils.parse_iso_datetime` special-cases only `None`; for `""` the first `datetime.fromisoformat("")` raises `ValueError`, the `except` branch retries `datetime.fromisoformat("".replace("Z", "+00:00"))`, which raises `ValueError` again and propagates. Verified live: `parse_iso_datetime("")` raises `ValueError: Invalid isoformat string: ''`, not `None`.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Verified: `mcp/courtpay_mcp/utils/datetime_utils.py:12-13` special-cases only `None`; for `""` the `except` branch re-raises from `datetime.fromisoformat("")`. The function's own docstring already promises "Returns ``None`` for ``None`` or empty input" (`datetime_utils.py:9`), and the contract states the same rule twice (Interface + Invariant) with a rationale — "so optional timestamp fields can be passed straight through". The contract is the intended behaviour and the code is what deviates, so the contract is left as-is and the one-line guard is added. The "a malformed value raises `ValueError`" invariant stays true — only the empty string is special-cased, a non-empty unparseable string still raises.
*   ***Proposed Edit:***
    *   Location: `mcp/courtpay_mcp/utils/datetime_utils.py:12-13` (source; the contract `mcp/courtpay_mcp/utils/EGM.md:11` and `:16` are deliberately left unchanged)
    *   Change: replace
        ```python
            if value is None:
                return None
        ```
        with
        ```python
            if value is None or value == "":
                return None
        ```
