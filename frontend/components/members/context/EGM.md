# Members Context

## Overview
Two React contexts owned by the members feature: the locale provider that every
feature reads translations from, and the member PIN dialog provider that owns
the set/reset PIN dialogs above the member list.

## Interface
- Locale context:
  - `LocaleProvider` — provider component.
  - `useLocale()` — returns `{ locale, setLocale, t }`; `t` is the translator
    function.
- PIN dialog context:
  - `MemberPinTarget` — `{ id, name }`, the member a PIN dialog is about.
  - `MemberPinDialogProvider` — provider component; props `tenantId`, optional
    `onChanged`, `children`.
  - `useMemberPinDialog()` — returns `{ openSetPin, openResetPin }`; throws when
    used outside the provider.

## Invariants
- **Locale**: the server always renders the default locale (`vi`) because it
  has no `localStorage`. The client adopts the stored locale only *after*
  hydration — reading it during the first client render would produce markup
  that does not match the server's and turn every text node into a hydration
  error. The first paint is therefore identical on both sides.
- **Locale**: the stored locale key is `courtpay.locale`; a stored value that is
  not a supported locale falls back to the browser language.
- **Locale**: changing the locale also updates the shared money-format locale
  (`setMoneyLocale`) so amounts re-render in the new locale.
- **Locale**: the swap is animated with GSAP unless the reader asked for
  reduced motion, in which case it happens immediately.
- **PIN dialogs**: the dialogs are owned *above* the member list on purpose. A
  dialog that lives inside the row it belongs to disappears with the row when
  the search filters that member out, taking the admin's half-typed PIN with
  it. The row buttons are triggers only — they say *which* member.
- **PIN dialogs**: exactly one dialog is mounted at a time (set **or** reset),
  and the state is a discriminated union of `{ mode, target } | null`.
- `useMemberPinDialog` and `useLocale` throw when used outside their provider.

## Side Effects
- Reads and writes `courtpay.locale` in `localStorage`.
- Registers the selected locale with the shared money formatter.
- Runs a GSAP fade/slide transition on the content wrapper when the locale
  changes.
- The PIN dialog provider mounts the `SetPinDialog` / `ResetPinDialog`
  components, which issue their own member-PIN API calls; see
  `../EGM.md`.

## Verification
- Run: `cd frontend && bun test`
