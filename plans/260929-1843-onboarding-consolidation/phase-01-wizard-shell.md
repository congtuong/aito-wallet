# Phase 01 — Redirect Stubs + Wizard Shell

## Context

Build the new `/onboard` page shell with entry detection, and convert the
two old pages into redirect stubs. The new shell renders the step machine
scaffold; the actual step components are wired in Phase 02.

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/app/(public)/onboard/page.tsx` | Create | New wizard shell |
| `frontend/app/(app)/join/page.tsx` | Replace | Becomes redirect stub |
| `frontend/app/(app)/join/qr/page.tsx` | Replace | Becomes redirect stub |

## Implementation

### `frontend/app/(public)/onboard/page.tsx`

```tsx
"use client";

import { useState, useMemo } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/lib/ui/card";
import { useLocale } from "@/lib/context/locale-context";
import { useAuth } from "@/lib/context/auth";
import { onboardingApi } from "@/lib/api";

import { IdentityStep } from "@/components/onboarding/IdentityStep";
import { TenantPickerStep } from "@/components/onboarding/TenantPickerStep";
import { PinStep } from "@/components/onboarding/PinStep";
import { ConfirmStep } from "@/components/onboarding/ConfirmStep";
import { EmailStep } from "@/components/onboarding/EmailStep";
import { LinkTelegramStep } from "@/components/onboarding/LinkTelegramStep";

type Step =
  | "identity" | "tenant_picker" | "pin" | "confirm"
  | "email" | "link_telegram";

type EntryMode = "qr" | "invite";

interface State {
  step: Step;
  entry: EntryMode;
  shareToken?: string;       // QR path only
  tenantId?: string;         // QR path only (locked after tenant picked)
  inviteCode?: string;       // invite path only
  matches?: JoinMatch[];     // QR path only, after phone lookup
  selectedMatch?: JoinMatch;
  pinVerified?: boolean;
}

