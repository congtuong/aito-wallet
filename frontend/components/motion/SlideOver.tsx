"use client";
import { Activity, useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E, EXIT_RATIO } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

interface Props {
  open: boolean;
  onClose: () => void;
  side?: "right" | "bottom";
  children: React.ReactNode;
}

// Wrapped in <Activity> for state preservation (react-best-practices/rendering-activity.md).
// Exit duration = entrance * 0.75 per motion-craft §1.
export function SlideOver({ open, onClose, side = "right", children }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    if (!ref.current) return;

    if (reduced) {
      gsap.set(ref.current, {
        x: 0,
        y: 0,
        opacity: open ? 1 : 0,
        pointerEvents: open ? "auto" : "none",
      });
      return;
    }

    const ctx = gsap.context(() => {
      if (open) {
        // Entrance: 400ms (layout change per motion-craft §1)
        gsap.fromTo(
          ref.current,
          { x: side === "right" ? "100%" : 0, y: side === "bottom" ? "100%" : 0, opacity: 0 },
          { x: 0, y: 0, opacity: 1, duration: D.layout, ease: E.expo },
        );
      } else {
        // Exit: 75% of entrance per motion-craft §1
        gsap.to(ref.current, {
          x: side === "right" ? "100%" : 0,
          y: side === "bottom" ? "100%" : 0,
          opacity: 0,
          duration: D.layout * EXIT_RATIO,
          ease: E.quint,
        });
      }
    }, ref);
    return () => ctx.revert();
  }, [open, side, reduced]);

  return (
    <Activity mode={open ? "visible" : "hidden"}>
      {open && (
        <>
          <div
            className="fixed inset-0 bg-black/40 z-40"
            onClick={onClose}
            aria-hidden
          />
          <div
            ref={ref}
            className={`fixed z-50 bg-card border shadow-lg w-full max-w-[56rem] ${side === "right" ? "right-0 top-0 bottom-0" : "bottom-0 left-0 right-0 max-h-[80vh]"} rounded-l-lg rounded-r-none`}
            role="dialog"
            aria-modal="true"
          >
            {children}
          </div>
        </>
      )}
    </Activity>
  );
}
