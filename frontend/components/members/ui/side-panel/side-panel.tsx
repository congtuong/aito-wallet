"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import gsap from "gsap";
import { X } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";
import { E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

/**
 * Responsive side panel: bottom sheet on mobile, right-side panel on desktop.
 *
 * Visual style — the "event sheet" look applied app-wide:
 * - translucent `bg-card/95` with `backdrop-blur-md` so the page bleeds through
 * - all four corners rounded (mobile); leading edge rounded on desktop
 * - subtle border + soft shadow
 * - slide-in animation, body scroll lock, escape-to-close
 *
 * One consistent width across the app — desktop-only, sourced from
 * `--side-panel-width` in globals.css. Mobile collapses to a full-width
 * bottom sheet (separate layout, not a width variant). Override the CSS
 * var to resize every panel globally.
 */

interface SidePanelProps {
  open: boolean;
  onClose: () => void;
  children: React.ReactNode;
  /** Show the default close button (top-right). Default true. */
  showCloseButton?: boolean;
  /** Render the dimmed + blurred backdrop overlay. Default true. Clicking
   *  it (or pressing Escape) closes the panel — that's how the user dismisses
   *  by clicking "outside" the panel. */
  showBackdrop?: boolean;
  /** Aria label for the panel region. */
  ariaLabel?: string;
  /** Accessible name for the close button. Default "Close". */
  closeLabel?: string;
  /** Extra className applied to the panel surface. */
  className?: string;
}

export function SidePanel({
  open,
  onClose,
  children,
  showCloseButton = true,
  showBackdrop = true,
  ariaLabel,
  closeLabel = "Close",
  className,
}: SidePanelProps) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  const backdropRef = useRef<HTMLButtonElement | null>(null);
  // Reduced-motion readers get the end state applied directly — no slide,
  // no fade.
  const reduced = usePrefersReducedMotion();
  // Mount the panel while `open` is true OR an exit animation is in flight,
  // so the close transition can play out before the nodes unmount.
  const [mounted, setMounted] = useState(open);

  // React 19: setState during render is an anti-pattern (causes cascading
  // renders; in StrictMode + concurrent rendering it can be silently dropped,
  // leaving the panel unmounted even when `open` is true). Sync via effect.
  useEffect(() => {
    if (open) {
      // Re-mount immediately when opening back up.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setMounted(true);
    }
  }, [open]);

  // Symmetric open/close — enter tweens in via fromTo, exit tweens out, then
  // unmount once the exit animation finishes (220ms grace). The unmount timer
  // is scheduled even if the panel ref isn't available yet, so we never get
  // stuck in a "mounted but invisible" state when the ref is null.
  //
  // `useLayoutEffect` (not `useEffect`) so the exit tween starts BEFORE the
  // next paint — otherwise the user sees the fully-visible panel flash for
  // one frame before it begins animating away. Same root cause as the
  // enter-blink, same fix.
  useLayoutEffect(() => {
    if (open) {
      return;
    }
    const panel = panelRef.current;
    const backdrop = backdropRef.current;
    const tweens: gsap.core.Tween[] = [];
    if (reduced) {
      // Skip the tween and jump straight to the hidden end state.
      if (panel) {
        gsap.set(panel, { x: 24, y: 16, opacity: 0 });
      }
      if (backdrop) {
        gsap.set(backdrop, { opacity: 0 });
      }
    } else {
      if (panel) {
        tweens.push(
          gsap.to(panel, {
            x: 24,
            y: 16,
            opacity: 0,
            duration: 0.2,
            ease: E.quint,
          }),
        );
      }
      if (backdrop) {
        tweens.push(
          gsap.to(backdrop, { opacity: 0, duration: 0.2, ease: E.quint }),
        );
      }
    }
    const killTimer = window.setTimeout(() => setMounted(false), 220);
    return () => {
      window.clearTimeout(killTimer);
      tweens.forEach((t) => t.kill());
    };
  }, [open, reduced]);

  // After mount with open=true, run the enter animation.
  //
  // CRITICAL: must be `useLayoutEffect`, not `useEffect`. The panel renders
  // into a portal during commit; the browser then paints the panel at its
  // default state (opacity 1, no transform) before the effect fires. With a
  // regular `useEffect`, the user sees a ~16ms flash of the fully-visible
  // panel at its final position — the "blink" bug. `useLayoutEffect` runs
  // synchronously after commit but BEFORE paint, so gsap.fromTo snaps the
  // panel to its "from" state (opacity 0, offset) and the very first paint
  // is already at the animation's starting frame.
  useLayoutEffect(() => {
    if (!mounted || !open) return;
    const panel = panelRef.current;
    const backdrop = backdropRef.current;
    if (!panel) return;
    const ctx = gsap.context(() => {
      if (reduced) {
        // Skip the tween and apply the visible end state directly.
        gsap.set(panel, { x: 0, y: 0, opacity: 1 });
        if (backdrop) {
          gsap.set(backdrop, { opacity: 1 });
        }
        return;
      }
      gsap.fromTo(
        panel,
        { x: 24, y: 16, opacity: 0 },
        {
          x: 0,
          y: 0,
          opacity: 1,
          duration: 0.25,
          ease: E.quart,
          clearProps: "transform",
        },
      );
      if (backdrop) {
        gsap.fromTo(
          backdrop,
          { opacity: 0 },
          { opacity: 1, duration: 0.2, ease: E.quart },
        );
      }
    }, panel);
    return () => ctx.revert();
  }, [mounted, open, reduced]);

  // Escape closes the panel — consistent across all sheet-like surfaces.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  // Body scroll lock while open.
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  // Keep focus inside the panel while it is open, and give it back to
  // whatever held it before the panel opened. Mirrors the hand-rolled finance
  // dialog (`components/finance/ui/dialog/dialog.tsx`).
  //
  // `mounted` is a dependency on purpose: the panel unmounts on a timer after
  // the exit tween, so the effect must re-run once the DOM node exists.
  useEffect(() => {
    if (!open || !mounted) return;
    const node = panelRef.current;
    if (!node) return;
    const previous = document.activeElement as HTMLElement | null;
    const focusables = () => {
      const all = Array.from(
        node.querySelectorAll<HTMLElement>(
          'a[href],button:not([disabled]),textarea:not([disabled]),input:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])',
        ),
      );
      // Prefer the ones that are actually on screen — a collapsed section's
      // controls should not take the focus. When nothing can be measured (no
      // layout engine), fall back to all of them: focusing a real control
      // beats focusing nothing.
      const visible = all.filter(
        (el) => el.offsetParent !== null || el === document.activeElement,
      );
      return visible.length > 0 ? visible : all;
    };

    const first = focusables()[0];
    first?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Tab") return;
      const items = focusables();
      if (items.length === 0) return;
      const firstItem = items[0];
      const lastItem = items[items.length - 1];
      if (e.shiftKey && document.activeElement === firstItem) {
        e.preventDefault();
        lastItem.focus();
      } else if (!e.shiftKey && document.activeElement === lastItem) {
        e.preventDefault();
        firstItem.focus();
      }
    };
    node.addEventListener("keydown", onKeyDown);
    return () => {
      node.removeEventListener("keydown", onKeyDown);
      previous?.focus?.();
    };
  }, [open, mounted]);

  if (!mounted) return null;
  if (typeof document === "undefined") return null;

  return createPortal(
    <>
      {showBackdrop && (
        <button
          ref={backdropRef}
          type="button"
          aria-label="Dismiss panel"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm cursor-default"
        />
      )}
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-label={ariaLabel}
        className={cn(
          // Base + mobile bottom-sheet styling
          "fixed z-50 flex flex-col bg-card/95 supports-[backdrop-filter]:bg-card/80 supports-[backdrop-filter]:backdrop-blur-md border border-border shadow-xl",
          "inset-x-0 bottom-0 max-h-[92vh] rounded-t-lg border-t",
          // A sheet must not chain its scroll to the page behind it.
          "overscroll-contain",
          // Keep the sheet clear of a notch or a home indicator.
          "pb-[env(safe-area-inset-bottom)]",
          // Desktop right-side panel
          "md:inset-y-0 md:right-0 md:left-auto md:top-0 md:bottom-0 md:max-h-none md:rounded-none md:rounded-l-lg md:border-l md:border-t-0 md:pb-0",
          // Desktop width — sourced from --side-panel-width in globals.css.
          // The explicit maximum width uses the same custom property, so the panel never
          // overflows the variable even if a parent constrains the box.
          "md:w-[var(--side-panel-width)] md:max-w-[var(--side-panel-width)]",
          className,
        )}
      >
        {children}
        {showCloseButton && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="absolute top-3 right-3 h-8 w-8 shrink-0 z-10"
            onClick={onClose}
            aria-label={closeLabel}
          >
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>
    </>,
    document.body,
  );
}

// Header / title / description helpers — match the visual chrome used by
// sheets that need labelled sections (e.g. DebtListPanel).
function SidePanelHeader({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      data-slot="side-panel-header"
      className={cn("flex flex-col gap-0.5 p-4 border-b border-border", className)}
      {...props}
    />
  );
}

function SidePanelTitle({
  className,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h2
      data-slot="side-panel-title"
      className={cn("font-heading text-base font-medium text-foreground", className)}
      {...props}
    />
  );
}

function SidePanelDescription({
  className,
  ...props
}: React.HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p
      data-slot="side-panel-description"
      className={cn("text-sm text-muted-foreground", className)}
      {...props}
    />
  );
}

export {
  SidePanelHeader,
  SidePanelTitle,
  SidePanelDescription,
};
