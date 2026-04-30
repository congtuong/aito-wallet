<!-- Parent: ../../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# (auth) Route Group — Authentication Pages

## Purpose

Route group for unauthenticated pages (login and registration). Uses a centered card layout with the CourtPay logo, providing a clean auth experience separate from the main app layout.

## Key Files

| File                | Description                                                                                                                                                                                                          |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout.tsx`        | Auth layout — Server Component that renders a centered layout with gradient background, CourtPay logo linking to `/`, and a card container for child content. No sidebar or navigation. Max width 448px (`max-w-md`) |
| `login/page.tsx`    | Login page — email/password form, calls `useAuth().login()`, shows error toast on failure, redirects to `/` on success. Link to register page                                                                        |
| `register/page.tsx` | Registration page — name/email/phone(optional)/password form, calls `useAuth().register()`, shows error toast on failure, redirects to `/` on success. Link to login page                                            |

## Subdirectories

_None_

## For AI Agents

### Working In This Directory

- `layout.tsx` is a Server Component (no `'use client'`) — it only renders static layout markup
- Login and register pages are Client Components because they use `useAuth()` and form state
- The auth layout does NOT include the `AuthProvider` — it is provided by the root `app/layout.tsx`
- Both auth pages follow the same pattern: form with loading state, try/catch API call, toast for feedback, router.push on success
- Error messages from the backend are displayed via `toast.error()` — the backend returns error text in the response body
- Auth pages should NOT have sidebar or navigation — they use the minimal centered layout

### Testing Requirements

- Test login form submission with valid credentials redirects to `/`
- Test login form shows error toast with invalid credentials
- Test register form submission creates account and redirects to `/`
- Test register form validates required fields (name, email, password)
- Test that layout renders logo link back to home page

### Common Patterns

- **Auth form pattern**: `useState` for form fields and loading, `useAuth()` for `login`/`register`, `toast` for feedback, `router.push('/')` on success
- **Error display**: `catch` block calls `toast.error()` with user-friendly message
- **Layout isolation**: Auth pages use a different visual layout than the main app — no sidebar, centered card

## Dependencies

### Internal

- `../../lib/auth.tsx` — `useAuth()` hook providing `login()` and `register()` methods
- `../../components/ui/button.tsx` — Submit buttons
- `../../components/ui/input.tsx` — Form inputs
- `../../components/ui/label.tsx` — Form labels
- `../../components/ui/card.tsx` — Card container (potential future use)

### External

| Package           | Purpose                                 |
| ----------------- | --------------------------------------- |
| `next/link`       | Navigation links between login/register |
| `next/navigation` | `useRouter()` for post-auth redirect    |
| `sonner`          | Toast notifications                     |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
