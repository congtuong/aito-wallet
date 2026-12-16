# Tools

## Overview

The MCP tool surface of the server. The package is split in two halves by a
deliberate convention:

- **`_register_<domain>.py`** — owns the MCP-facing contract. Each function
  decorated with `@mcp.tool()` defines the tool signature and docstring the
  model sees, resolves tenant/member context, opens the database session, and
  delegates to the implementation module. Importing a register module is what
  attaches its tools to the server instance.
- **`<domain>_tools.py`** — owns the implementation. These modules hold the
  business logic and return the structured response envelope.

Modules prefixed with `_` (and not `_register_*`) are private helpers shared
across domains: authorization, member resolution, response envelopes, bank QR
encoding, and the expense/settlement internals.

## Interface

### Registered MCP tools

- Activity (`_register_activity.py`): `get_activity_log`.
- Events (`_register_event.py`): `create_event`, `list_events`, `event_vote`, `event_close_voting`, `event_convert`, `get_or_create_share_token`.
- Expenses (`_register_expense.py`): `create_expense`, `create_cash_out`, `create_multi_line_expense`, `create_multi_line_cash_out`, `validate_cash_out`, `list_expenses`, `approve_expense`, `reject_expense`, `close_expense`, `update_expense_payer`, `get_expense_detail`, `update_expense`, `cancel_expense`, `reopen_expense`, `delete_expense`.
- Members (`_register_member.py`): `list_members`, `get_balance`, `add_member`, `update_member`, `remove_member`.
- Notes (`_register_note.py`): `list_notes`, `add_note`, `delete_note`.
- Notifications (`_register_notification.py`): `list_notifications`, `mark_notification_read`, `mark_all_notifications_read`.
- Payments (`_register_payment.py`): `generate_bank_transfer_qr`, `request_payment_review`, `approve_payment_review`, `reject_payment_review`.
- Recurring (`_register_recurring.py`): `list_recurring`, `create_recurring`, `update_recurring`, `toggle_recurring`, `delete_recurring`, `execute_recurring`.
- Reports (`_register_report.py`): `get_summary`, `get_monthly_report`.
- Settlements (`_register_settlement.py`): `get_my_debts_by_creditor`, `settle_all_debts`, `confirm_settlement`, `cancel_settlement`, `list_settlements`, `get_pairwise_debts`, `bulk_create_net_settlements`.
- Transfers (`_register_transfer.py`): `create_transfer`, `update_transfer`, `list_transfers`, `delete_transfer`, `get_open_transfers_by_status`. `create_transfer` records a **`pending`** debt (the receiver completes it) and rejects non-positive amounts or parties outside the tenant. `update_transfer` follows the API's field rules: the payer edits the description only, the receiver approves/refuses a pending debt, and the amount or any other transition requires an admin/owner — a debtor can never settle or shrink their own debt.

### Implementation modules

- `activity_tools` — `get_activity_log`.
- `event_tools` — `create_event`, `list_events`, `event_vote`, `event_close_voting`, `event_convert`, `get_or_create_share_token`.
- `expense_tools` — `update_expense`, `cast_expense_vote`; re-exports the expense lifecycle (`create_expense`, `create_multi_line_expense`, `validate_cash_out`, `list_expenses`, `get_expense_detail`, `close_expense`, `cancel_expense`, `delete_expense`, `reopen_expense`, `update_expense_payer`) and the share helpers from the private expense modules.
- `member_tools` — `list_members`, `get_balance`, `add_member`, `update_member`, `remove_member`.
- `note_tools` — `list_notes`, `add_note`, `delete_note`.
- `notification_tools` — `list_notifications`, `mark_notification_read`, `mark_all_notifications_read`.
- `payment_tools` — `generate_bank_transfer_qr`, `request_payment_review`, `approve_payment_review`, `reject_payment_review`.
- `recurring_tools` — `list_recurring`, `create_recurring`, `update_recurring`, `toggle_recurring`, `delete_recurring`, `execute_recurring`.
- `report_tools` — `get_summary`, `get_monthly_report`.
- `settlement_tools` — `get_my_debts_by_creditor`, `settle_all_debts`, `confirm_settlement`, `cancel_settlement`, `list_settlements`, `get_pairwise_debts`, `bulk_create_net_settlements`, `format_vnd`.
- `transfer_tools` — `create_transfer`, `update_transfer`, `list_transfers`, `delete_transfer`, `get_open_transfers_by_status`.

### Shared helpers

- `_response` — `ToolResponse` (TypedDict envelope), `ok(message, data=None)`, `fail(message)`.
- `_authorization` — `STAFF_ROLES` (owner/admin/tenant_admin), `authorize_creator_or_admin(...)`, `is_tenant_admin(member, tenant_uuid)`.
- `_member_resolver` — `_resolve_member(repo, tenant_uuid, identifier)`; resolves by name first, then by tenant-scoped UUID, excluding archived members.
- `domain_errors` — `failure_envelope`, the decorator that turns a mutation tool's `ValueError` into the `{success: false, message}` envelope the model reads.
- `_bankqr` — `BANK_LIST`, `get_bank_name(bin_code)`, `build_bank_qr_payload(bank_bin, bank_account_number, amount, transfer_content, bank_account_name=None)`.
- `_expense_create`, `_expense_detail`, `_expense_members`, `_expense_shares`, `_expense_update`, `_expense_cancel`, `_expense_close`, `_expense_vote`, `_expense_validation` — the private expense lifecycle internals; `calculate_shares(total_amount, participant_ids, split_type, custom_splits=None)` is the public share-math entry point.
- `_settlement_bank`, `_settlement_batches`, `_settlement_debts`, `_settlement_transfers` — the private settlement internals (bank resolution, batch lifecycle, net-debt computation, transfer construction).

