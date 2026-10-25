<!-- Parent: ../../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# (auth) Route Group — Authentication Pages

## Purpose

Route group for login and registration flows. Uses a centered card layout with CourtPay branding and a `PreferenceDock` in the corner for locale/theme controls, keeping auth separate from the main application shell.

## Key Files

| File                | Description                                                                                                                                          |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout.tsx`        | Auth layout — centered gradient layout with CourtPay logo linking to `/`, `PreferenceDock` in the top-right, and a card container for child content  |
| `login/page.tsx`    | Login page — email/password form using `useAuth().login()`, localized copy, toast errors, redirects to `/` on success                                |
| `register/page.tsx` | Registration page — name/email/phone/password form using `useAuth().register()`, then fetches tenants and redirects to first tenant dashboard or `/` |

## Subdirectories

_None_

## For AI Agents

### Working In This Directory

- `layout.tsx` is a lightweight layout component with branding and `PreferenceDock`
- Auth pages are Client Components because they use `useAuth()`, local form state, `useRouter()`, and `toast`
- The auth layout does not own providers; it relies on root `AppProviders`
- Registration supports optional phone capture, which is important for ghost-member auto-linking after signup. A member who signed in with a PIN arrives here from the PIN portal: the phone they signed in with is prefilled from the pending claim in `lib/context/storage.ts` (never from the URL — it is PII), and it is what the backend links their ghost row by.
- Auth pages intentionally avoid sidebar/navigation chrome from `(app)`

### Testing Requirements

- Test login success redirect and error-toast behavior
- Test register validation for required fields and password length
- Test register success path that loads tenants and redirects correctly
- Test layout renders logo link and preference controls

### Common Patterns

- **Auth form pattern**: `useState` for fields/loading, `useAuth()` for login/register, toast feedback, redirect on success
- **Localized UI**: use `useLocale()` for labels, validation, and helper text
- **Post-register routing**: register page fetches tenant list and prefers first tenant dashboard when available

## Dependencies

### Internal

- `../../lib/context/auth.tsx` — auth actions and auth state
- `../../lib/api.ts` — `tenantApi.list()` used after registration
- `../../lib/context/locale-context.tsx` — translation hook
- `../../components/PreferenceDock.tsx` — locale/theme dock in layout
- `../../lib/ui/button.tsx`, `input.tsx`, `label.tsx` — form primitives

### External

| Package           | Purpose                   |
| ----------------- | ------------------------- |
| `next/link`       | login/register/home links |
| `next/navigation` | `useRouter()` redirects   |
| `sonner`          | auth feedback toasts      |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
