import { afterAll, beforeAll, describe, expect, it } from "bun:test";
import { render, screen } from "@testing-library/react";

import { LockoutCountdown } from "@/components/share/LockoutCountdown";

// setup-tests.ts mocks `@/components/members/context/locale-context` globally with a stubbed
// `useLocale()` so consumers don't need to wrap in <LocaleProvider>. This
// keeps LockoutCountdown tests aligned with every other suite in the repo.

// Pin system time so the rendered clock value is stable across renders.
const NOW = 1_700_000_000_000;
let originalDateNow: () => number;

describe("<LockoutCountdown>", () => {
  beforeAll(() => {
    originalDateNow = Date.now;
    Date.now = () => NOW;
  });
  afterAll(() => {
    Date.now = originalDateNow;
  });

  it("renders the alert, title, body, countdown and contact CTA", () => {
    render(
      <LockoutCountdown
        durationSeconds={300}
        lockedAt={NOW - 60_000}
        adminContact={{ type: "email", value: "admin@courtpay.app" }}
      />,
    );
    expect(screen.getByTestId("lockout-notice")).toBeTruthy();
    expect(screen.getByTestId("lockout-countdown")).toBeTruthy();
    expect(screen.getByTestId("lockout-contact-admin")).toBeTruthy();
    // 300s window, 60s elapsed → 240s remaining → 04:00
    expect(screen.getByTestId("lockout-countdown").textContent).toContain(
      "04:00",
    );
  });

  it("hides the contact CTA when no admin contact is provided (no fake mailto)", () => {
    render(<LockoutCountdown lockedAt={NOW} />);
    // No mailto: link should ever render — a phantom support@ address
    // would mislead a locked-out ghost user. The notice body itself
    // still describes the recovery path.
    expect(screen.queryByTestId("lockout-contact-admin")).toBeNull();
    expect(screen.getByTestId("lockout-contact-hint")).toBeTruthy();
  });

  it("builds a mailto: link when an email contact is provided", () => {
    render(
      <LockoutCountdown
        lockedAt={NOW}
        adminContact={{ type: "email", value: "admin@courtpay.app" }}
      />,
    );
    const cta = screen.getByTestId("lockout-contact-admin");
    expect(cta.getAttribute("href")).toBe("mailto:admin@courtpay.app");
  });

  it("builds a tel: link when a phone contact is provided", () => {
    render(
      <LockoutCountdown
        lockedAt={NOW}
        adminContact={{ type: "phone", value: "+84123456789" }}
      />,
    );
    const cta = screen.getByTestId("lockout-contact-admin");
    expect(cta.getAttribute("href")).toBe("tel:+84123456789");
  });

  it("renders 00:00 when the deadline has already elapsed", () => {
    render(<LockoutCountdown durationSeconds={60} lockedAt={NOW - 120_000} />);
    expect(screen.getByTestId("lockout-countdown").textContent).toContain(
      "00:00",
    );
  });
});
