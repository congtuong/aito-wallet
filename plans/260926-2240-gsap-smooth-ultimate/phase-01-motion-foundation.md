# Phase 1 — Motion Foundation (motion-craft compliant)

**Goal**: Build 5 GSAP primitives every other phase uses. Page, tab, slide-over, stagger, ticker. **Aligned with `ak-frontend-design/references/motion-craft.md` (timing, easing, safety, reduced-motion).**

**Skills invoked**:
- `ak-frontend-design` → `references/motion-craft.md` (primary)
- `ak-react-best-practices` → `rules/rendering-activity.md` (`<Activity>` for state preservation)
- `ak-ui-ux-pro-max` → `data/ux-guidelines.csv` (animation interaction patterns)

**Files touched**: ~10 new + 1 globals.css edit. Net +260 LOC.

**Critical**: motion-craft safety rules mean we cannot use naive `gsap.fromTo({opacity: 0})` patterns. Content must be visible by default; JS adds `from` state then animates back. This phase enforces that.

---

## Tasks

### T1.1 — Motion tokens (motion-craft §1 + §2)

`frontend/lib/motion/durations.ts`:

```typescript
// 100/300/500 rule from motion-craft §1
// Exit duration = 75% of entrance (motion-craft §1)
export const D = {
  instant: 0,
  fast: 0.1,        // 100ms — button press, toggle
  base: 0.3,        // 300ms — state change (hover, tab switch)
  layout: 0.4,      // 400ms — modal, drawer
  entrance: 0.6,    // 600ms — page route, hero reveal (max per §1)
} as const;

export const EXIT_RATIO = 0.75;  // exit = entrance * 0.75

// Helpers (motion-craft §1 stagger rule: 30-60ms per item, total ≤ 500ms)
export const STAGGER = 0.04;       // 40ms between items
export const STAGGER_MAX_TOTAL = 0.5; // total stagger sequence cap
```

`frontend/lib/motion/easings.ts`:

```typescript
// motion-craft §2 — cubic-bezier tokens, NOT GSAP ease strings
// Banned: linear, bounce, elastic. Power3/Power2 not used for UI movement.
export const E = {
  quart: "cubic-bezier(0.25, 1, 0.5, 1)",      // default UI ease
  quint: "cubic-bezier(0.22, 1, 0.36, 1)",     // snappier
  expo: "cubic-bezier(0.16, 1, 0.3, 1)",       // reveals/entrances (default per §2)
} as const;

// GSAP accepts cubic-bezier strings directly:
// gsap.to(el, { x: 0, opacity: 1, duration: D.entrance, ease: E.expo });
```

### T1.2 — Reduced-motion CSS (motion-craft §8 — REQUIRED)

`frontend/app/globals.css`:

```css
@layer base {
  :root {
    --ease-quart: cubic-bezier(0.25, 1, 0.5, 1);
    --ease-quint: cubic-bezier(0.22, 1, 0.36, 1);
    --ease-expo: cubic-bezier(0.16, 1, 0.3, 1);
    --d-fast: 100ms;
    --d-base: 300ms;
    --d-layout: 400ms;
    --d-entrance: 600ms;
  }

  /* motion-craft §8: required @media for every animated build */
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
  }
}
```

Plus a JS hook as belt-and-suspenders:

`frontend/lib/hooks/use-prefers-reduced-motion.ts`:

```typescript
"use client";
import { useEffect, useState } from "react";

// motion-craft §8: required for every animated build
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(mq.matches);
    const handler = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);
  return reduced;
}
```

### T1.3 — GSAP context helper

`frontend/lib/motion/gsap-context.ts`:

```typescript
"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";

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
```

### T1.4 — `<PageTransition>` (reveal-safe per motion-craft §8)

`frontend/components/motion/PageTransition.tsx`:

```tsx
"use client";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E, EXIT_RATIO } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/lib/hooks/use-prefers-reduced-motion";

export function PageTransition({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const reduced = usePrefersReducedMotion();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (reduced || !ref.current) return;

    // motion-craft §8: content visible by default; JS adds `from` state then animates back
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ref.current,
        { opacity: 0, y: 8 },                              // from state (added by JS)
        { opacity: 1, y: 0, duration: D.entrance, ease: E.expo },  // entrance
      );
    }, ref);
    return () => ctx.revert();
  }, [pathname, reduced]);

  // Base state visible (motion-craft §8). JS only adds the `from` state.
  return <div ref={ref}>{children}</div>;
}
```

