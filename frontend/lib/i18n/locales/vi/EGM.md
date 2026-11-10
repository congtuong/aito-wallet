# Vietnamese Locale Dictionary

## Overview

The Vietnamese message dictionary for the CourtPay frontend. It mirrors the English locale one-for-one: same 25 namespace files, same dotted-key shape, same `{{placeholder}}` interpolation syntax. `index.ts` merges them into `viMessages`, which the locale engine selects when the active locale is `vi`.

## Interface

- `viMessages: Dictionary` — merged flat dictionary of every Vietnamese namespace (`index.ts`).
- `common: Dictionary` — shared chrome labels: đăng xuất, đăng nhập, đăng ký (`common.ts`).
- `auth: Dictionary` — sign-in / registration / password-reset copy (`auth.ts`).
- `app: Dictionary` — authenticated-app navigation labels (`app.ts`).
- `dashboard: Dictionary` — tenant dashboard headings and greetings (`dashboard.ts`).
- `reports: Dictionary` — report hub copy (`reports.ts`).
- `finance: Dictionary` — finance hub copy (`finance.ts`).
- `debts: Dictionary` — debt tab labels (`debts.ts`).
- `members: Dictionary` — community / member management copy (`members.ts`).
- `transactions: Dictionary` — transaction history and filter labels (`transactions.ts`).
- `notifications: Dictionary` — notification page copy (`notifications.ts`).
- `recurring: Dictionary` — recurring cash-out copy (`recurring.ts`).
- `settings: Dictionary` — group settings copy (`settings.ts`).
- `cashout: Dictionary` — cash-out (shared expense) copy (`cashout.ts`).
- `copilot: Dictionary` — AI assistant panel copy (`copilot.ts`).
- `home: Dictionary` — public home page copy (`home.ts`).
- `landing: Dictionary` — marketing landing page copy (`landing.ts`).
- `profile: Dictionary` — account profile copy (`profile.ts`).
- `quickaction: Dictionary` — quick-action overlay copy (`quickaction.ts`).
- `transfer: Dictionary` — VietQR transfer copy (`transfer.ts`).
- `guide: Dictionary` — user guide copy (`guide.ts`).
- `settlement: Dictionary` — settlement / "tất toán toàn bộ" copy (`settlement.ts`).
- `share: Record<string, string>` — share-invitation surface copy (`share.ts`).
- `events: Dictionary` — event list and calendar copy (`events.ts`).
- `telegramLink: Dictionary` — post-registration Telegram link page copy (`telegram-link.ts`).
- `activity: Dictionary` — admin activity log and event-filter copy (`activity.ts`).

## Invariants

- Every key is flat and dotted (`"<namespace>.<key>"`); `Dictionary = Record<string, string>` cannot hold nested objects.
- The key set must match the English locale exactly (`../en/`). A key present in `en` but missing in `vi` silently falls back to English at runtime, which is a translation gap rather than an error.
- `index.ts` must spread every namespace dictionary into `viMessages`; a namespace file that is not spread there is unreachable.
- Placeholders use `{{name}}` (double braces); the translator substitutes them and renders an empty string for a missing variable.
- `vi` is not the fallback locale — `en` is. Vietnamese copy is therefore allowed to lag behind English only as an explicit, visible gap.
- `share.ts` is typed `Record<string, string>` rather than `Dictionary` for historical reasons; the shape is identical and it is still merged into `viMessages`.
- Message text is user-facing copy only: no interpolated HTML, no React elements.

## Side Effects

- None. The dictionaries are static, side-effect-free module-level constants; importing them performs no I/O and touches no browser API.

## Verification

- Run: `cd frontend && bun test`
