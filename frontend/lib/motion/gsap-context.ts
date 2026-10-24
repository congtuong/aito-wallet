"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

// Wraps gsap.context in a useEffect with cleanup via ctx.revert().
// Pass setup function; receives the ctx. Return a ref to bind to outer element.
// Generic over the element type so callers can bind to specific JSX
// intrinsics (`<form ref={...}>`, `<section ref={...}>`) without losing
// the type — defaults to `HTMLElement` for the common case.
//
// The CSS media query in `globals.css` neutralises CSS animations, but a
// GSAP tween writes straight to the element's style, so the query never
// sees it. Motion that is decorative therefore has to opt out here, once,
// rather than in every caller: a reader who asked for reduced motion gets
// the content without the choreography.
export function useGsapContext<T extends HTMLElement = HTMLElement>(
  setup: (ctx: gsap.Context) => void | (() => void),
  deps: unknown[] = [],
) {
  const ref = useRef<T | null>(null);
  const reduced = usePrefersReducedMotion();
  useEffect(() => {
    if (!ref.current || reduced) return;
    const ctx = gsap.context(setup, ref.current);
    return () => ctx.revert();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reduced, ...deps]);
  return ref;
}
