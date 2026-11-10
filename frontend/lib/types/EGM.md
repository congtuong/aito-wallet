# Types (Shared Type Contracts)

## Overview

The frontend's type barrel. `index.ts` re-exports every live type the frontend consumes, most of which now live with their owning feature (`components/<feature>/types/`). The types that remain here are the ones used by every feature — the auth payloads and the shared string-literal enums — plus the agent-session and webhook-secret shapes.

This package is the canonical frontend mirror of the backend schemas: field names are snake_case to match the wire format exactly.

## Interface

Locally owned types:

- `SendCodeRequest` — `{ email, name }` for the registration email-code step (`auth.ts`).
- `VerifyCodeRequest` — registration verification payload: `email`, `code`, `password`, `confirm_password`, `name`, plus the optional share-context fields `share_token`, `tenant_id`, `pin`, `ghost_token`, `phone` (`auth.ts`).
- `ResendCodeRequest` — `{ email }` (`auth.ts`).
- `EmailDispatchResponse` — `{ email_sent: boolean }` (`auth.ts`).
- `LoginRequest` — `{ email, password }` (`auth.ts`).
- `AuthResponse` — the token pair plus the authenticated identity returned by login, register, and refresh (`auth.ts`).
- `ResetPasswordRequest` — `{ token, new_password }` (`auth.ts`).
- `GhostLoginResponse` — the PIN-portal token pair plus the member identity and a nullable `user_id` (null for a ghost row with no account yet) (`auth.ts`).
- `UserResponse` — the authenticated user profile returned by `/api/auth/me` (`auth.ts`).
- `CashOutCategory` — `'booking' | 'ministop' | 'coaching' | 'equipment' | 'other'` (`enums.ts`).
- `CashOutStatus` — `'open' | 'closed' | 'cancelled'` (`enums.ts`).
- `MemberRole` — `'owner' | 'admin' | 'member' | 'guest'` (`enums.ts`).
- `WebhookSecretResponse` — `{ webhook_secret: string }` (`webhook-secret.ts`).
- `AgentSessionCreate` — `{ name?, channel? }` (`agent-session.ts`).
- `AgentSessionResponse` — a single agent session row: `id`, `tenant_id`, `member_id`, `name`, `channel`, `messages`, `updated_at` (`agent-session.ts`).
- `AgentSessionListResponse` — `{ items: AgentSessionResponse[], total: number }` (`agent-session.ts`).

Barrel (`index.ts`) — additionally re-exports, from their feature packages:

- `ActivityLogResponse`, `AgentSessionCreate`, `AgentSessionListResponse`, `AgentSessionResponse`
- `AIProvider`, `AISettings`, `AISettingsUpdate`
- `AuthResponse`, `EmailDispatchResponse`, `GhostLoginResponse`, `LoginRequest`, `ResendCodeRequest`, `ResetPasswordRequest`, `SendCodeRequest`, `UserResponse`, `VerifyCodeRequest`
- `BankConfigResponse`, `BankOption`
- `CashOutCreate`, `CashOutLineItemCreate`, `CashOutLineItemResponse`, `CashOutLineSplitResponse`, `CashOutMemberShareResponse`, `CashOutResponse`, `CashOutUpdate`, `ParticipantScopedLineItemCreate`, `SplitType`, `TransferOwnershipRequest`
- `CashOutCategory`, `CashOutStatus`, `MemberRole`
- `EventConvertRequest`, `EventConvertResponse`, `EventCreate`, `EventDetailResponse`, `EventListResponse`, `EventMemberRosterItem`, `EventMemberRosterResponse`, `EventSplitType`, `EventUpdate`, `EventVoteResponse`
- `MemberCreate`, `MemberCreateResponse`, `MemberResponse`, `MemberUpdate`
- `NoteCreate`, `NoteResponse`
- `NotificationAction`, `NotificationMetadata`, `NotificationResponse`
- `BankTransferQRRequest`, `BankTransferQRResponse`, `PaymentCreate`, `PaymentResponse`
- `RecurringCashOutCreate`, `RecurringCashOutLineItemCreate`, `RecurringCashOutLineItemResponse`, `RecurringCashOutResponse`, `RecurringCashOutUpdate`
- `CategorySummary`, `DebtEntry`, `ReportSummary`
- `AllPairsResponse`, `BulkCreateRequest`, `DebtPair`, `DebtSummaryResponse`, `NetDebtPair`, `SettlementBatchResponse`, `SettlementCreateRequest`, `SettlementQrResponse`, `SettlementScope`, `TransferInPair`
- `TelegramLinkTokenResponse`, `TelegramStatusResponse`, `TenantGroupLinkTokenResponse`
- `TenantCreate`, `TenantListResponse`, `TenantResponse`, `TenantUpdate`
- `TransferCreate`, `TransferResponse`
- `UserBankAccountResponse`, `UserBankAccountUpdate`
- `WebhookSecretResponse`

## Invariants

- Field names are snake_case and mirror the backend schemas exactly; a rename here is a wire-format change, not a cosmetic one.
- `VerifyCodeRequest` carries `confirm_password` as a mirror of `password` — the backend rejects a mismatch with 422, so the client must send both.
- `VerifyCodeRequest.share_token` + `tenant_id` together gate an atomic register-and-join; `pin` is required only when the tenant has an invite PIN set. `ghost_token` carries the access token from a PIN sign-in, and `phone` triggers the ghost-row phone-match merge.
- `GhostLoginResponse.user_id` is nullable by design: a guest member row has no `users` row, so the field is `null` until the account is created.
- The enum unions are closed string-literal sets, not `string` — a value outside the union is a compile error and must not be widened.
- The barrel re-exports with `export type` only; it introduces no runtime value and no new type.
- The barrel must stay in sync with the feature packages it re-exports from — a removed or renamed feature type breaks the barrel at compile time.
- `types/` is the canonical import surface for consumers; components should not reach past it into `components/<feature>/types/` for the types it exposes.

## Side Effects

- None. This package contains only type declarations, which erase at compile time — importing it produces no runtime code, no I/O, and no browser API access.
- The barrel's `export type` statements mean the compiled module is empty; there is no module-level initialisation.

## Verification

- Run: `cd frontend && bun test`
