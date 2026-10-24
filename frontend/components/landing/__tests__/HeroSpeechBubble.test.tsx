import { beforeEach, mock as localeMock } from "bun:test";
import { createTranslator, type AppLocale } from "@/lib/i18n";

let testLocale: AppLocale = "vi";
localeMock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: testLocale, t: createTranslator(testLocale), setLocale() {} }),
}));
beforeEach(() => { testLocale = "vi"; });

import { describe, expect, it } from "bun:test";
import { render } from "@testing-library/react";
import { HeroSpeechBubble } from "../HeroSpeechBubble";

describe("HeroSpeechBubble", () => {
  it("renders character speech bubble with correct text and accessibility label", () => {
    const { container } = render(<HeroSpeechBubble />);

    const bubble = container.querySelector(".hero-speech-bubble");
    expect(bubble).toBeInTheDocument();
    expect(bubble).toHaveAttribute(
      "aria-label",
      "Lời thoại nhân vật: Ê tụi bây! Bill đòi nợ kìa"
    );

    // Exact user-specified quote
    expect(container.textContent).toContain("Ê tụi bây! Bill đòi nợ kìa");

    // Badge and mini bill detail
    expect(container.textContent).toContain("HÓA ĐƠN ĐÒI NỢ");
    expect(container.textContent).toContain("Tổng bill đã chia");
    expect(container.textContent).toContain("8 người • Quét QR");

    // Pointer beak / speech tail SVG
    const tailSvg = container.querySelector("svg");
    expect(tailSvg).toBeInTheDocument();
    expect(tailSvg).toHaveAttribute("aria-hidden", "true");
  });

  it("applies custom className when provided", () => {
    const { container } = render(
      <HeroSpeechBubble className="custom-test-class" />
    );
    const bubble = container.querySelector(".hero-speech-bubble");
    expect(bubble?.classList.contains("custom-test-class")).toBe(true);
  });
});


it("renders English character dialogue and accessibility text", () => {
  testLocale = "en";
  const { container } = render(<HeroSpeechBubble />);
  expect(container.querySelector(".hero-speech-bubble")).toHaveAttribute("aria-label", "Character dialogue: Hey folks! Time to pay!");
  expect(container.textContent).toContain("PAYMENT REMINDER");
  expect(container.textContent).not.toContain("Ê tụi bây");
});
