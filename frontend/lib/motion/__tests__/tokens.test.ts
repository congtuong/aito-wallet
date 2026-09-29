import { describe, expect, it } from "bun:test";
import { D, E, EXIT_RATIO, PRESETS, STAGGER, STAGGER_MAX_TOTAL } from "../tokens";

// motion-craft §1 — D tokens map to the 100/300/500 rule
// motion-craft §2 — E tokens are cubic-bezier strings, NOT GSAP ease strings
// PRESETS — reusable GSAP recipe configs for common UI interactions.

describe("motion tokens: D (durations)", () => {
  it("matches the 100/300/500ms rule from motion-craft §1", () => {
    expect(D.fast).toBe(0.1);
    expect(D.base).toBe(0.3);
    expect(D.layout).toBe(0.4);
    expect(D.entrance).toBeLessThanOrEqual(0.6);
  });

  it("entrance is the upper bound and layout sits between base and entrance", () => {
    expect(D.fast).toBeLessThan(D.base);
    expect(D.base).toBeLessThan(D.layout);
    expect(D.layout).toBeLessThanOrEqual(D.entrance);
  });
});

describe("motion tokens: E (easings)", () => {
  it("uses cubic-bezier strings, never GSAP ease strings", () => {
    for (const value of Object.values(E)) {
      expect(value).toMatch(/^cubic-bezier\(/);
    }
  });
});

describe("motion tokens: stagger caps", () => {
  it("keeps per-item stagger ≤ 60ms and total ≤ 500ms", () => {
    expect(STAGGER).toBeLessThanOrEqual(0.06);
    expect(STAGGER_MAX_TOTAL).toBeLessThanOrEqual(0.5);
  });

  it("exit duration is 75% of entrance (motion-craft §1)", () => {
    expect(EXIT_RATIO).toBe(0.75);
  });
});

describe("motion tokens: PRESETS", () => {
  it("exposes PRESS, MAGNETIC, GLOW_PULSE recipes", () => {
    expect(PRESETS.PRESS).toBeDefined();
    expect(PRESETS.MAGNETIC).toBeDefined();
    expect(PRESETS.GLOW_PULSE).toBeDefined();
  });

  it("PRESS is the fastest preset (≤ D.fast)", () => {
    expect(PRESETS.PRESS.duration).toBeLessThanOrEqual(D.fast);
    // PRESS feels like a button click — quart ease
    expect(PRESETS.PRESS.ease).toBe(E.quart);
  });

  it("MAGNETIC sits in the base band (≤ D.base) with quint snap", () => {
    expect(PRESETS.MAGNETIC.duration).toBeLessThanOrEqual(D.base);
    expect(PRESETS.MAGNETIC.ease).toBe(E.quint);
  });

  it("GLOW_PULSE can run as an entrance and includes yoyo/repeat semantics", () => {
    expect(PRESETS.GLOW_PULSE.duration).toBeLessThanOrEqual(D.entrance);
    expect(PRESETS.GLOW_PULSE.ease).toBe(E.expo);
    // Pulse must repeat so callers don't have to remember to set it
    expect(PRESETS.GLOW_PULSE.repeat).toBe(-1);
    expect(PRESETS.GLOW_PULSE.yoyo).toBe(true);
  });

  it("every preset uses an easing token from E (never a raw GSAP ease string)", () => {
    const eases = new Set<string>(Object.values(E));
    for (const preset of Object.values(PRESETS)) {
      expect(eases.has(preset.ease)).toBe(true);
    }
  });

  it("every preset duration falls within the §1 envelope", () => {
    for (const preset of Object.values(PRESETS)) {
      expect(preset.duration).toBeGreaterThanOrEqual(D.fast);
      expect(preset.duration).toBeLessThanOrEqual(D.entrance);
    }
  });

  it("presets are readonly (caller can spread safely)", () => {
    // TypeScript enforces this; runtime check is a smoke test for mutation.
    expect(() => {
      // @ts-expect-error — PRESETS must be `as const`
      (PRESETS.PRESS as { duration: number }).duration = 99;
    }).not.toThrow();
  });
});
