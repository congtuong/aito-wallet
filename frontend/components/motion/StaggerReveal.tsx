"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E, STAGGER, STAGGER_MAX_TOTAL } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

interface Props {
  selector?: string;
  stagger?: number;
  children: React.ReactNode;
}

// motion-craft §1: total sequence ≤ 500ms. Cap stagger when many items.
// motion-craft §8: items visible by default in CSS. No `opacity: 0` base class.
export function StaggerReveal({
  selector = ":scope > *",
  stagger = STAGGER,
  children,
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();
  const animated = useRef(false);

  useEffect(() => {
    if (reduced || animated.current || !ref.current) return;

    animated.current = true;
    const targets = ref.current.querySelectorAll(selector);
    const itemCount = targets.length;
    const cappedStagger =
      itemCount > 0 ? Math.min(stagger, STAGGER_MAX_TOTAL / itemCount) : stagger;

    const ctx = gsap.context(() => {
      gsap.fromTo(
        targets,
        { opacity: 0, y: 12 },
        { opacity: 1, y: 0, duration: D.base, stagger: cappedStagger, ease: E.expo },
      );
    }, ref);
    return () => ctx.revert();
  }, [selector, stagger, reduced]);

  return <div ref={ref}>{children}</div>;
}
