# English Locale Dictionary

## Overview

The English message dictionary for the CourtPay frontend. Each file in this directory owns one domain namespace and exports a flat `Dictionary` (`Record<string, string>`) whose keys are dotted (`"auth.title.login"`), so a translator can resolve `t("auth.title.login")` with a single lookup instead of nested object traversal.

`index.ts` merges the 25 namespace dictionaries into the single `enMessages` object consumed by the locale engine in `../../index.ts`.

## Interface

- `enMessages: Dictionary` — merged flat dictionary of every English namespace (`index.ts`).
- `common: Dictionary` — shared chrome labels: logout, login, register, nav keys (`common.ts`).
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
- `settlement: Dictionary` — settlement / "settle all" copy (`settlement.ts`).
- `share: Record<string, string>` — share-invitation surface copy (`share.ts`).
- `events: Dictionary` — event list and calendar copy (`events.ts`).
- `telegramLink: Dictionary` — post-registration Telegram link page copy (`telegram-link.ts`).
- `activity: Dictionary` — admin activity log and event-filter copy (`activity.ts`).

## Invariants

- Every key is flat and dotted (`"<namespace>.<key>"`); `Dictionary = Record<string, string>` cannot hold nested objects, so no namespace may introduce a nested literal.
- Keys are namespaced by their file: `auth.*` lives only in `auth.ts`, `share.*` only in `share.ts`, and so on — a prefix's keys are never split across two files. The file name is the namespace in lower case or kebab-case (`quickaction.ts` holds `quickAction.*`, `telegram-link.ts` holds `telegramLink.*`, `cashout.ts` holds `cashOut.*`); `settlement.ts` additionally holds the `settle.*` settle-tab copy, which lives in no other file.
- `index.ts` must spread every namespace dictionary into `enMessages` — a new namespace file that is not spread there is silently unreachable at runtime.
- Placeholders use `{{name}}` (double braces) and are substituted by the translator; missing variables render as an empty string.
- `en` is the fallback locale: a key absent from the Vietnamese dictionary still resolves here (see `../../index.ts`).
- `share.ts` is typed `Record<string, string>` rather than `Dictionary` for historical reasons; the shape is identical and it is still merged into `enMessages`.
- The `en` and `vi` namespaces must stay 1:1 — a key present in one locale and missing in the other silently degrades to English.
- Message text is user-facing copy only: no interpolated HTML, no React elements, no raw interpolation of untrusted values.

## Side Effects

- None. The dictionaries are static, side-effect-free module-level constants; importing them performs no I/O and touches no browser API.
- The module mutates nothing — a missing key is resolved by the caller, not by writing a fallback into the dictionary.

## Verification

- Run: `cd frontend && bun test`
