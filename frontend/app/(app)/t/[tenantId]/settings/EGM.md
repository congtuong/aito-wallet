# Settings

## Overview
The tenant settings page at `/t/{tenantId}/settings`. It is an accordion of
four sections — group metadata, AI provider configuration, Telegram
integration, and the danger zone — each rendered by a dedicated section view
component. The page loads the tenant and the member list up front because
several sections need to know the caller's role and whether the caller's own
member row already carries a PIN.

## Interface
- `SettingsPage` — default export; reads `tenantId` from `useParams` and
  owns the tenant, member, AI, and Telegram state.
- `MEMBERS_PAGE_SIZE` — the page size used for the member fetch (100). The
  list is paginated, so the caller's own row must be inside it for the
  "My PIN" card to know whether a PIN is set.
- `canManageTenantPin` — true when the caller's role is `owner` or `admin`.
- `currentTenantMember` — the caller's row in this tenant, resolved with
  `findCurrentTenantMember(members, user?.id)`.
- `refreshMembers()` — re-reads the member list after the caller changes
  their own PIN.
- `toggleSection(section)` — opens one accordion section, closing the other.
- `sectionProps` — the bundle of state and handlers passed to every section
  view.
- `aiSettings` / `selectedProvider` / `telegramStatus` — the AI and Telegram
  configuration state.

## Invariants
- `tenantId` comes from the route params and is required by every API call
  on the page.
- The tenant and the member list are fetched in parallel on mount.
- The "My PIN" card depends on the caller's row being in the fetched member
  page. Changing the PIN triggers `refreshMembers()` so the summary follows.
- `canManageTenantPin` is derived from the member role and gates the
  tenant-level PIN management. The page never trusts a client-side flag.
- The card animation only runs once the tenant is loaded and the auth state
  has settled, so the animation does not fire on a half-rendered card.
- The accordion holds at most one open section.

## Side Effects
- Calls `tenantApi.get(tenantId)` and `memberApi.list(tenantId, 1, MEMBERS_PAGE_SIZE)`.
- The section views (`SettingsGroupView`, `SettingsAiView`,
  `SettingsTelegramView`, `SettingsDangerView`) own their own mutations:
  group metadata, AI provider keys, the Telegram binding, and the
  destructive actions.
- Shows a toast when the tenant cannot be loaded.
- Runs a GSAP entrance animation for the header and the cards.

## Verification
- Run: `cd frontend && bun test`
