"use client";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";
import { useMediaQuery } from "@/lib/hooks/use-media-query";

// motion-craft §8 reveal-safe: content visible by default; JS adds `from` state, animates back.
export function PageTransition({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const reduced = usePrefersReducedMotion();
  // A full-page transform on every navigation competes with the fixed bars
  // and the browser toolbar on phones; skip the reveal there.
  const compact = useMediaQuery("(max-width: 767px)");
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (reduced || compact || !ref.current) return;

    const ctx = gsap.context(() => {
      // Duo materialize: a hair of scale + lift makes the canvas settle in
      // rather than sliding. Still only transform + opacity.
      gsap.fromTo(
        ref.current,
        { opacity: 0, y: 8, scale: 0.997 },                          // from state (added by JS)
        { opacity: 1, y: 0, scale: 1, duration: D.entrance, ease: E.expo }, // entrance
      );
    }, ref);
    return () => ctx.revert();
  }, [pathname, reduced, compact]);

  // Base state visible (motion-craft §8). JS only adds the `from` state.
  return <div ref={ref}>{children}</div>;
}
