// motion-craft §2 — cubic-bezier tokens, NOT GSAP ease strings
// Banned: linear, bounce, elastic. Power3/Power2 not used for UI movement.
export const E = {
  quart: "cubic-bezier(0.25, 1, 0.5, 1)",   // default UI ease
  quint: "cubic-bezier(0.22, 1, 0.36, 1)",  // snappier
  expo: "cubic-bezier(0.16, 1, 0.3, 1)",    // reveals/entrances (default per §2)
} as const;

// GSAP accepts cubic-bezier strings directly:
//   gsap.to(el, { x: 0, opacity: 1, duration: D.entrance, ease: E.expo });
