// motion-craft §1: 100/300/500 rule
// Exit duration = 75% of entrance (motion-craft §1)
import { E } from "./easings";

export const D = {
  instant: 0,
  fast: 0.1,        // 100ms — button press, toggle
  base: 0.3,        // 300ms — state change (hover, tab switch)
  layout: 0.4,      // 400ms — modal, drawer
  entrance: 0.6,    // 600ms — page route, hero reveal (max per §1)
} as const;

export const EXIT_RATIO = 0.75;  // exit = entrance * 0.75

// motion-craft §1 stagger rule: 30-60ms per item, total ≤ 500ms
export const STAGGER = 0.04;            // 40ms between items
export const STAGGER_MAX_TOTAL = 0.5;   // total stagger sequence cap

// Re-export easing tokens for one-stop import
export { E } from "./easings";

// Reusable GSAP recipe configs — spread into `gsap.to(el, { ...PRESETS.X, ... })`.
// Each preset pins duration + ease to a motion-craft token so callers only
// override the deltas (scale, x, opacity, etc.).
export const PRESETS = {
  // Button / chip / icon press — 100ms quart snap.
  PRESS: { duration: D.fast, ease: E.quart },
  // Cursor-magnet hover — 300ms quint.
  MAGNETIC: { duration: D.base, ease: E.quint },
  // Ambient glow pulse — 600ms expo, yoyo forever (caller kills via ctx.revert()).
  GLOW_PULSE: { duration: D.entrance, ease: E.expo, repeat: -1, yoyo: true },
} as const;
