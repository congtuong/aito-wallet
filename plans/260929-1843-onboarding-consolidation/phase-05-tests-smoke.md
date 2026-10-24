# Phase 05 — Tests + Manual Smoke

## Context

Final phase. The wizard consolidates five flows into one; we need
integration tests that exercise both entry modes end-to-end and verify
the `LinkTelegramStep` integration. Plus a manual smoke checklist.

## Files

| Path | Status | Change |
|---|---|---|
| `frontend/tests/e2e/onboarding-consolidation.spec.ts` | Create | Playwright (or equivalent) integration test |
| `frontend/components/onboarding/__tests__/IdentityStep.test.tsx` | Create | Unit test |
| `frontend/components/onboarding/__tests__/PinStep.test.tsx` | Create | Unit test |
| `frontend/components/onboarding/__tests__/LinkTelegramStep.test.tsx` | Create | Unit test |
| `frontend/components/onboarding/__tests__/EmailStep.test.tsx` | Create | Unit test |

## Integration Test

### `frontend/tests/e2e/onboarding-consolidation.spec.ts`

```typescript
import { test, expect } from "@playwright/test";

test.describe("Onboarding wizard consolidation", () => {
  test("QR path: phone match → confirm → link telegram → done", async ({ page }) => {
    // 1. Land on QR entry.
    await page.goto("/onboard?t=fake-share-token&tid=fake-tenant-id");
    await expect(page.getByText(/join your club/i)).toBeVisible();

    // 2. Enter phone that matches 1 ghost.
    await page.fill('input[type="tel"]', "+84912345678");
    await page.click('button:has-text("Continue")');

    // 3. (Skip pin since match has_pin=false) → confirm.
    await expect(page.getByText(/claim profile/i)).toBeVisible();

    // 4. Confirm → email step (new user case).
    await page.click('button:has-text("Yes, claim")');
    await page.fill('input[type="email"]', "test@example.com");
    await page.fill('input[type="password"]', "SecurePass123!");
    await page.click('button:has-text("Create account")');

    // 5. Land on LinkTelegramStep.
    await expect(page.getByText(/link your telegram/i)).toBeVisible();

    // 6. Click Skip → land on /t/{tenant}.
    await page.click('button:has-text("Skip for now")');
    await expect(page).toHaveURL(/\/t\/.+/);
  });

  test("Invite path: code → pin → confirm → done", async ({ page }) => {
    await page.goto("/onboard?code=ABC123");

    // Pre-filled code; submit.
    await page.click('button:has-text("Continue")');

    // If invite has_pin: enter 1234.
    // If not: skip straight to confirm.
    const pinInput = page.locator('input[placeholder*="4-digit"]');
    if (await pinInput.isVisible({ timeout: 1000 })) {
      await pinInput.fill("1234");
      await page.click('button:has-text("Continue")');
    }

    await expect(page.getByText(/claim profile/i)).toBeVisible();
    await page.click('button:has-text("Yes, claim")');
    await expect(page).toHaveURL(/\/t\/.+/);
  });

  test("Redirect: /join?code=X → /onboard?code=X", async ({ page }) => {
    await page.goto("/join?code=ABC123");
    await expect(page).toHaveURL(/\/onboard\?code=ABC123/);
  });

  test("Redirect: /join/qr?t=X&tid=Y → /onboard?t=X&tid=Y", async ({ page }) => {
    await page.goto("/join/qr?t=fake&tid=fake");
    await expect(page).toHaveURL(/\/onboard\?/);
  });

  test("No params: /onboard redirects to /register", async ({ page }) => {
    await page.goto("/onboard");
    await expect(page).toHaveURL(/\/register/);
  });

  test("Already-linked user sees 'Telegram linked' card", async ({ page }) => {
    // Seed: pre-existing TelegramLink for current user.
    await page.goto("/onboard?code=ABC123");
    // ... walk through to LinkTelegramStep
    await expect(page.getByText(/telegram linked/i)).toBeVisible();
  });
});
```

## Unit Tests

### `LinkTelegramStep.test.tsx`

