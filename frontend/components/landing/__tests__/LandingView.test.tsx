import { beforeEach, mock as localeMock } from "bun:test";
import { createTranslator, type AppLocale } from "@/lib/i18n";

let testLocale: AppLocale = "vi";
localeMock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: testLocale, t: createTranslator(testLocale), setLocale() {} }),
}));
beforeEach(() => { testLocale = "vi"; });

import { describe, it, expect, mock } from "bun:test";
import { render, screen } from "@testing-library/react";
import { formatVnd } from "@/lib/api";

mock.module("../ConfettiCannon", () => ({
  createConfettiCannon: () => ({ fire() {}, clear() {}, resize() {}, destroy() {} }),
}));

// Mock next/font/google before dynamic import
mock.module("next/font/google", () => ({
  Open_Sans: () => ({ className: "font-open-sans" }),
  Playfair_Display: () => ({ className: "font-playfair" }),
}));

// Mock lenis
mock.module("lenis", () => ({
  __esModule: true,
  default: class {
    raf() {}
    destroy() {}
    on() {}
    off() {}
  },
}));

// Mock gsap & plugins
mock.module("gsap/ScrollTrigger", () => {
  const ScrollTriggerMock: Record<string, unknown> = {
    update: () => {},
    refresh: () => {},
    getAll: () => [],
    create: () => ({ kill: () => {} }),
    register: () => {},
  };
  return { __esModule: true, default: ScrollTriggerMock, ScrollTrigger: ScrollTriggerMock };
});

mock.module("gsap/MotionPathPlugin", () => ({
  __esModule: true,
  default: {},
  MotionPathPlugin: {},
}));

mock.module("gsap", () => {
  const chainable: Record<string, unknown> = {
    to: () => chainable,
    from: () => chainable,
    fromTo: () => chainable,
    set: () => chainable,
    kill: () => {},
    pause: () => {},
    resume: () => {},
    progress: () => 0,
  };
  const gsapMock: Record<string, unknown> = {
    ...chainable,
    timeline: () => chainable,
    ticker: {
      add: () => {},
      remove: () => {},
    },
    context: (fn: (ctx: unknown) => void) => {
      if (typeof fn === "function") fn({});
      return { revert: () => {} };
    },
    registerPlugin: () => {},
    parseEase: () => (progress: number) => progress,
    utils: {
      toArray: () => [],
    },
    matchMedia: () => ({
      add: () => {},
      revert: () => {},
    }),
  };
  return {
    __esModule: true,
    default: gsapMock,
    gsap: gsapMock,
    ScrollTrigger: { update: () => {} },
    MotionPathPlugin: {},
  };
});

describe("LandingView Section 3 Handoff", () => {
  it("renders landing view and mounts HandoffChatPanel in Section 3", async () => {
    const { LandingView } = await import("../LandingView");
    const { container } = render(<LandingView />);

    // Section 3 handoff container exists
    const handoffSection = container.querySelector(".handoff-section");
    expect(handoffSection).toBeInTheDocument();

    // Section 3 column & stage exist
    const handoffColumn = container.querySelector(".handoff-column");
    expect(handoffColumn).toBeInTheDocument();

    const handoffStage = container.querySelector(".handoff-stage");
    expect(handoffStage).toBeInTheDocument();

    expect(screen.getByRole("heading", { name: /Bạn ứng trước.*CourtPay lo.*phần còn lại/ })).toBeInTheDocument();
    expect(
      screen.getByText(createTranslator("vi")("landing.handoff.intro")),
    ).toBeInTheDocument();
    expect(container.querySelectorAll(".handoff-ripple")).toHaveLength(2);

    // HandoffChatPanel is mounted inside Section 3
    const chatPanel = container.querySelector(".handoff-card-wrap");
    expect(chatPanel).toBeInTheDocument();
    expect(container.querySelector(".handoff-rotor")).toBeInTheDocument();

    // Front chat elements rendered
    expect(screen.getByText("Mình chuyển rồi nhé")).toBeInTheDocument();
    expect(screen.getByText(`Đã nhận ${formatVnd(202500)} từ Minh`)).toBeInTheDocument();

    // Back card elements rendered
    expect(screen.getByText("Đã chốt sổ!")).toBeInTheDocument();
  });
});
