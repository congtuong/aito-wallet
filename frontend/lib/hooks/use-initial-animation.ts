import { useEffect } from "react";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";

type GsapAnimationProps = {
  y?: number;
  opacity?: number;
  duration?: number;
  delay?: number;
  ease?: string;
};

/**
 * Runs a GSAP entrance animation once on mount (or when deps change).
 * Used for page headers, layout chrome — elements that should NOT re-animate on pagination.
 */
export function useInitialAnimation(
  ref: React.RefObject<HTMLElement | null>,
  animation: GsapAnimationProps = { y: -20, opacity: 0, duration: 0.6, ease: E.expo },
  deps: unknown[] = [],
) {
  useEffect(() => {
    if (!ref.current) return;

    const ctx = gsap.context(() => {
      gsap.from(ref.current!, animation);
    }, ref);

    return () => {
      ctx.revert();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}
