import { useEffect, useRef } from "react";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";

/**
 * Animates list items when the `items` array reference changes (e.g. pagination).
 * Skips animation on initial mount to avoid competing with page-enter animations.
 */
export function useListAnimation(
  ref: React.RefObject<HTMLElement | null>,
  items: unknown[],
) {
  const isFirstRender = useRef(true);

  useEffect(() => {
    if (!ref.current) return;

    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }

    const ctx = gsap.context(() => {
      gsap.from(ref.current!.children, {
        opacity: 0,
        y: 10,
        stagger: 0.05,
        duration: 0.3,
        ease: E.quart,
      });
    }, ref);

    return () => {
      ctx.revert();
    };
  }, [items]);
}
