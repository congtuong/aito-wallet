# Onboarding

## Overview
The onboarding step that links a tenant's group to its Telegram chat. It is
rendered inside the public split layout on the Telegram-link page.

## Interface
- `LinkTelegramStep` — the onboarding step; props `LinkTelegramStepProps`.
- `LinkTelegramStepProps` — the props contract.

## Invariants
- The step works with a **single-use Telegram link token** obtained on demand
  from `telegramApi.getLinkToken(tenantId)`
  (`GET /api/telegram/link-token?tenant_id=…`). The token is never cached
  across renders or persisted.
- The link shown to the user is a Telegram deep link
  `https://t.me/<bot_username>?start=<token>` — the token is the only secret in
  the flow and it is displayed only while it is valid. The group-link token
  flow (`tenantGroupApi.createGroupLinkToken` and the `/link_group <token>`
  command) belongs to the settings group-link form, not to this step.
- A request that is in flight disables the action, so a token cannot be
  requested twice at once.
- The step surfaces failures through the `sonner` toast rather than rendering a
  broken state.

## Side Effects
- Requests a Telegram link token through `@/lib/api`'s
  `telegramApi.getLinkToken(tenantId)`, and polls `telegramApi.getStatus(tenantId)`
  until the account is linked.
- Renders the Telegram deep link as an anchor the user can open or copy
  manually; there is no clipboard call of its own.
- No local storage writes.

## Verification
- Run: `cd frontend && bun test`
