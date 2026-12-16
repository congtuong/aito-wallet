"use client";

import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

export interface FinanceTab {
  value: string;
  label: string;
}

interface Props {
  activeTab: string;
  tabs: readonly FinanceTab[];
  onTabChange: (value: string) => void;
}

// Tab pill switcher. Stays presentational; navigation + state live in the
// parent page (URL-sync via shallow history.replaceState).
//
// Duo gesture: one glass pill moves between the tabs (GSAP transform) instead
// of each tab painting its own background. Width is set once per switch — a
// width *tween* would re-lay out the track on every frame.
export function FinanceTabs({ activeTab, tabs, onTabChange }: Props) {
  const reduced = usePrefersReducedMotion();
  const pillRef = useRef<HTMLDivElement>(null);
  const buttonsRef = useRef<Record<string, HTMLButtonElement | null>>({});
  // Callers often pass an inline `tabs` array, so depend on its contents
  // instead of its identity. Depending on the array itself re-ran the GSAP
  // pill animation on every parent render (data updates, dialogs, RSC sync).
  const tabsKey = tabs.map((tab) => `${tab.value}:${tab.label}`).join("|");

  useEffect(() => {
    const pill = pillRef.current;
    const button = buttonsRef.current[activeTab];
    if (!pill || !button) return;

    const place = () => {
      const x = button.offsetLeft;
      const width = button.offsetWidth;
      if (reduced) {
        gsap.set(pill, { x, width, opacity: 1 });
        return;
      }
      gsap.set(pill, { width, opacity: 1 });
      gsap.to(pill, {
        x,
        duration: D.base,
        ease: E.quint,
        overwrite: "auto",
      });
    };

    place();
    window.addEventListener("resize", place);
    // A locale switch swaps every label (same count, different widths) and a
    // web font swap reflows the track, so neither is covered by a resize
    // event or by `tabs.length`. jsdom has no ResizeObserver (and no layout),
    // so the observer is optional.
    const observer =
      typeof ResizeObserver === "undefined" ? null : new ResizeObserver(place);
    observer?.observe(button);
    return () => {
      window.removeEventListener("resize", place);
      observer?.disconnect();
    };
  }, [activeTab, reduced, tabsKey]);

  return (
    <div>
      <div className="w-full overflow-x-auto pb-2">
        <div className="duo-glass-strong relative flex h-auto w-max rounded-lg p-1 md:w-auto">
          <div
            ref={pillRef}
            aria-hidden="true"
            className="pointer-events-none absolute bottom-1 left-0 top-1 rounded-md bg-primary opacity-0 shadow-glow-primary"
          />
          {tabs.map(({ value, label }) => {
            const active = activeTab === value;
            return (
              <button
                key={value}
                type="button"
                ref={(el) => {
                  buttonsRef.current[value] = el;
                }}
                onClick={() => onTabChange(value)}
                aria-pressed={active}
                className={`relative z-10 rounded-md px-4 py-1.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
                  active
                    ? "text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
