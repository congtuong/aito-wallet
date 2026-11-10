# Settings Group

## Overview
The group-scoped settings forms. They configure the tenant itself: its
identity, its Telegram connection, its AI provider, its invite and member
PINs, and the destructive actions on the group.

## Interface
- `GroupInfoForm` — the group's display information.
- `TelegramSettingsForm` — the Telegram connection settings.
- `TelegramGroupLinkForm` — the form that links the group to Telegram.
- `AiSettingsForm` — the AI provider / key settings.
- `MyPinForm` — the signed-in user's own PIN.
- `InvitePinForm` — the PIN used for inviting members.
- `QrCard` — the shareable QR card for the group's public link.
- `DangerZoneForm` — the destructive group actions (delete / leave).

## Invariants
- Every form owns its own field state and the request lifecycle — it performs
  its own API call and tracks its own pending state, not the settings page —
  and reports the result through its own named callback (`onNameUpdate`,
  `onStatusChange`, `onConfigChange`, `onChanged`, `onPinUpdate`;
  `DangerZoneForm` reports nothing). There is no shared `onSubmit` callback.
- A form disables its submit button while a request is in flight so a double
  submit is impossible.
- The AI settings form never displays the stored API key — the server returns
  only `has_custom_key`; the form shows whether a custom key is configured.
- The Telegram link form uses the single-use, 10-minute group link token and
  must request a fresh token rather than caching an expired one.
- `QrCard` renders the group's public share link and its QR; the link token is
  fetched on demand and never persisted client-side.
- The `DangerZoneForm` actions are destructive and must be confirmed before
  they run.
- All user-facing copy is produced through the locale translator.

## Side Effects
- Issue the settings API calls: tenant update, Telegram status / link token,
  AI key update, group link token, PIN set / reset, and the destructive group
  actions.
- `QrCard` copies the group's join link to the clipboard on request;
  `GroupInfoForm` copies the tenant's invite code. `TelegramGroupLinkForm` has
  no copy affordance.
- The danger-zone actions leave the group and navigate away afterwards.
- Failures surface through the `sonner` toast.

## Verification
- Run: `cd frontend && bun test`
