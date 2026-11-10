# Settings

## Overview
The settings surface. It groups the user-scoped settings (account, bank
configuration, webhook secret) and the group-scoped settings (group info,
Telegram, AI provider, PINs, danger zone) under a collapsible section shell.

## Interface
- `SettingsSectionProps` — the props contract shared by the section views.
- `SettingsGroupView` / `SettingsAiView` / `SettingsTelegramView` /
  `SettingsDangerView` — the section bodies, defined in
  `SettingsSectionViews.tsx`.
- `CollapsibleSettingCard` — the collapsible card that hosts one settings
  section; props `CollapsibleSettingCardProps`.
- Subdirectories:
  - [API Client](./api/EGM.md) — the settings API namespaces.
  - [Group](./group/EGM.md) — the group-scoped settings forms.
  - [Helpers](./helpers/EGM.md) — the bank-transfer helpers.
  - [Profile](./profile/EGM.md) — the user-scoped settings forms.
  - [Types](./types/EGM.md) — the settings request/response shapes.
  - [UI](./ui/EGM.md) — the PIN input and the local input/label/separator
    primitives.

## Invariants
- A settings section is always rendered inside a `CollapsibleSettingCard`; the
  card owns the open/closed state and the section owns only its form.
- The card's expand/collapse is animated and honours the reduced-motion
  preference.
- The group settings and the user settings are separate sections with separate
  API clients — a group-scoped form must never call a user-scoped endpoint and
  vice versa.
- Every settings form owns its own field state (it is seeded from props but not
  parent-controlled) and disables its submit while a request is in flight, and
  reports failures through the `sonner` toast.
- Secrets (the AI key, the webhook secret) are never displayed in full by
  default; they are revealed only on an explicit action.

## Side Effects
- The settings API calls are issued by the forms the section views render,
  through the settings API clients (see [API Client](./api/EGM.md)); the
  section views themselves are presentational wrappers.
- The card animates its expansion with GSAP.

## Verification
- Run: `cd frontend && bun test`
