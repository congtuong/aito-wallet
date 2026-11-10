# Locales

## Overview

The locale dictionary tree. One directory per supported locale, each holding the per-namespace message dictionaries plus an `index.ts` that merges them into a single flat `Dictionary`. The locale engine (`../index.ts`) imports the merged objects from these directories.

The two locales present here — `en` and `vi` — are the complete supported set; `AppLocale` in `../types.ts` is the type-level mirror of that list.

## Subdirectories & Boundaries

- [English](./en/EGM.md) — English dictionaries for all 25 namespaces, merged into `enMessages`. Doubles as the fallback locale for every key lookup.
- [Vietnamese](./vi/EGM.md) — Vietnamese dictionaries for all 25 namespaces, merged into `viMessages`.