```tsx
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { LinkTelegramStep } from "../LinkTelegramStep";

jest.mock("@/lib/api", () => ({
  telegramApi: {
    getMyLink: jest.fn(),
    mintSignupToken: jest.fn(),
  },
}));
jest.mock("@/lib/context/locale-context", () => ({
  useLocale: () => ({ t: (k: string) => k }),
}));

import { telegramApi } from "@/lib/api";

describe("LinkTelegramStep", () => {
  beforeEach(() => jest.clearAllMocks());

  it("shows already-linked card when getMyLink returns linked=true", async () => {
    (telegramApi.getMyLink as jest.Mock).mockResolvedValue({ linked: true });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(/alreadyLinkedTitle/i)).toBeInTheDocument());
  });

  it("shows Yes/Skip buttons when not linked", async () => {
    (telegramApi.getMyLink as jest.Mock).mockResolvedValue({ linked: false });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => expect(screen.getByText(/onboarding.telegram.yes/i)).toBeInTheDocument());
  });

  it("calls onComplete on Skip", async () => {
    (telegramApi.getMyLink as jest.Mock).mockResolvedValue({ linked: false });
    const onComplete = jest.fn();
    render(<LinkTelegramStep tenantId="tid" onComplete={onComplete} onLinked={jest.fn()} />);
    await waitFor(() => screen.getByText(/onboarding.telegram.skip/i));
    fireEvent.click(screen.getByText(/onboarding.telegram.skip/i));
    expect(onComplete).toHaveBeenCalled();
  });

  it("calls onLinked when polling resolves linked=true", async () => {
    let linked = false;
    (telegramApi.getMyLink as jest.Mock).mockImplementation(async () => ({ linked }));
    (telegramApi.mintSignupToken as jest.Mock).mockResolvedValue({
      token: "tg_...",
      deep_link: "https://t.me/bot?start=tg_...",
      bot_username: "bot",
    });
    const onLinked = jest.fn();
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={onLinked} />);
    await waitFor(() => screen.getByText(/onboarding.telegram.yes/i));
    fireEvent.click(screen.getByText(/onboarding.telegram.yes/i));
    setTimeout(() => { linked = true; }, 100);
    await waitFor(() => expect(onLinked).toHaveBeenCalled(), { timeout: 5000 });
  });

  it("shows timeout card after 20 polling attempts", async () => {
    (telegramApi.getMyLink as jest.Mock).mockResolvedValue({ linked: false });
    (telegramApi.mintSignupToken as jest.Mock).mockResolvedValue({
      deep_link: "https://t.me/bot?start=tg_...",
    });
    render(<LinkTelegramStep tenantId="tid" onComplete={jest.fn()} onLinked={jest.fn()} />);
    await waitFor(() => screen.getByText(/onboarding.telegram.yes/i));
    fireEvent.click(screen.getByText(/onboarding.telegram.yes/i));
    // Wait for full polling cycle (1.5s × 20 = 30s).
    await waitFor(() => expect(screen.getByText(/timeoutTitle/i)).toBeInTheDocument(), { timeout: 35000 });
  });
});
```

### `IdentityStep.test.tsx`

```tsx
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { IdentityStep } from "../IdentityStep";

jest.mock("@/lib/api", () => ({
  onboardingApi: {
    checkPhone: jest.fn(),
    lookupInvite: jest.fn(),
  },
}));

import { onboardingApi } from "@/lib/api";

describe("IdentityStep", () => {
  it("calls checkPhone on QR entry submit", async () => {
    (onboardingApi.checkPhone as jest.Mock).mockResolvedValue({ matches: [] });
    const onMatches = jest.fn();
    render(<IdentityStep
      entry="qr"
      shareToken="t"
      tenantId="tid"
      onMatches={onMatches}
      onError={jest.fn()}
    />);
    fireEvent.change(screen.getByLabelText(/phone/i), { target: { value: "+84912345678" } });
    fireEvent.click(screen.getByText(/continue/i));
    await waitFor(() => expect(onboardingApi.checkPhone).toHaveBeenCalledWith("+84912345678", "tid", "t"));
    await waitFor(() => expect(onMatches).toHaveBeenCalledWith([]));
  });

  it("calls lookupInvite on invite entry submit", async () => {
    (onboardingApi.lookupInvite as jest.Mock).mockResolvedValue({ match: null });
    const onMatches = jest.fn();
    render(<IdentityStep
      entry="invite"
      inviteCode="ABC"
      onMatches={onMatches}
      onError={jest.fn()}
    />);
    fireEvent.click(screen.getByText(/continue/i));
    await waitFor(() => expect(onboardingApi.lookupInvite).toHaveBeenCalledWith("ABC"));
  });
});
```

