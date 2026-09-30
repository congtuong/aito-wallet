# Phase 04 — i18n Cleanup + API Rename

## Context

The existing `join-qr.ts` i18n module carries the QR-wizard copy. After
the wizard consolidates, those keys become `onboarding.*` and live in a
new module. The QR module gets deleted. The `joinApi` client gets renamed
to `onboardingApi` for consistency with the new module name.

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/lib/i18n/locales/en/onboarding.ts` | Create | Unified wizard copy |
| `frontend/lib/i18n/locales/vi/onboarding.ts` | Create | Vietnamese |
| `frontend/lib/i18n/locales/en/join-qr.ts` | Delete | Migrated to onboarding.ts |
| `frontend/lib/i18n/locales/vi/join-qr.ts` | Delete | Migrated to onboarding.ts |
| `frontend/lib/i18n/locales/en/index.ts` | Modify | Drop join-qr export, add onboarding |
| `frontend/lib/i18n/locales/vi/index.ts` | Modify | Drop join-qr export, add onboarding |
| `frontend/lib/api.ts` | Modify | Rename `joinApi` → `onboardingApi`; same backend paths |

## i18n Module — `frontend/lib/i18n/locales/en/onboarding.ts`

```typescript
const onboarding = {
  // Top-level page titles per entry mode
  "onboarding.title.qr": "Join your club",
  "onboarding.title.invite": "Join with invite code",
  "onboarding.subtitle.qr": "We need a few details to set you up.",
  "onboarding.subtitle.invite": "Enter your invite code to continue.",

  // Identity step
  "onboarding.phone.label": "Phone number",
  "onboarding.phone.placeholder": "+84 9xx xxx xxx",
  "onboarding.invite.label": "Invite code",
  "onboarding.invite.placeholder": "Enter the code you received",
  "onboarding.continue": "Continue",

  // Tenant picker
  "onboarding.tenantPicker.title": "Pick your group",
  "onboarding.tenantPicker.subtitle": "We found you in multiple groups.",

  // Pin
  "onboarding.pin.label": "4-digit PIN",
  "onboarding.pin.invalid": "Wrong PIN. Try again.",

  // Confirm
  "onboarding.confirm.title": "Claim profile?",
  "onboarding.confirm.body": "Claim profile for {name} in {tenant}?",
  "onboarding.confirm.yes": "Yes, claim",
  "onboarding.confirm.no": "Cancel",

  // Email
  "onboarding.email.title": "Set up your account",
  "onboarding.email.subtitle": "Email and password for sign-in.",
  "onboarding.email.invalidEmail": "Invalid email.",
  "onboarding.email.passwordMin": "Password must be at least 6 characters.",

  // Link Telegram — see Phase 03 for full key list
  // (already in onboarding.ts from Phase 03)

  // Errors
  "onboarding.error.network": "Network error. Try again.",
  "onboarding.error.phoneNotFound": "No profile found. Create a new account.",
};

export default onboarding;
export type OnboardingKeys = typeof onboarding;
```

Vietnamese translations live in `vi/onboarding.ts` with the same shape.

## Migration of existing `join-qr.ts` keys

| Old key (`join-qr.ts`) | New key (`onboarding.ts`) |
|---|---|
| `join.qr.title` | `onboarding.title.qr` |
| `join.qr.subtitle` | `onboarding.subtitle.qr` |
| `join.qr.success` | (drop — toast handled inline) |
| `join.qr.invalidLink` | `onboarding.error.invalidLink` |
| `join.qr.invalidLinkHelp` | (combined into `error.invalidLink`) |
| `join.qr.phone.label` | `onboarding.phone.label` |
| `join.qr.phone.placeholder` | `onboarding.phone.placeholder` |
| ... | ... |

(All 30-odd keys migrate. The mapping is mechanical; Phase 05 tests catch
stragglers.)

## `index.ts` updates

`frontend/lib/i18n/locales/en/index.ts` (and `vi/index.ts`):

```typescript
// Before
import joinQr from "./join-qr";
export const en = {
  // ...
  "join-qr": joinQr,
  // ...
};

// After
import onboarding from "./onboarding";
export const en = {
  // ...
  onboarding,
  // ...
};
```

## API rename — `frontend/lib/api.ts`

```typescript
// Before
export const joinApi = {
  async checkPhone(phone: string, tenantId: string, shareToken: string) { ... },
  async verifyPin(...) { ... },
  async lookupInvite(...) { ... },
  async claim(...) { ... },
};

// After
export const onboardingApi = {
  async checkPhone(phone: string, tenantId: string, shareToken: string) { ... },
  async verifyPin(...) { ... },
  async lookupInvite(...) { ... },
  async claim(...) { ... },
};

// Backward-compat shim — remove in follow-up commit
export const joinApi = onboardingApi;
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend
bun run typecheck

# Search for stale imports
rg "join-qr" --type ts --type tsx
rg "joinApi\." --type ts --type tsx

# Both should return no results (or only the shim re-export).
```

## Edge cases

| Case | Expected |
|---|---|
| Component still imports `joinApi` | Resolves via re-export shim; no breakage |
| Component still uses `t("join.qr.title")` | Returns undefined; renders empty (visual bug) — caught by Phase 05 tests |
| Stale `join-qr` module reference in `index.ts` | TypeScript error at compile time; caught by `bun run typecheck` |

## Out of scope

- Removing `joinApi` re-export shim (follow-up commit after this plan ships)
- Translating Vietnamese strings — copy/paste from existing `join-qr.ts` and adjust phrasing
- Adding more languages
- Centralizing onboarding error messages (some are still inline; out of scope)
