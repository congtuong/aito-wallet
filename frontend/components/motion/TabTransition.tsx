"use client";
import { Activity, useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E, EXIT_RATIO } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/lib/hooks/use-prefers-reduced-motion";

interface Props {
  tabKey: string;
  direction?: "forward" | "back";
  children: React.ReactNode;
}

// <Activity> preserves DOM/state when tab is hidden (react-best-practices/rendering-activity.md).
// Key keeps content unique per tab.
export function TabTransition({ tabKey, direction = "forward", children }: Props) {
  const reduced = usePrefersReducedMotion();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (reduced || !ref.current) return;

    // motion-craft §8: animate transform/opacity only. Animate from offset to 0.
    const x = direction === "forward" ? 24 : -24;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ref.current,
        { opacity: 0, x },
        { opacity: 1, x: 0, duration: D.base, ease: E.expo },
      );
    }, ref);
    return () => ctx.revert();
  }, [tabKey, direction, reduced]);

  return (
    <Activity mode={tabKey ? "visible" : "hidden"}>
      <div ref={ref} key={tabKey}>{children}</div>
    </Activity>
  );
}