## Manual Smoke Checklist

```markdown
## Pre-conditions
- [ ] backend on :8000
- [ ] agents on :8001 with valid bot token
- [ ] bot @<bot_username> linked to agents service
- [ ] Test tenant seeded with at least one ghost member

## Test 1: Phone match → 0 → register → onboard → done
- [ ] Visit /onboard?t=fake&tid=valid-tenant-id
- [ ] Enter phone with no ghost → redirected to /register?return=/onboard?…
- [ ] Register new account → return to /onboard at confirm step
- [ ] Confirm → email/password step (new user) → fill, submit
- [ ] Land on LinkTelegramStep
- [ ] Tap "Yes" → Telegram app opens deep-link
- [ ] Tap "Start" in Telegram → bot replies "✅ Linked!"
- [ ] Return to web → polling resolves → land on /t/{tenant-id}

## Test 2: Phone match → 1 → no pin → confirm → done
- [ ] Visit /onboard?t=fake&tid=valid-tenant-id
- [ ] Enter phone that has 1 ghost match without PIN
- [ ] Land on Confirm
- [ ] Confirm → existing user → LinkTelegramStep
- [ ] Tap "Skip" → land on /t/{tenant-id}

## Test 3: Phone match → N → tenant picker → confirm
- [ ] Visit /onboard?t=fake&tid=valid-tenant-id
- [ ] Enter phone with multiple matches
- [ ] Land on TenantPicker
- [ ] Pick one → Confirm → done

## Test 4: Invite path
- [ ] Visit /onboard?code=valid-invite-code
- [ ] Submit → Confirm (skip pin if no PIN set)
- [ ] Confirm → existing-user path → LinkTelegramStep
- [ ] Skip → land on /t/{tenant-id}

## Test 5: Backward-compat redirects
- [ ] Visit /join?code=ABC → land on /onboard?code=ABC
- [ ] Visit /join/qr?t=fake&tid=fake → land on /onboard?t=fake&tid=fake
- [ ] Visit /onboard (no params) → land on /register

## Test 6: Already-linked user
- [ ] Complete Test 1 fully (link telegram)
- [ ] Re-run /onboard?code=… → reach LinkTelegramStep
- [ ] See "✓ Telegram linked" card immediately (no polling)
- [ ] Continue → land on /t/{tenant-id}
```

## Verification

```bash
cd /media/congtuong/D/personal/badminton_management/frontend

# 1. Unit tests
bun test components/onboarding

# 2. E2E tests (requires backend running)
bun test:e2e onboarding-consolidation

# 3. Type check
bun run typecheck

# 4. Full frontend suite
bun test
```

## Acceptance

- [ ] All new tests pass
- [ ] All existing tests still pass (no regressions)
- [ ] Manual smoke checklist fully green
- [ ] `/join` and `/join/qr` URLs preserve query params on redirect
- [ ] No "join.qr.*" i18n key references remain (only `onboarding.*`)
- [ ] No `joinApi.` references remain (only `onboardingApi.`)

## Rollback

Phase-by-phase revert. Each phase ships independently.

1. **Phase 05** — Revert tests; refactored code stays.
2. **Phase 04** — Revert i18n + API rename; components still work via shim.
3. **Phase 03** — Drop `LinkTelegramStep` import from `/onboard`; old terminal redirects skip it.
4. **Phase 02** — Revert step components; `/onboard` falls back to old `Qr*Step` imports.
5. **Phase 01** — Revert `/onboard`; old `/join` + `/join/qr` are back.

No data loss. Pure frontend refactor.