Wrap children in `(app)/layout.tsx`:

```tsx
<main>
  <div className="max-w-6xl mx-auto overflow-x-hidden">
    <PageTransition>{children}</PageTransition>
  </div>
</main>
```

Note: `overflow-x-hidden` on outermost container per motion-craft §8 (off-screen animation causes horizontal scrollbars).

### T1.5 — `<TabTransition>` (with `<Activity>` per react-best-practices/rendering-activity.md)

`frontend/components/motion/TabTransition.tsx`:

```tsx
"use client";
import { Activity, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { D, E, EXIT_RATIO } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/lib/hooks/use-prefers-reduced-motion";

interface Props {
  tabKey: string;
  direction?: "forward" | "back";
  children: React.ReactNode;
}

export function TabTransition({ tabKey, direction = "forward", children }: Props) {
  const reduced = usePrefersReducedMotion();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (reduced || !ref.current) return;

    // motion-craft §8: animate transform/opacity only. Animate from offset to 0.
    // Exit = 75% of entrance (EXIT_RATIO constant).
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
    // <Activity> preserves DOM/state when tab is hidden (react-best-practices/rendering-activity.md)
    // Key keeps content unique per tab.
    <Activity mode={tabKey ? "visible" : "hidden"}>
      <div ref={ref} key={tabKey}>{children}</div>
    </Activity>
  );
}
```

Usage in page:

```tsx
<TabTransition tabKey={active} direction={direction}>
  {renderTab(active)}
</TabTransition>
```

### T1.6 — `<SlideOver>` (with `<Activity>` + 75% exit)

`frontend/components/motion/SlideOver.tsx`:

```tsx
"use client";
import { Activity, useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E, EXIT_RATIO } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/lib/hooks/use-prefers-reduced-motion";

interface Props {
  open: boolean;
  onClose: () => void;
  side?: "right" | "bottom";
  children: React.ReactNode;
}

export function SlideOver({ open, onClose, side = "right", children }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    if (!ref.current) return;

    if (reduced) {
      gsap.set(ref.current, {
        x: 0, y: 0, opacity: open ? 1 : 0,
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
          x: side === "right" ? "100%" : 0, y: side === "bottom" ? "100%" : 0, opacity: 0,
          duration: D.layout * EXIT_RATIO, ease: E.quint,
        });
      }
    }, ref);
    return () => ctx.revert();
  }, [open, side, reduced]);

  return (
    <Activity mode={open ? "visible" : "hidden"}>
      {open && (
        <>
          <div className="fixed inset-0 bg-black/40 z-40" onClick={onClose} />
          <div
            ref={ref}
            className={`fixed z-50 bg-card border shadow-lg ${side === "right" ? "right-0 top-0 bottom-0 w-full max-w-md" : "bottom-0 left-0 right-0 max-h-[80vh]"} rounded-l-lg rounded-r-none`}
          >
            {children}
          </div>
        </>
      )}
    </Activity>
  );
}
```

### T1.7 — `<StaggerReveal>` (reveal-safe, motion-craft §1 + §8)

`frontend/components/motion/StaggerReveal.tsx`:

```tsx
"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E, STAGGER, STAGGER_MAX_TOTAL } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/lib/hooks/use-prefers-reduced-motion";

interface Props {
  selector?: string;
  stagger?: number;
  children: React.ReactNode;
}

export function StaggerReveal({
  selector = ":scope > *",
  stagger = STAGGER,           // 40ms default per motion-craft §1
  children,
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();
  const animated = useRef(false);

  useEffect(() => {
    if (reduced || animated.current || !ref.current) return;

    animated.current = true;
    const targets = ref.current.querySelectorAll(selector);
    // motion-craft §1: total sequence ≤ 500ms. Cap stagger when many items.
    const itemCount = targets.length;
    const cappedStagger = itemCount > 0 ? Math.min(stagger, STAGGER_MAX_TOTAL / itemCount) : stagger;

    const ctx = gsap.context(() => {
      // motion-craft §8: base state visible (CSS); JS adds `from` state then animates back
      gsap.fromTo(
        targets,
        { opacity: 0, y: 12 },                       // from state
        { opacity: 1, y: 0, duration: D.base, stagger: cappedStagger, ease: E.expo },
      );
    }, ref);
    return () => ctx.revert();
  }, [selector, stagger, reduced]);

  // motion-craft §8: items visible by default in CSS (no opacity:0 base style)
  return <div ref={ref}>{children}</div>;
}
```

