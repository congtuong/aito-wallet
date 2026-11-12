# Settings API Client

## Overview
Transport layer for the settings feature. One namespace per settings domain —
AI keys, bank list, Telegram, tenant group links, tenants, the user's bank
account, and the webhook secret — over the shared API client.

## Interface
- `llmSettingsApi` — AI provider key client, served by the agents service:
  - `llmSettingsApi.providers()` / `.models(provider, query?)` — the catalog.
  - `llmSettingsApi.get()` / `.save(provider, fields)` / `.delete()` — the
    stored configuration.
- `bankListApi` — `bankListApi.list()` — returns `BankOption[]`.
- `telegramApi` — `telegramApi.getLinkToken(tenantId)` and
  `telegramApi.getStatus(tenantId)`.
- `tenantGroupApi` — `tenantGroupApi.createGroupLinkToken(tenantId)` — issues a
  single-use, 10-minute token for the `/link_group <token>` command.
- `tenantApi` — `create`, `list`, `get`, `update`, `delete`, `leave`, `join`,
  `setPin`, `removePin` for tenants/groups.
- `userBankAccountApi` — `get()` and `update(data: UserBankAccountUpdate)`.
- `webhookSecretApi` — `get()` and `regenerate()`.
- `index.ts` — re-exports `bankListApi`, `telegramApi`, `tenantGroupApi`,
  `tenantApi`, `userBankAccountApi`, and `webhookSecretApi`; `llmSettingsApi`
  is published through `@/lib/api` instead.

## Invariants
- `tenantId` is the first argument of every tenant-scoped method.
- The AI settings namespace reads the provider key list and treats the *first*
  entry as the active key; the raw key is never returned to the client — the
  server answers with a masked key. The `has_custom_key` flag on `AISettings`
  is derived client-side from the presence of a key row, not supplied by the
  server.
- `tenantGroupApi.createGroupLinkToken` returns a single-use token with a
  10-minute lifetime; the client never caches or persists it.
- `userBankAccountApi` owns the only writable copy of the user's bank account
  (`bank_bin`, `bank_account_number`, `bank_account_name`).
- The client returns parsed JSON and raises `ApiError` on HTTP failures.
- `llmSettingsApi` talks to the agents service. When `/api/llm/*` is answered
  by a proxy instead (404/405), the proxy cannot reach agents (502–504), or the
  body is not JSON, it raises `AgentsServiceUnavailableError` naming the
  configured origin — never a bare parser failure.

## Side Effects
- Issues HTTP requests through the shared request helpers (`request` and
  `agentsRequest`), which attach the bearer token and refresh the session on a
  401.
- Mutating calls change tenant-scoped or user-scoped settings on the server
  (AI keys, bank account, webhook secret, tenant PINs, group membership).
- No local storage writes.

## Verification
- Run: `cd frontend && bun test`
