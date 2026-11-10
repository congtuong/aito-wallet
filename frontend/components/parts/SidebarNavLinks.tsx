"use client";

import Link from "next/link";
import { useEffect, useRef, type RefObject } from "react";
import gsap from "gsap";
import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";
import { D, E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

export interface SidebarNavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

interface SidebarNavLinksProps {
  isCollapsed: boolean;
  items: SidebarNavItem[];
  isActive: (href: string) => boolean;
  itemsRef: RefObject<(HTMLDivElement | null)[]>;
}

export function SidebarNavLinks({
  isCollapsed,
  items,
  isActive,
  itemsRef
}: SidebarNavLinksProps) {
  const reduced = usePrefersReducedMotion();
  const navRef = useRef<HTMLElement>(null);
  const activeHref = items.find((item) => isActive(item.href))?.href;

  // Duo gesture: the newly active row springs into place. Compositor-only
  // (transform + opacity), reverted on unmount / route change.
  useEffect(() => {
    if (reduced) return;
    const el = navRef.current?.querySelector<HTMLElement>(
      '[data-nav-active="true"]',
    );
    if (!el) return;
    const tween = gsap.fromTo(
      el,
      { scale: 0.965, opacity: 0.85 },
      {
        scale: 1,
        opacity: 1,
        duration: D.base,
        ease: E.quint,
        clearProps: "transform,opacity",
      },
    );
    return () => {
      tween.kill();
    };
  }, [activeHref, isCollapsed, reduced]);

  return (
    <nav
      ref={navRef}
      className={cn("flex-1 space-y-2 p-4 transition-[padding] duration-300 overflow-y-auto", isCollapsed ? 'p-2' : 'p-6')}
    >
      {items.map((item, idx) => {
        const Icon = item.icon;
        const active = isActive(item.href);
        return (
          <div
            key={item.href}
            ref={el => { itemsRef.current[idx] = el }}
            data-nav-active={active}
          >
            <Link href={item.href}>
              <Button
                variant="ghost"
                className={cn(
                  "duo-press group w-full h-10 justify-start gap-3 rounded-lg transition-colors duration-300 relative overflow-hidden",
                  isCollapsed ? 'justify-center gap-0 px-0' : 'px-4',
                  active
                    ? "bg-primary/12 text-primary"
                    : "text-muted-foreground hover:bg-foreground/5 hover:text-foreground"
                )}
              >
                <Icon className={`h-5 w-5 shrink-0 transition-transform duration-300 group-hover:scale-110`} />
                <span className={cn(
                  "font-medium tracking-tight transition-[opacity] duration-300 whitespace-nowrap overflow-hidden inline-block",
                  isCollapsed ? "opacity-0 max-w-0 -translate-x-2" : "opacity-100 max-w-xs translate-x-0"
                )}>
                  {item.label}
                </span>

              </Button>
            </Link>
          </div>
        );
      })}
    </nav>
  );
}