Note: targets rely on their natural CSS state. No `opacity: 0` base class. If JS doesn't run (or user prefers reduced motion), content remains visible.

### T1.8 — `<NumberTicker>` (transform/opacity only — no layout properties)

`frontend/components/motion/NumberTicker.tsx`:

```tsx
"use client";
import { useEffect, useRef } from "react";
import gsap from "gsap";
import { D, E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/lib/hooks/use-prefers-reduced-motion";

interface Props {
  value: number;
  format?: (n: number) => string;
  duration?: number;
  className?: string;
}

export function NumberTicker({
  value,
  format = (n) => n.toLocaleString("vi-VN"),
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
    return () => { tween.kill(); };
  }, [value, format, duration, reduced]);

  return (
    // motion-craft §8: text content always set immediately for no-JS visibility
    <span ref={ref} className={`tabular-nums ${className ?? ""}`}>
      {format(value)}
    </span>
  );
}
```

### T1.9 — Wrap `(app)/layout.tsx`

Insert `<PageTransition>` (T1.4) and `overflow-x-hidden` on outer container.

### T1.10 — Tests (motion-craft anti-pattern checklist)

`frontend/components/motion/__tests__/PageTransition.test.tsx`:
- Renders children (motion-craft §8 reveal-safe)
- `prefers-reduced-motion: reduce` → no animation
- Cleanup on unmount

`TabTransition.test.tsx`:
- `<Activity>` keeps DOM mounted across tab switches
- forward direction animates `x: 24 → 0`
- back direction animates `x: -24 → 0`

`SlideOver.test.tsx`:
- Open: slides in (400ms / `--ease-expo`)
- Close: slides out (400ms * 0.75 = 300ms / `--ease-quint`)
- Wrapped in `<Activity mode="hidden">` when closed

`StaggerReveal.test.tsx`:
- Items visible without JS (verify default CSS)
- With JS: stagger ≤500ms total (assert `cappedStagger` math)

`NumberTicker.test.tsx`:
- Initial value rendered immediately (no-JS visible)
- Animate via `transform`/`opacity` only (no `width`/`height`)

### T1.11 — Visual smoke (motion-craft §8 "Motion claimed = motion shown")

Manually verify in browser:
- Navigate dashboard → finance → settings → back to dashboard
- Each route fades + slides smoothly (600ms entrance)
- Tab switching has direction-aware slide
- SlideOver opens 400ms / closes 300ms (75% rule)
- List staggers in ≤500ms total
- Hero balance animates count-up smoothly
- With reduced motion: instant, no animation
- At 375px viewport: no horizontal scrollbar (overflow-x-hidden)

---

## Verification

- [ ] `bun test` passes (5 new tests)
- [ ] `bun run build` passes
- [ ] Bundle size delta ≤+15KB
- [ ] `grep -rn "transition: all\|linear.*ease" frontend/app/ frontend/components/` returns 0 hits (motion-craft §2 banned)
- [ ] `grep -rn "gsap\.easeInOut\|power[0-9]" frontend/components/motion/` returns 0 hits (motion-craft §2 — only cubic-bezier)
- [ ] `globals.css` has `@media (prefers-reduced-motion: reduce)` block
- [ ] All animated components respect `usePrefersReducedMotion`
- [ ] No `width`/`height`/`top`/`left`/`margin` GSAP animations (motion-craft §8)
- [ ] `<Activity>` wraps TabTransition + SlideOver (react-best-practices)
- [ ] Visual smoke at 375px (no horizontal scroll)
- [ ] motion-craft.md §9 anti-pattern checklist: pass all 10 items

## Done when

5 motion primitives live. motion-craft compliant. Reduced motion handled at both CSS + JS layers. `<Activity>` preserves tab/slide-over state.

Phases 4-8 build on these primitives.