## Invariants

- **Every tool returns the same envelope**: `{"success": bool, "message": str, "data": dict | None}`. `message` is human-readable for the LLM, `data` is machine-parseable for action chaining. The single exception is `validate_cash_out`, the dry-run validator, which returns a flat validation report — `{"ok", "missing_members", "computed_total", "errors", "warnings", "shares", "line_item_shares", "normalized_draft"}` — because the verdict, the errors, the computed preview shares and the normalized draft are all consumed directly by the model's next step (see `_register_expense.py`, "Returns" and "Next steps"). Its `shares` / `line_item_shares` reuse `calculate_shares` and `_apply_line_item_discounts`, so preview amounts match what the write path persists; when `line_items` total does not match `computed_total` (for example a discount/VAT-adjusted payable), both share arrays are withheld with a warning so the model revalidates corrected lines or the net-only draft before confirmation.
- **Every tool is tenant-scoped through context, not parameters.** `tenant_id` comes from `tenant_context.get_tenant_id()` and `member_id` from `get_member_id()` — neither is a tool argument, so a model cannot address another tenant's data even via prompt injection.
- **Tools never accept a `tenant_id` argument.** The tenant is resolved from middleware-validated request context; `get_tenant_id()` raises `RuntimeError` when no context is set.
- **The register modules own the schema.** Changing a tool's parameters means editing the `_register_*` module; the implementation module signature must stay in sync.
- **Balances never change on create.** `create_expense` and `create_multi_line_expense` produce a `pending_approval` cash out with no balance impact. A strict majority of participants must `approve_expense` (or an admin/owner must close) before `close_expense` creates the pending settlement transfers. Balances *do* also change outside close/approve: `cancel_expense`, `reopen_expense`, `update_transfer` and `delete_transfer` each call `services.balance.recalculate` for the affected members, and `approve_payment_review` recalculates both sides of the transfer.
- **Split math is validated before persistence.** `equal` splits divide the total with VND rounding handling and reject a `custom_splits` payload; `custom` splits must sum to `total_amount`; `percentage` splits must sum to 100.
- **A participant is listed once.** Duplicate names in `participant_names` (or in a line item's `participant_names`) are an error in both `validate_cash_out` and the create path — never a silent dedupe, because the repeated share would vanish from the bill. "This person takes two shares" is expressed as a custom (or percentage) split, not as a repeated name.
- **Mutating tools are authorized.** A requester may act on a record when they are its creator, a party to it, or an `admin`/`owner` of the tenant; otherwise the tool raises `ValueError` with a denial message.
- **`authorize_creator_or_admin` skips the check when `requester_member_id` is `None`** — an unidentified caller is the caller's decision to permit, and the check is deliberately a no-op in that case.
- **Domain errors reach the model as an envelope, not an opaque HTTP error.** The expense mutation tools are wrapped in `failure_envelope`: a `ValueError` (unknown or duplicated participant, split that does not add up, permission denial) becomes `{"success": false, "message": <the real reason>}`. Without the wrapper, FastMCP answers a raising tool with HTTP 400 and the Agno client replaces the body with "the server may be unreachable or the request timed out", so the model can only say "hệ thống gặp lỗi". Non-domain exceptions (bugs, outages) still raise, because they belong in the server log.
- **Payment state machine**: `pending` → `progressing` (`request_payment_review`) → `completed` (`approve_payment_review`) or `rejected` (`reject_payment_review`). Only the receiver or an admin/owner may approve or reject.
- **Settlement batches are idempotent**: `settle_all_debts` reuses an existing pending batch whose transfers still match the current debts, and cancels/recreates it when they do not.
- **`generate_bank_transfer_qr` encodes the remaining amount** (`amount - paid_amount`) for partially paid transfers, so a payer is never asked to overpay.
- **QR payloads are generated locally** by `build_bank_qr_payload` — no external payment API is contacted; the frontend renders the EMV string as an image.
- **`build_bank_qr_payload` rejects a non-positive amount** with `ValueError`.
- **`delete_transfer` and `delete_expense` are destructive**: they reverse financial impact and recalculate the affected members' balances.
- **The owner member cannot be removed**, a `tenant_admin` can only be removed by an owner, and a member with pending transfers cannot be removed either. Removal archives the row, bumps `auth_version`, and records an `activity_logs` row.

## Side Effects

- **Database writes**: tool implementations insert, update, and delete rows across `cash_outs`, `cash_out_line_items`, `cash_out_line_splits`, `cash_out_approvals`, `cash_out_notes`, `transfers`, `tenant_members`, `events`, `event_votes`, `recurring_cash_outs`, `settlement_batches`, `settlement_batch_transfers`, and `tenants` (the `tenants.share_token` column). The MCP server updates the `is_read` flag on `notifications` and, on `create_event`, inserts one in-app-only `event_created` notification per other active member (no channel-preference or Telegram/SMTP checks live here, so external channels are left to the backend producers). `remove_member` archives the member and writes one `activity_logs` row; other MCP tools only read activity rows.
- **Commits**: implementations own the transaction and call `db.commit()` at the end of a successful mutation; on a raised `ValueError` the work is not committed.
- **Balance recalculation**: closing, approving, deleting, or updating a financial record triggers `services.balance.recalculate` for every affected member.
- **Server registration**: importing a `_register_*` module attaches its tools to the shared `mcp` server instance — an import-time side effect. `main.py` imports all eleven register modules.
- **No outbound network calls**: bank QR payloads, bank names, and the BIN table are all local.

## Verification

- Run: `cd mcp && uv run pytest`
