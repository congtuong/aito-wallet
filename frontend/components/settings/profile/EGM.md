# Settings Profile

## Overview
The user-scoped settings surfaces: read-only account information, the bank
configuration used for bank transfers, notification channels, and the webhook
secret.

## Interface
- `AccountDetailsCard` — the read-only summary of the signed-in account (user
  id and join date; the access token is never rendered).
- `AccountInfoForm` — the read-only account information (name, email, phone).
- `BankConfigForm` — the bank account used for incoming bank transfers.
- `NotificationPreferencesCard` — the account's channel policy: in-app is
  locked on; Telegram/email are toggles with availability hints.
- `WebhookConfigForm` — the webhook secret and its reveal / regenerate actions.

## Invariants
- The bank configuration form requires all three fields — bank BIN, account
  number, and account holder — before it can be saved; a partially filled
  account is not a configured account (see `isBankAccountConfigured`).
- The account number is displayed masked (`••••1234`) except in the explicit
  edit field.
- The webhook secret is only shown after an explicit reveal, and regenerating
  it invalidates the previous value — the form must warn before regenerating.
- Account name, email, and phone are read-only: the backend exposes only
  `GET /api/auth/me`, with no profile update route. `AccountInfoForm` must not
  offer an editable field or a save action until one exists.
- In-app notifications cannot be disabled. The Telegram/email toggles only
  change the server-side preference; a channel that is not linked/configured
  is omitted at enqueue time rather than retried into a dead letter.
- The profile forms hold no amount fields; their text inputs are plain
  controlled `Input`s whose values are trimmed before they are submitted, so a
  non-numeric value cannot reach the form state.
- The forms own their own field state (seeded from props, not parent-controlled)
  and disable their submit button while a request is in flight —
  `BankConfigForm` tracks `isSaving`; `WebhookConfigForm` tracks
  `isRegenerating` on its regenerate action.

## Side Effects
- Issue the user bank account and account API calls and the webhook secret
  read / regenerate calls. `AccountInfoForm` and `AccountDetailsCard` make no
  requests and render no credentials.
- Copies the webhook endpoint and the webhook secret to the clipboard on
  request (in `WebhookConfigForm`). `AccountDetailsCard` has no copy
  affordance.
- The webhook secret is written to the clipboard only on explicit user action;
  it is never persisted in local storage.

## Verification
- Run: `cd frontend && bun test`
