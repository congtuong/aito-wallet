# The app screens, redesigned

**Date:** 2026-10-24
**Scope:** the authenticated app screens (25 routes). The marketing landing
is a different surface with different rules and was explicitly left alone.

## The read

The app screens read as generated: tracked-capitals labels on 77 elements,
`transition-all` on 66, five font weights, eight radii, 58 colour literals
outside the token block, and a global `* { transition: … }` that made a
focus ring fade in over 300 ms instead of appearing.

Two audits found it independently — Hallmark's own linter over its 16-rule
floor, and Vercel's Web Interface Guidelines.

## The direction

- **One anchor hue.** Emerald is the brand and the only saturated colour
  for actions. One second hue (amber) is reserved for state. Chart series
  bind to them; nothing else is allowed a hue.
- **One radius scale.** Three steps, not eight.
- **Compact, not loud.** The density tokens give every surface one rhythm;
  the type scale is tighter; a figure stays a figure and a sentence stops
  pretending to be one.
- **Motion that says something.** Every animation runs on the
  compositor, honours `prefers-reduced-motion`, and is interruptible.

## What changed

| | before | after |
|---|---|---|
| Hallmark floor failures, app screens | 227 | **0** |
| `transition-all` | 66 | 0 |
| tracked-capitals labels | 77 | 0 |
| literal colours outside the token block | 58 | 0 |
| icon-only buttons with no accessible name | 36 | 0 |
| form controls with no label | 20 | 0 |
| raw buttons with no focus ring | 28 | 0 |
| GSAP sites ignoring `prefers-reduced-motion` | 30 | 0 |

The primitives carried the leverage: the Button, the Dialog, the Dropdown,
the Select, the Tabs, the Input, the Card and the Side Panel are shared by
every screen, so one change there fixed every call site.

## What a browser found that the tests could not

The unit tests, the type checker and the production build all passed while
a signed-in reader was bounced to the login page on every full page load.
The session lives in `localStorage`; during hydration React reuses the
server's state, and the app shell's guard read "no user yet" as "not
signed in". `useAuth` now exposes `hasCheckedSession` and the guard waits
for it.

Three more came out of the same pass: the quick-action tiles packed four
columns into a space that holds two (a viewport breakpoint inside a grid
column — now a container query); a status sentence was set at display size
and wrapped to four lines; and a translation key was used that had never
been defined.

One more was introduced by the redesign and caught by the same pass:
`formatVnd` put the currency symbol before the amount while the app's own
copy writes it after.

## Verification

| suite | result |
|---|---|
| `cd frontend && bun test` | 374 passed, 0 failed |
| `cd frontend && npx tsc --noEmit` | clean |
| `cd frontend && npm run lint` | 0 errors |
| `cd frontend && npm run build` | succeeds, 30 routes |
| `sentrux check .` | all rules pass |
| `sloplint --scope app --tier floor` | 0 findings in scope |

Driven in a real browser against a live stack: register, verify, create a
tenant, add a member, then load the dashboard, the finance hub and the
members list — each rendered with a real session.
