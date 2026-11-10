import { beforeEach, mock as localeMock } from "bun:test";
import { createTranslator, type AppLocale } from "@/lib/i18n";

let testLocale: AppLocale = "vi";
localeMock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: testLocale, t: createTranslator(testLocale), setLocale() {} }),
}));
beforeEach(() => { testLocale = "vi"; });

import { describe, expect, it } from "bun:test";
import { render } from "@testing-library/react";
import { BeerClinkScene } from "../BeerClinkScene";

const t = createTranslator("vi");

describe("BeerClinkScene", () => {
  it("renders decorative authored SVG with arms, mugs, liquid, foam, spark, and droplets", () => {
    const { container } = render(<BeerClinkScene />);

    const root = container.querySelector(".beer-scene-root");
    expect(root).toBeInTheDocument();
    expect(root).toHaveAttribute("aria-hidden", "true");

    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
    expect(svg).toHaveAttribute("viewBox", "0 0 600 320");

    // Left and right arm assemblies
    expect(container.querySelector(".beer-arm-left")).toBeInTheDocument();
    expect(container.querySelector(".beer-arm-right")).toBeInTheDocument();

    // Left and right mug assemblies
    expect(container.querySelector(".beer-mug-left")).toBeInTheDocument();
    expect(container.querySelector(".beer-mug-right")).toBeInTheDocument();

    // Clipped liquid surfaces & foam heads
    expect(container.querySelector(".beer-liquid-left")).toBeInTheDocument();
    expect(container.querySelector(".beer-liquid-right")).toBeInTheDocument();
    expect(container.querySelector(".beer-foam-left")).toBeInTheDocument();
    expect(container.querySelector(".beer-foam-right")).toBeInTheDocument();

    // Contact spark and 16 bounded splash droplets
    expect(container.querySelector(".beer-spark")).toBeInTheDocument();
    const droplets = container.querySelectorAll(".beer-droplet");
    expect(droplets).toHaveLength(16);

    // Comic Pop-art "Dzô!!!!!" explosion & beer splash waves
    expect(container.querySelector(".beer-pop-explosion")).toBeInTheDocument();
    expect(container.querySelector(".beer-pop-splash")).toBeInTheDocument();
    expect(container.querySelector(".beer-pop-text")).toBeInTheDocument();
    expect(container.textContent).toContain(t("landing.celebration.cheers"));
  });

  it("produces unique SVG defs IDs between separate instances", () => {
    const { container: first } = render(<BeerClinkScene />);
    const { container: second } = render(<BeerClinkScene />);

    const firstGrad = first.querySelector("linearGradient");
    const secondGrad = second.querySelector("linearGradient");
    expect(firstGrad?.id).toBeTruthy();
    expect(secondGrad?.id).toBeTruthy();
    expect(firstGrad?.id).not.toBe(secondGrad?.id);

    const firstClip = first.querySelector("clipPath");
    const secondClip = second.querySelector("clipPath");
    expect(firstClip?.id).toBeTruthy();
    expect(secondClip?.id).toBeTruthy();
    expect(firstClip?.id).not.toBe(secondClip?.id);
  });
});


it("translates the decorative toast for English visitors", () => {
  testLocale = "en";
  const { container } = render(<BeerClinkScene />);
  expect(container.textContent).toContain("CHEERS!");
  expect(container.textContent).not.toContain("DZÔ");
});