export default function OnboardPage() {
  const params = useSearchParams();
  const router = useRouter();
  const { t } = useLocale();
  const { saveSession } = useAuth();

  // Entry detection
  const entry: EntryMode | null = useMemo(() => {
    if (params.get("t") && params.get("tid")) return "qr";
    if (params.get("code")) return "invite";
    return null;
  }, [params]);

  const [state, setState] = useState<State>({
    step: "identity",
    entry: entry ?? "qr",
    shareToken: params.get("t") ?? undefined,
    tenantId: params.get("tid") ?? undefined,
    inviteCode: params.get("code") ?? undefined,
  });

  if (!entry) {
    // No params → redirect to /register
    router.replace("/register");
    return null;
  }

  async function handleClaimSuccess(res: Awaited<ReturnType<typeof onboardingApi.claim>>) {
    try { await saveSession(res); } catch (err) { console.error(err); }
    setState((s) => ({ ...s, step: "link_telegram" }));
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
      <Card className="w-full max-w-md shadow-lg">
        <CardHeader>
          <CardTitle className="text-2xl font-bold text-center">
            {t(`onboarding.title.${state.entry}`)}
          </CardTitle>
          <CardDescription className="text-center">
            {t(`onboarding.subtitle.${state.entry}`)}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {state.step === "identity" && (
            <IdentityStep
              entry={state.entry}
              shareToken={state.shareToken}
              tenantId={state.tenantId}
              inviteCode={state.inviteCode}
              onMatches={(matches) => {
                if (entry === "invite") {
                  // invite path: no matches, just one tenant
                  setState((s) => ({ ...s, matches, step: matches[0]?.has_pin ? "pin" : "confirm", selectedMatch: matches[0] }));
                  return;
                }
                if (matches.length === 0) {
                  router.push(`/register?return=/onboard?t=${state.shareToken}&tid=${state.tenantId}`);
                  return;
                }
                if (matches.length === 1) {
                  setState((s) => ({
                    ...s,
                    matches,
                    selectedMatch: matches[0],
                    tenantId: matches[0].tenant_id,
                    step: matches[0].has_pin ? "pin" : "confirm",
                  }));
                  return;
                }
                setState((s) => ({ ...s, matches, step: "tenant_picker" }));
              }}
              onError={(msg) => toast.error(msg)}
            />
          )}

          {state.step === "tenant_picker" && state.matches && (
            <TenantPickerStep
              matches={state.matches}
              onPick={(m) => setState((s) => ({
                ...s,
                selectedMatch: m,
                tenantId: m.tenant_id,
                step: m.has_pin ? "pin" : "confirm",
              }))}
              onBack={() => setState((s) => ({ ...s, step: "identity" }))}
            />
          )}

          {state.step === "pin" && state.selectedMatch && (
            <PinStep
              shareToken={state.shareToken}
              tenantId={state.tenantId!}
              memberId={state.selectedMatch.member_id}
              onVerified={() => setState((s) => ({ ...s, pinVerified: true, step: "confirm" }))}
              onError={(msg) => toast.error(msg)}
              onBack={() => setState((s) => ({ ...s, step: state.matches && state.matches.length > 1 ? "tenant_picker" : "identity" }))}
            />
          )}

          {state.step === "confirm" && state.selectedMatch && (
            <ConfirmStep
              match={state.selectedMatch}
              onConfirm={() => setState((s) => ({
                ...s,
                // existing user → skip EmailStep; new user → EmailStep
                step: state.selectedMatch?.is_existing ? "link_telegram" : "email",
              }))}
              onCancel={() => setState((s) => ({ ...s, step: "identity" }))}
            />
          )}

          {state.step === "email" && state.selectedMatch && (
            <EmailStep
              shareToken={state.shareToken}
              tenantId={state.tenantId!}
              memberId={state.selectedMatch.member_id}
              requiresPin={state.selectedMatch.has_pin}
              pinVerified={!!state.pinVerified}
              onSuccess={handleClaimSuccess}
              onError={(msg) => toast.error(msg)}
              onBack={() => setState((s) => ({ ...s, step: "confirm" }))}
            />
          )}

          {state.step === "link_telegram" && (
            <LinkTelegramStep
              tenantId={state.tenantId!}
              onComplete={() => router.push(`/t/${state.tenantId}`)}
              onLinked={() => router.push(`/t/${state.tenantId}`)}
            />
          )}
        </CardContent>
      </Card>
    </div>
  );
}
```

### Redirect stubs

`frontend/app/(app)/join/page.tsx`:

```tsx
import { redirect } from "next/navigation";

export default function JoinPageLegacy() {
  // Preserve params by reading from headers; simplest: redirect to /onboard?code=…
  redirect("/onboard");
}
```

`frontend/app/(app)/join/qr/page.tsx`:

```tsx
import { redirect } from "next/navigation";

export default function JoinQrLegacy() {
  redirect("/onboard");
}
```

> Caveat: Next.js `redirect()` doesn't preserve query params automatically. For full
> backward compat, use middleware or a thin client wrapper that reads
> `useSearchParams()` then calls `router.replace()`. Phase 05 tests catch this.

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend
bun run typecheck

# Manual:
# 1. Visit /onboard?t=fake&tid=fake → wizard renders
# 2. Visit /onboard (no params) → redirects to /register
# 3. Visit /join?code=ABC → redirects to /onboard (params preserved if middleware)
# 4. Visit /join/qr?t=fake&tid=fake → redirects to /onboard
```

## Edge cases

| Case | Expected |
|---|---|
| `/onboard` (no params) | Redirects to `/register` |
| `/onboard?t=x&tid=y` | Wizard renders, entry="qr", step="identity" |
| `/onboard?code=X` | Wizard renders, entry="invite", step="identity" (calls check-invite) |
| `/join?code=ABC` | Redirects to `/onboard?code=ABC` (after Phase 02 wiring) |
| `/join/qr?t=x&tid=y` | Redirects to `/onboard?t=x&tid=y` |
| Both `?t=…` AND `?code=…` | QR wins (first checked) |

## Out of scope for this phase

- Step components themselves (Phase 02)
- `LinkTelegramStep` (Phase 03)
- i18n module (Phase 04)
- API rename (Phase 04)
- Tests (Phase 05)
