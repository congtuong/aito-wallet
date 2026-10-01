# Phase 02 — Generic Step Components

## Context

The QR wizard today has five step components (`QrPhoneStep`,
`QrTenantPickerStep`, `QrPinStep`, `QrConfirmStep`, `QrEmailStep`).
Replace them with five generic step components that work for both QR and
invite entry modes. The invite path skips phone lookup but otherwise
flows through the same steps.

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/components/onboarding/IdentityStep.tsx` | Create | Phone (QR) or invite-code entry |
| `frontend/components/onboarding/TenantPickerStep.tsx` | Create | Multi-tenant picker |
| `frontend/components/onboarding/PinStep.tsx` | Create | PIN gate |
| `frontend/components/onboarding/ConfirmStep.tsx` | Create | Confirm claim |
| `frontend/components/onboarding/EmailStep.tsx` | Create | New-user email/password |
| `frontend/components/onboarding/qr/QrPhoneStep.tsx` | Delete | — |
| `frontend/components/onboarding/qr/QrTenantPickerStep.tsx` | Delete | — |
| `frontend/components/onboarding/qr/QrPinStep.tsx` | Delete | — |
| `frontend/components/onboarding/qr/QrConfirmStep.tsx` | Delete | — |
| `frontend/components/onboarding/qr/QrEmailStep.tsx` | Delete | — |

Note: keeping path `components/onboarding/qr/` so the redirect stub at
`/join/qr` keeps a graceful 404 fallback until cleanup. Actually, the
redirect stub replaces the page; the components/join/ directory becomes
empty after this phase and can be removed in a separate cleanup commit.

## Component Sketch

### `IdentityStep`

```tsx
"use client";
import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { onboardingApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

interface Props {
  entry: "qr" | "invite";
  shareToken?: string;
  tenantId?: string;
  inviteCode?: string;
  onMatches: (matches: JoinMatch[]) => void;
  onError: (msg: string) => void;
}

export function IdentityStep(props: Props) {
  const { t } = useLocale();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState(props.inviteCode ?? "");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (props.entry === "qr") {
        const { matches } = await onboardingApi.checkPhone(
          phone, props.tenantId!, props.shareToken!,
        );
        props.onMatches(matches);
      } else {
        // invite path: server-side lookup returns single match
        const { match } = await onboardingApi.lookupInvite(code);
        props.onMatches(match ? [match] : []);
      }
    } catch (err) {
      props.onError(err instanceof Error ? err.message : "lookup failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {props.entry === "qr" ? (
        <>
          <label htmlFor="phone" className="text-sm font-medium">
            {t("onboarding.phone.label")}
          </label>
          <Input
            id="phone"
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder={t("onboarding.phone.placeholder")}
            required
          />
        </>
      ) : (
        <>
          <label htmlFor="code" className="text-sm font-medium">
            {t("onboarding.invite.label")}
          </label>
          <Input
            id="code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder={t("onboarding.invite.placeholder")}
            required
          />
        </>
      )}
      <Button type="submit" disabled={submitting} className="w-full">
        {t("onboarding.continue")}
      </Button>
    </form>
  );
}
```

### `TenantPickerStep`, `PinStep`, `ConfirmStep`, `EmailStep`

Mostly extracted from the existing `Qr*Step` components, but:

- `TenantPickerStep`: takes `matches: JoinMatch[]` (already in domain shape, not QR-specific).
- `PinStep`: same PIN gate, props identical to `QrPinStep`.
- `ConfirmStep`: shows "Claim profile for {Name} in {Tenant}?". Identical to `QrConfirmStep`.
- `EmailStep`: identical to `QrEmailStep`.

These are direct extractions. No logic change. Just the rename + namespace.

## Backward-compat Trick

Keep `components/join/qr/Qr*Step.tsx` files as thin re-exports for one
release, so any in-progress code (other agents' branches) doesn't break
on import path. Delete in a follow-up commit after this plan ships.

```tsx
// frontend/components/join/qr/QrPhoneStep.tsx (kept as shim)
export { IdentityStep as QrPhoneStep } from "@/components/onboarding/IdentityStep";
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend
bun run typecheck
bun test components/onboarding  # new tests for each step
```

## Edge cases the new components must handle

| Case | Expected |
|---|---|
| `IdentityStep` with empty phone | Validation error inline |
| `IdentityStep` server returns no matches | Page-level redirect to `/register?return=…` |
| `TenantPickerStep` with 0 matches | Should never reach; guard at page level |
| `PinStep` wrong PIN | Inline error, allow retry, no step change |
| `PinStep` correct PIN | Step change to `confirm`, no modal flash |
| `ConfirmStep` cancel | Returns to `identity` |
| `EmailStep` validation fails (short password) | Inline error |
| `EmailStep` claim succeeds | Step change to `link_telegram` (Phase 03) |

## Out of scope for this phase

- `LinkTelegramStep` (Phase 03)
- i18n module (Phase 04) — components reference `t("onboarding.*")` keys that don't exist yet; tests skip until Phase 04
- Tests (Phase 05)
- API rename (Phase 04) — for now, keep using `joinApi`
