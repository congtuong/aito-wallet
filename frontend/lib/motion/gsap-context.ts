"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";

// Wraps gsap.context in a useEffect with cleanup via ctx.revert().
// Pass setup function; receives the ctx. Return a ref to bind to outer element.
export function useGsapContext(
  setup: (ctx: gsap.Context) => void | (() => void),
  deps: unknown[] = [],
) {
  const ref = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!ref.current) return;
    const ctx = gsap.context(setup, ref.current);
    return () => ctx.revert();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return ref;
}
