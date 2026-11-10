# i18n (Internationalisation Engine)

## Overview

The locale engine: a tiny, dependency-free translation layer for the CourtPay frontend. It owns the locale type, the flat `Dictionary` shape, the fallback rule, and the `{{placeholder}}` interpolation. The actual copy lives in the child locale directories; this package only resolves it.

`createTranslator(locale)` returns the `t(key, vars?)` function that every component consumes.

## Interface

- `AppLocale` — `'en' | 'vi'` (`types.ts`).
- `Dictionary` — `Record<string, string>`; the flat shape every namespace dictionary must use (`types.ts`).
- `I18nSchema` — interface declaring the namespace set as `Dictionary` fields (`types.ts`).
- `isAppLocale(value)` — type guard narrowing an arbitrary value to `AppLocale`; `true` only for `'en'` and `'vi'` (`index.ts`).
- `toIntlLocale(locale)` — maps `AppLocale` to an `Intl` locale tag: `'vi'` → `'vi-VN'`, `'en'` → `'en-US'` (`index.ts`).
- `createTranslator(locale)` — returns `(key: string, vars?: Record<string, string | number>) => string` (`index.ts`).
- Re-exports the whole of `./types` (`export * from './types'`) so `AppLocale` and `Dictionary` are importable from `@/lib/i18n` (`index.ts`).
- Subdirectories: [locales](./locales/EGM.md) — the per-locale message dictionaries (`en/`, `vi/`).

## Invariants

- A missing key never throws and never returns `undefined`: `createTranslator` returns the key string itself, so a bad key is visible in the UI instead of crashing the render.
- Lookup order is locale first, then the `en` fallback dictionary. `en` is the fallback locale and must keep every key.
- Interpolation uses `{{name}}` with optional surrounding whitespace (`{{ name }}` is accepted). A variable that is `undefined` or `null` interpolates to an empty string; it never renders the literal `{{name}}`.
- `Dictionary` is flat: a nested object literal would break `t()` lookup, which is a single map access.
- `isAppLocale` accepts `null` and `undefined` and returns `false` for them — it must never throw on untrusted input (a stored locale, a URL parameter).
- `I18nSchema` currently understates the runtime namespace set (the runtime merges more namespaces than the interface declares). Treat `I18nSchema` as aspirational; the runtime dictionaries in `locales/` are the source of truth.
- The locale engine is pure and synchronous — no async loading, no dynamic import, no locale switching side effect.

## Side Effects

- None. `createTranslator` and its helpers only read the statically imported dictionaries; no network calls, no storage writes, no DOM access.
- The `MESSAGES` record is built once at module load from the imported `enMessages` / `viMessages` objects — it is a read-only reference to them, not a copy.

## Verification

- Run: `cd frontend && bun test`
