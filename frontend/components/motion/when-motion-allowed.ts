"use client";

import gsap from "gsap";

/**
 * Run a GSAP setup only when the reader has not asked for reduced motion.
 *
 * The CSS media query in `globals.css` neutralises CSS animations, but a
 * GSAP tween writes straight to the element's style, so the query never
 * sees it. Every animated surface therefore has to opt out explicitly,
 * and this is the one place that knows how.
 *
 * Use it as the body of a `useEffect`:
 *
 *   useEffect(() => whenMotionAllowed(() => {
 *     gsap.from(ref.current, { opacity: 0, y: 8 })
 *   }), [])
 *
 * The returned function reverts the GSAP context, so the cleanup is
 * always the effect's own cleanup.
 */
export function whenMotionAllowed(setup: () => void): () => void {
  const ctx = gsap.context(() => {
    if (prefersReducedMotion()) return;
    setup();
  });
  return () => ctx.revert();
}

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  if (typeof window.matchMedia !== "function") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}
