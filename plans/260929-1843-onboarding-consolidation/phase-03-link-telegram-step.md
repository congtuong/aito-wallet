# Phase 03 — LinkTelegram Terminal Step

## Context

The original `260929-1837-telegram-onboarding-link` plan added a
`LinkTelegramStep` that gets inserted into both QR and invite flows. With
the wizard consolidated, there's only **one** insertion point — the
terminal step of `/onboard` — and this phase delivers that single
component.

The backend and bot work from `260929-177` Phases 01 + 02 is a
prerequisite: this step calls `POST /api/onboarding/telegram-signup-token`
and polls `GET /api/me/telegram-link?tenant_id=…`.

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/components/onboarding/LinkTelegramStep.tsx` | Create | Terminal step component |
| `frontend/lib/api.ts` | Modify | Add `telegramApi.mintSignupToken()` and `telegramApi.getMyLink()` |
| `frontend/lib/context/locale-context.tsx` (or new i18n module) | Modify | Add locale keys |

## Component Behavior

### Props

```tsx
interface Props {
  tenantId: string;
  onComplete: () => void;   // Skip button
  onLinked: () => void;     // Polling resolves linked=true
}
```

### State machine

```
mounted → loading (GET /me/telegram-link)
  ├─ linked=true  → render "✓ Telegram linked" card, Continue button → onComplete
  └─ linked=false → render "Link your Telegram?" card with Yes / Skip
                     ↓ Yes
                     POST /api/onboarding/telegram-signup-token → { deep_link }
                     window.open(deep_link) (or location.href on mobile)
                     start polling GET /me/telegram-link every 1.5s × 20
                       ├─ linked=true → onLinked
                       └─ 20 attempts timeout → render "Still linking?" card with Retry
                     ↓ Skip
                     onComplete()
```

### Component Sketch

```tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { Bot, ExternalLink, Loader2, RotateCw, Check } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/lib/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/lib/ui/card";
import { telegramApi } from "@/lib/api";
import { useLocale } from "@/lib/context/locale-context";

type Status = "loading" | "ready" | "polling" | "linked" | "timeout";

interface Props {
  tenantId: string;
  onComplete: () => void;
  onLinked: () => void;
}

export function LinkTelegramStep({ tenantId, onComplete, onLinked }: Props) {
  const { t } = useLocale();
  const [status, setStatus] = useState<Status>("loading");
  const cancelledRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { linked } = await telegramApi.getMyLink(tenantId);
        if (cancelled) return;
        setStatus(linked ? "linked" : "ready");
      } catch {
        if (!cancelled) setStatus("ready");
      }
    })();
    return () => { cancelled = true; };
  }, [tenantId]);

  async function handleYes() {
    setStatus("polling");
    try {
      const { deep_link } = await telegramApi.mintSignupToken(tenantId);
      // Mobile: location.href opens Telegram app directly.
      // Desktop: window.open for new tab; user copies to phone.
      if (/Mobi|Android/i.test(navigator.userAgent)) {
        window.location.href = deep_link;
      } else {
        window.open(deep_link, "_blank", "noopener");
      }

      // Poll for linkage.
      for (let i = 0; i < 20; i++) {
        if (cancelledRef.current) return;
        await new Promise((r) => setTimeout(r, 1500));
        try {
          const { linked } = await telegramApi.getMyLink(tenantId);
          if (linked) {
            setStatus("linked");
            toast.success(t("onboarding.telegram.linkedToast"));
            setTimeout(onLinked, 600);  // brief pause so user sees toast
            return;
          }
        } catch { /* ignore transient */ }
      }
      setStatus("timeout");
    } catch (err) {
      toast.error(t("onboarding.telegram.mintFailed"));
      setStatus("ready");
    }
  }

  function handleRetry() {
    setStatus("ready");
  }

  // ...renders one of 4 cards based on status
}
```

### Card Renders

```tsx
if (status === "loading") {
  return (
    <Card>
      <CardContent className="py-10 flex justify-center">
        <Loader2 className="animate-spin" />
      </CardContent>
    </Card>
  );
}

