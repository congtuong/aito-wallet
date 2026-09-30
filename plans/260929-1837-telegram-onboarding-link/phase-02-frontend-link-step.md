# Phase 02 — Frontend `LinkTelegramStep`

## Context

The bot-side consumption is in Phase 01. This phase is purely UI:
wire the existing `telegramApi.getLinkToken()` + `telegramApi.getStatus()`
(`frontend/lib/api.ts:944`) into a `LinkTelegramStep` component shown as
the terminal step of the unified `/onboard` wizard (built in the linked
consolidation plan).

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/components/onboarding/LinkTelegramStep.tsx` | Create | Terminal step component |
| `frontend/lib/i18n/locales/{en,vi}/onboarding.ts` | Modify | Add locale keys (built in linked plan's Phase 04) |

## Reuse

- `telegramApi.getLinkToken(tenantId)` → `{token, bot_username}` (already wired)
- `telegramApi.getStatus(tenantId)` → `{is_linked, telegram_user_id, telegram_chat_id}` (already wired)
- `agentsRequest` HTTP client for the agents service endpoints (already used in `telegramApi`)
- No new API client methods. No new i18n module — keys go in `onboarding.ts` from the linked consolidation.

## Component

```tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { Bot, ExternalLink, Loader2, RotateCw, Check } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { telegramApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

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
        const status = await telegramApi.getStatus(tenantId);
        if (cancelled) return;
        setStatus(status.is_linked ? "linked" : "ready");
      } catch {
        if (!cancelled) setStatus("ready");
      }
    })();
    return () => { cancelled = true; };
  }, [tenantId]);

  async function handleYes() {
    setStatus("polling");
    try {
      const { token, bot_username } = await telegramApi.getLinkToken(tenantId);
      const deep_link = `https://t.me/${bot_username}?start=${token}`;

      if (/Mobi|Android/i.test(navigator.userAgent)) {
        window.location.href = deep_link;
      } else {
        window.open(deep_link, "_blank", "noopener");
      }

      // Poll until is_linked=true (max 30s).
      for (let i = 0; i < 20; i++) {
        if (cancelledRef.current) return;
        await new Promise((r) => setTimeout(r, 1500));
        try {
          const status = await telegramApi.getStatus(tenantId);
          if (status.is_linked) {
            setStatus("linked");
            toast.success(t("onboarding.telegram.linkedToast"));
            setTimeout(onLinked, 600);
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

  if (status === "loading") return <Card>...</Card>;
  if (status === "linked")   return <Card>...already linked...</Card>;
  if (status === "ready")    return <Card>...Yes / Skip buttons...</Card>;
  if (status === "polling")  return <Card>...spinner...</Card>;
  return /* timeout */ <Card>...Retry...</Card>;
}
```

Renders match the design described in the linked consolidation plan's Phase 03.

## Locale keys (add to existing `onboarding.ts`)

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
bun test components/onboarding/__tests__/LinkTelegramStep.test.tsx

# Manual:
# - Complete /onboard?code=… → LinkTelegramStep renders
# - Tap Yes → deep-link opens Telegram
# - Bot replies "✅ Linked!" → polling resolves → land on /t/{tid}
# - Skip → land on /t/{tid}
```

## Edge cases

| Case | Expected |
|---|---|
| Already linked (re-onboard) | "✓ linked" card immediately, no polling |
| Yes tap → popup blocked | Polling still runs; user can paste URL manually |
| Yes tap → JWT expires while polling | 30s polling timeout before 1h token TTL; Retry mints fresh token |
| Page closed mid-polling | Polling stops via cleanup |
| Bot never receives the link | 30s timeout → "Still linking?" card with Retry |

## Out of scope

- Mini App shortcut
- Polling via websocket/SSE
- Persisting "skip" decision across sessions
