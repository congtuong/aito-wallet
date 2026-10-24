# Phase 03 — Frontend LinkTelegramStep Component

## Context

Three onboarding entry paths converge on a single post-membership state:
the user is authenticated and has `TenantMember` for a tenant. We need a
universal last step that prompts the user to link their Telegram account
for event pings. The component is the same regardless of entry path
(register form, QR wizard, future flows).

The component must:

1. Detect if already linked → show "✓ Telegram linked" close button
2. Detect if not linked → show "Yes / Skip" buttons, "Yes" opens deep-link
3. After deep-link opens, poll `/api/me/telegram-link` until linked, then redirect

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/components/onboarding/LinkTelegramStep.tsx` | Create | The component |
| `frontend/lib/api.ts` | Modify | Add `telegramApi.mintSignupToken()` and `telegramApi.getMyLink()` |
| `frontend/app/(app)/join/qr/page.tsx` | Modify | Append `<LinkTelegramStep />` after `handleClaimSuccess` (current line 66-74) |
| `frontend/app/(app)/join/page.tsx` | Modify | Append `<LinkTelegramStep />` after invite-code join success |
| `frontend/lib/context/locale-context.tsx` | Modify | Add 5-6 new locale keys (`onboarding.telegram.*`) |

## Component Behavior

### Props

```typescript
interface LinkTelegramStepProps {
  tenantId: string;
  onComplete: () => void;  // called on Skip or already-linked
  onLinked: () => void;    // called when polling confirms linked=true
}
```

### State machine

```
mounted
  ↓
GET /api/me/telegram-link?tenant_id={tid}
  ↓
  ├── linked=true → render "✓ Telegram linked" card, button "Continue" → onComplete
  └── linked=false → render "Link your Telegram?" card with Yes / Skip buttons
                          ↓ Yes
                          POST /api/onboarding/telegram-signup-token → { deep_link, token }
                          window.location.href = deep_link  (or window.open on mobile)
                          start polling GET /api/me/telegram-link every 1.5s
                            ↓ linked=true → onLinked() (parent router.push("/t/<tid>"))
                            ↓ 20 attempts (30s) timeout → "still linking?" message
                          ↓ Skip
                          onComplete()
```

### Component sketch

```tsx
"use client";

import { useEffect, useState } from "react";
import { Bot, ExternalLink, Loader2, X } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/lib/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/lib/ui/card";
import { telegramApi } from "@/lib/api";
import { useLocale } from "@/lib/context/locale-context";

type Status = "loading" | "ready" | "already_linked" | "polling" | "timeout";

interface Props {
  tenantId: string;
  onComplete: () => void;
  onLinked?: () => void;
}

export function LinkTelegramStep({ tenantId, onComplete, onLinked }: Props) {
  const { t } = useLocale();
  const [status, setStatus] = useState<Status>("loading");

  // Initial state: am I already linked?
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { linked } = await telegramApi.getMyLink(tenantId);
        if (cancelled) return;
        setStatus(linked ? "already_linked" : "ready");
      } catch {
        if (!cancelled) setStatus("ready");  // fall through, let user try
      }
    })();
    return () => { cancelled = true; };
  }, [tenantId]);

  async function handleYes() {
    try {
      const { deep_link } = await telegramApi.mintSignupToken(tenantId);
      window.open(deep_link, "_blank", "noopener");
      setStatus("polling");
      // ...poll loop, 1.5s × 20
    } catch (err) {
      toast.error(t("onboarding.telegram.mintFailed"));
    }
  }

  if (status === "loading") return <Card>...</Card>;
  if (status === "already_linked") return <Card>✓ Telegram linked, Continue → onComplete</Card>;
  if (status === "ready") return <Card>Link your Telegram? [Yes] [Skip]</Card>;
  if (status === "polling") return <Card><Loader2 /> Waiting for Telegram app...</Card>;
  if (status === "timeout") return <Card>Still linking? Tap the link in your Telegram app again.</Card>;
}
```

### Polling loop

```typescript
async function pollUntilLinked(tenantId: string, attempts = 20): Promise<boolean> {
  for (let i = 0; i < attempts; i++) {
    await new Promise((r) => setTimeout(r, 1500));
    try {
      const { linked } = await telegramApi.getMyLink(tenantId);
      if (linked) return true;
    } catch {
      // ignore transient
    }
  }
  return false;
}
```

## API additions — `frontend/lib/api.ts`

```typescript
export const telegramApi = {
  async mintSignupToken(tenantId: string): Promise<{ token: string; deep_link: string; bot_username: string }> {
    const res = await request("/api/onboarding/telegram-signup-token", {
      method: "POST",
      body: JSON.stringify({ tenant_id: tenantId }),
    });
    if (!res.ok) throw new Error(`mintSignupToken failed: ${res.status}`);
    return res.json();
  },

  async getMyLink(tenantId: string): Promise<{ linked: boolean; telegram_user_id?: string }> {
    const res = await request(`/api/me/telegram-link?tenant_id=${encodeURIComponent(tenantId)}`);
    if (!res.ok) throw new Error(`getMyLink failed: ${res.status}`);
    return res.json();
  },
};
```

## Integration Points

Two existing flows converge on a user-with-tenant-membership state — both need the step.

### `frontend/app/(app)/join/qr/page.tsx` — QR scan claim

Confirmed in current code (line 66-74): after `useAuth().saveSession(authResponse)` succeeds in `handleClaimSuccess`, the page pushes straight to `/t/${tenantId}`. Replace that push with a conditional render of the step:

```tsx
async function handleClaimSuccess(res: Awaited<ReturnType<typeof joinApi.claim>>) {
  try {
    await saveSession(res);
  } catch (err) {
    console.error("saveSession failed", err);
  }
  toast.success(t("join.qr.success"));
  setShowLinkStep(true);  // new state, default false
}