if (status === "linked") {
  return (
    <Card>
      <CardHeader>
        <div className="mx-auto w-12 h-12 rounded-full bg-green-100 flex items-center justify-center text-green-700">
          <Check size={28} />
        </div>
        <CardTitle className="text-center">{t("onboarding.telegram.alreadyLinkedTitle")}</CardTitle>
        <CardDescription className="text-center">
          {t("onboarding.telegram.alreadyLinkedDescription")}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Button className="w-full" onClick={onComplete}>
          {t("onboarding.telegram.continue")}
        </Button>
      </CardContent>
    </Card>
  );
}

if (status === "ready") {
  return (
    <Card>
      <CardHeader>
        <div className="mx-auto w-12 h-12 rounded-full bg-blue-100 flex items-center justify-center text-blue-700">
          <Bot size={28} />
        </div>
        <CardTitle className="text-center">{t("onboarding.telegram.title")}</CardTitle>
        <CardDescription className="text-center">
          {t("onboarding.telegram.subtitle")}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        <Button className="w-full" onClick={handleYes}>
          <ExternalLink className="mr-2" size={16} />
          {t("onboarding.telegram.yes")}
        </Button>
        <Button variant="ghost" className="w-full" onClick={onComplete}>
          {t("onboarding.telegram.skip")}
        </Button>
      </CardContent>
    </Card>
  );
}

if (status === "polling") {
  return (
    <Card>
      <CardContent className="py-10 flex flex-col items-center gap-3">
        <Loader2 className="animate-spin text-blue-600" />
        <p className="text-sm text-muted-foreground">
          {t("onboarding.telegram.polling")}
        </p>
      </CardContent>
    </Card>
  );
}

// timeout
return (
  <Card>
    <CardHeader>
      <CardTitle className="text-center">{t("onboarding.telegram.timeoutTitle")}</CardTitle>
      <CardDescription className="text-center">
        {t("onboarding.telegram.timeout")}
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-2">
      <Button className="w-full" onClick={handleRetry}>
        <RotateCw className="mr-2" size={16} />
        {t("onboarding.telegram.retry")}
      </Button>
      <Button variant="ghost" className="w-full" onClick={onComplete}>
        {t("onboarding.telegram.skip")}
      </Button>
    </CardContent>
  </Card>
);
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

## Locale keys

Add to `frontend/lib/i18n/locales/{en,vi}/onboarding.ts`:

```typescript
"onboarding.telegram.title": "Link your Telegram?",
"onboarding.telegram.subtitle": "Get event pings in DM.",
"onboarding.telegram.yes": "Yes, link my Telegram",
"onboarding.telegram.skip": "Skip for now",
"onboarding.telegram.polling": "Waiting for Telegram app…",
"onboarding.telegram.mintFailed": "Couldn't start linking. Try again.",
"onboarding.telegram.linkedToast": "Telegram linked ✓",
"onboarding.telegram.alreadyLinkedTitle": "Telegram linked",
"onboarding.telegram.alreadyLinkedDescription": "You'll get event pings in DM.",
"onboarding.telegram.continue": "Continue",
"onboarding.telegram.timeoutTitle": "Still linking?",
"onboarding.telegram.timeout": "Tap the link in your Telegram app to finish.",
"onboarding.telegram.retry": "Try again",
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend
bun run typecheck
bun test components/onboarding/LinkTelegramStep.test.tsx

# Manual:
# 1. Run /onboard?code=… end-to-end until "Link your Telegram?" appears.
# 2. Tap "Yes" → Telegram app opens deep-link.
# 3. Bot replies "✅ Linked!" → return to web → polling resolves → land on /t/{tid}.
# 4. Tap "Skip" → land on /t/{tid} immediately.
# 5. Re-run /onboard?code=… → see "✓ Telegram linked" card.
```

## Edge cases

| Case | Expected |
|---|---|
| Already linked (re-onboard) | Show "✓ linked" card immediately, no polling |
| Yes tap → deep-link fails to open (popup blocked) | Polling still runs; user can paste URL manually from server logs (dev) or contact admin (prod) |
| Yes tap → JWT expires while polling (5min) | Polling times out at 30s before JWT expires; user sees "Retry" card; retry mints a fresh token |
| Page closed mid-polling | Polling stops via cleanup; next mount re-checks status |
| Bot never receives the link (user opens Telegram but doesn't tap Start) | 30s polling timeout → "Still linking?" message with Retry |

## Out of scope

- Mini App shortcut (Telegram WebApp URL detection)
- Email reminder for users who skipped
- Polling via websocket/SSE
- Persisting "skip" decision across sessions (current behavior: prompt every time)
