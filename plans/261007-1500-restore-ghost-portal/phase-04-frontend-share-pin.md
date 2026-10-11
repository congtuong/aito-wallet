---
phase: 4
title: Frontend /t/<id>/share/pin
status: draft
depends-on: [3]
---

# Phase 4 — Frontend `/t/<id>/share/pin`

## Goal

Re-introduce the PIN login page at `/t/<id>/share/pin`. Single PIN
input. Submit → `authApi.ghostLogin` → `router.push(/t/<id>/dashboard)`.
Toasts for error cases.

## TDD red

`frontend/app/(public)/t/[tenantId]/share/pin/__tests__/share-pin.test.tsx`:

- Renders PIN input with placeholder + label
- Submit 200 → calls `authApi.ghostLogin({ share_token, member_id, pin })`
  → `router.push(/t/<id>/dashboard)`
- 401 `invalid_pin` → toast "wrong PIN, try again" + stay on page
- 423 `locked` → toast "too many attempts, contact admin" + disable input
- 429 `rate_limited` → toast "slow down, try again in a minute"
- 400 `pin_required` → toast "this member has no PIN set, contact admin"
- 403 `archived` → toast "this member has been archived"
- Network error → toast "network error, please retry"
- Missing `share_token` → empty state "share link is invalid"

## TDD green

### `frontend/app/(public)/t/[tenantId]/share/pin/page.tsx`

Layout mirrors existing share landing (left brand panel + right form
rail). PIN-only field, 6-digit input mask. GSAP entrance + transitions
using the project's `useGsapContext` hook and motion tokens (mirrors
the `/register` 2-step wizard style for visual continuity).

```tsx
"use client";

import { useState, type FormEvent } from "react";
import { useRouter, useSearchParams, useParams } from "next/navigation";
import gsap from "gsap";
import { useGsapContext } from "@/lib/motion/gsap-context";
import { D, E, PRESETS, STAGGER } from "@/lib/motion/tokens";
import { useI18n } from "@/lib/i18n";
import { authApi } from "@/lib/api";
import { toast } from "@/lib/toast";

export default function SharePinPage() {
  const router = useRouter();
  const params = useParams<{ tenantId: string }>();
  const searchParams = useSearchParams();
  const t = useI18n();
  const shareToken = searchParams.get("share_token");

  const [pin, setPin] = useState("");
  const [memberId, setMemberId] = useState(searchParams.get("member_id") ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [locked, setLocked] = useState(false);

  // Entrance + per-field stagger + press feedback. Scope-bound so
  // selectors don't leak past this page.
  const formRef = useGsapContext((ctx) => {
    gsap.from(formRef.current, { opacity: 0, y: 8, duration: D.entrance, ease: E.expo });
    gsap.from("[data-pin-field]", {
      opacity: 0,
      y: 12,
      duration: D.base,
      ease: E.expo,
      stagger: STAGGER,
      delay: D.fast,
    });
    ctx.add("press", (target: Element) =>
      gsap.fromTo(target, { scale: 0.96 }, { ...PRESETS.PRESS, scale: 1 })
    );
  });

  if (!shareToken) {
    return <EmptyState message={t("share.pin.missingToken")} />;
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      const result = await authApi.ghostLogin({
        share_token: shareToken,
        member_id: memberId,
        pin,
      });
      router.push(`/t/${params.tenantId}/dashboard`);
    } catch (error) {
      const code = (error as ApiError).detail;
      // ... map code to toast + setLocked if 423
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form ref={formRef} onSubmit={handleSubmit}>
      <input
        name="member_id"
        data-pin-field
        value={memberId}
        onChange={...}
        placeholder={t("share.pin.memberIdPlaceholder")}
      />
      <input
        name="pin"
        data-pin-field
        inputMode="numeric"
        maxLength={6}
        value={pin}
        onChange={...}
        disabled={locked || submitting}
      />
      <button type="submit" disabled={pin.length !== 6 || submitting}>
        {t("share.pin.submit")}
      </button>
    </form>
  );
}
```

GSAP rules followed:
- All animation via `useGsapContext` with `formRef` scope; selectors
  scoped so they don't leak
- All durations/easings come from `D`/`E`/`PRESETS` (no raw strings)
- `ctx.revert()` handled by the hook's cleanup
- No SSR GSAP (component is `"use client"`, hook runs client-only)

### `frontend/lib/api.ts`

Add `authApi.ghostLogin`:

```typescript
ghostLogin: async (payload: {
  share_token: string;
  member_id: string;
  pin: string;
}): Promise<AuthResponse> => {
  const { data } = await apiClient.post<AuthResponse>("/api/auth/ghost-login", payload);
  return data;
},
```

### `frontend/lib/i18n/locales/{en,vi}/share.ts`

Re-add `share.pin.*`:

```typescript
pin: {
  heading: "Enter your PIN",
  body: "Use the 6-digit PIN given by your group admin.",
  memberIdLabel: "Member ID",
  memberIdPlaceholder: "Paste your member ID",
  pinLabel: "PIN",
  pinPlaceholder: "6-digit PIN",
  submit: "Enter",
  toast: {
    invalidPin: "Wrong PIN. Please try again.",
    locked: "Too many attempts. Contact your admin.",
    rateLimited: "Slow down. Try again in a minute.",
    pinRequired: "This member has no PIN set. Contact your admin.",
    archived: "This member has been archived.",
    networkError: "Network error. Please retry.",
    missingToken: "Share link is invalid.",
  },
},
```

### `frontend/lib/i18n/locales/{en,vi}/index.ts`

Re-import share bundle (if dropped in 15fa323).

## Refactor

- Form uses `Input` component from `@/components/ui/input` for
  consistency with `/register`.
- Reuse `ApiError` type from `@/lib/api` for typed error handling.
- Share-landing CTA (`share/page.tsx`) gains a "Open PIN" button →
  pushes `/t/<id>/share/pin?share_token=…&member_id=…` (if member_id
  known via context) or just `/t/<id>/share/pin?share_token=…` (user
  pastes their member_id on the page).

## Verification

- `cd frontend && bun test frontend/app/(public)/t/[tenantId]/share/pin/__tests__`
- `cd frontend && bun test` — full suite green
- `cd frontend && bun run lint` — zero errors

## Done when

- Tests green
- Browser E2E (incognito): share landing → "Open PIN" → PIN page →
  enter member_id + PIN → `/t/<id>/dashboard`
- `git diff` shows page + api + i18n additions; share landing gains
  the CTA
- Commit: `feat(frontend): /share/pin ghost login page`