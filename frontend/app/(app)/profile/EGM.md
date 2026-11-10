# Profile

## Overview
The account page at `/profile`. It is an accordion of four collapsible cards
covering the caller's account information, the account details (id and join
date), the bank account used for settlements, and the webhook secret. Each
card shows a live summary in its header so the state is readable without
expanding it.

## Interface
- `ProfilePage` — default export; owns the accordion state and the summary
  state for the bank and webhook cards.
- `openSection` — the id of the open accordion section; `null` when all are
  collapsed. `"account"` is open by default.
- `toggleSection(section)` — opens the given section and closes the other.
- `isBankConfigured` / `bankSummary` / `isWebhookConfigured` — the live
  configuration summaries reported by the child forms.
- `containerRef` — ref to the card container, used to scope the GSAP
  animation.

## Invariants
- The page renders a loading placeholder until `user` is available; it never
  dereferences a null user.
- The accordion holds at most one open section.
- The bank and webhook summaries come from the child forms through
  `onConfigChange`, not from a separate fetch on this page.
- The access token is passed to `AccountDetailsCard` and the user id to
  `WebhookConfigForm` — the children need them to render and to rotate their
  own secrets.
- The collapsible summary line shows only the first 8 characters of the user
  id; the account details card shows the full user id and truncates the
  access token to its first 10 characters.
- All user-facing copy comes from `useLocale()`.

## Side Effects
- The child forms (`AccountInfoForm`, `AccountDetailsCard`, `BankConfigForm`,
  `WebhookConfigForm`) own their own network calls and mutations: the
  profile update, the bank configuration, and the webhook secret rotation.
- Runs a GSAP entrance animation for the accordion cards.

## Verification
- Run: `cd frontend && bun test`
