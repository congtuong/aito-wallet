"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

interface Props {
  value: number;
  format?: (n: number) => string;
  duration?: number;
  className?: string;
}

// motion-craft §8: text content always set immediately for no-JS visibility.
export function NumberTicker({
  value,
  format = (n: number) => n.toLocaleString("vi-VN"),
  duration = D.entrance,
  className,
}: Props) {
  const ref = useRef<HTMLSpanElement>(null);
  const reduced = usePrefersReducedMotion();
  const prev = useRef(value);

  useEffect(() => {
    if (!ref.current) return;

    if (reduced) {
      ref.current.textContent = format(value);
      return;
    }

    const obj = { v: prev.current };
    const tween = gsap.to(obj, {
      v: value,
      duration,
      ease: E.expo,
      onUpdate: () => {
        if (ref.current) ref.current.textContent = format(Math.round(obj.v));
      },
    });
    prev.current = value;
    return () => {
      tween.kill();
    };
  }, [value, format, duration, reduced]);

  return (
    <span ref={ref} className={`tabular-nums ${className ?? ""}`}>
      {format(value)}
    </span>
  );
}
