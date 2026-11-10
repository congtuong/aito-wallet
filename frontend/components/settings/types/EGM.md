# Settings Types

## Overview
Domain type module for the settings feature. It declares the request/response
shapes for AI provider keys, Telegram linking, tenants, the user's bank account,
and group link tokens.

## Interface
- `AIProvider` — the supported AI provider identifiers.
- `AISettings` — the current AI settings (`provider`, `api_key`,
  `has_custom_key`).
- `AISettingsUpdate` — the body used to change the AI settings.
- `TelegramLinkTokenResponse` — a single-use Telegram link token.
- `TelegramStatusResponse` — the Telegram connection status of a tenant.
- `TenantGroupLinkTokenResponse` — a single-use, 10-minute group link token.
- `TenantCreate` — the create-tenant request body.
- `TenantUpdate` — the update-tenant request body.
- `TenantResponse` — a tenant record.
- `TenantListResponse` — a tenant as listed in the sidebar / group switcher.
- `UserBankAccountUpdate` — the body used to save the user's bank account.
- `UserBankAccountResponse` — the stored bank account
  (`bank_bin`, `bank_account_number`, `bank_account_name`).
- `index.ts` — re-exports the module's types.

## Invariants
- `AISettings.api_key` is `null` on read: the server never returns the raw key,
  only `has_custom_key`. The client must not assume the key is available.
- `UserBankAccountResponse` holds the three fields `isBankAccountConfigured`
  checks (`bank_bin`, `bank_account_number`, `bank_account_name`) plus the
  server's `is_configured` flag, which the helper deliberately ignores.
- `TenantListResponse` is the shape the sidebar group selector and the
  `AppSidebar` tenant switcher consume; it must stay a subset of
  `TenantResponse`.
- Link tokens are single-use and short-lived; the types do not model a refresh
  token because there is none.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