// In CardContent, after the step==="email" branch:
{showLinkStep && (
  <LinkTelegramStep
    tenantId={tenantId}
    onComplete={() => router.push(`/t/${tenantId}`)}
    onLinked={() => router.push(`/t/${tenantId}`)}
  />
)}
```

### `frontend/app/(app)/join/page.tsx` — invite-code join

Find the success handler (search for `joinApi.join` or `router.push(\`/t/\${`)` — confirm exact line). After successful invite-code join, do the same: `setShowLinkStep(true)` and render `<LinkTelegramStep />` instead of the immediate `/t/{tid}` push.

### Skipped (no tenant context yet)

- **`frontend/app/(auth)/register/page.tsx`** — register creates a user but no tenant membership. Linking telegram requires a tenant (the JWT carries `tid`). Out of scope; user reaches a tenant via `/init` or one of the join flows, where the step appears.
- **`frontend/app/(app)/init/page.tsx`** — could show the step for users who already have tenants but no link, but adds prompt-fatigue for users who intentionally don't want telegram. Defer; document as a follow-up.

## Locale keys (add to `lib/context/locale-context.tsx`)

```typescript
"onboarding.telegram.title": "Link your Telegram?",
"onboarding.telegram.subtitle": "Get event pings in DM.",
"onboarding.telegram.yes": "Yes, link my Telegram",
"onboarding.telegram.skip": "Skip for now",
"onboarding.telegram.polling": "Waiting for Telegram app…",
"onboarding.telegram.timeout": "Still linking? Tap the link in your Telegram app again.",
"onboarding.telegram.alreadyLinkedTitle": "Telegram linked ✓",
"onboarding.telegram.alreadyLinkedDescription": "You'll get event pings in DM.",
"onboarding.telegram.continue": "Continue",
"onboarding.telegram.mintFailed": "Couldn't start linking. Try again.",
```

Vietnamese translations in the same file (use existing translation style).

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend

# 1. Type check
bun run typecheck

# 2. Component unit test (add to existing test pattern)
bun test components/onboarding/LinkTelegramStep.test.tsx

# 3. Manual:
#    a) Register new user → see LinkTelegramStep → tap Skip → land on dashboard
#    b) Re-register or login as same user → see "already linked" card → Continue
#    c) Register new user → tap Yes → app switches to Telegram → bot replies "Linked" → app returns to web → polling resolves → land on dashboard
```

## Edge cases the component must handle

| Case | Expected |
|---|---|
| Already linked (re-register same email) | Show "✓ linked" card, no polling |
| Yes tap → deep-link fails to open (popup blocked) | Fallback: show the URL with a copy button |
| Yes tap → 5min JWT expires while polling | Show timeout card with "Retry" button (mints fresh) |
| Page closed mid-polling | Polling stops via cleanup; user resumes to dashboard without link |
| Bot never receives the link (user opens Telegram but doesn't tap Start) | 30s timeout → user sees "still linking?" message |

## Out of scope for this phase

- Integration with the bot-side handler (Phase 02)
- Telegram Mini App in-app linking (no TG Web App URL detection in this version)
