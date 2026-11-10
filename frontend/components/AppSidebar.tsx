"use client";

import { useRef, useEffect } from "react";
import { usePathname } from "next/navigation";
import gsap from "gsap";
import { cn } from "@/components/parts/helpers/utils";
import { useLocale } from "@/components/members/context/locale-context";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";
import { allNavItems } from "@/lib/helpers/nav-config";
import { E } from "@/lib/motion/tokens";
import type { TenantListResponse } from "@/components/settings/types/tenant";
import { SidebarCollapseToggle } from "@/components/parts/SidebarCollapseToggle";
import { SidebarBrandHeader } from "@/components/parts/SidebarBrandHeader";
import { SidebarGroupSelector } from "@/components/parts/SidebarGroupSelector";
import { SidebarNavLinks } from "@/components/parts/SidebarNavLinks";
import { SidebarUserMenu } from "@/components/parts/SidebarUserMenu";
import { SidebarFooterToggles } from "@/components/parts/SidebarFooterToggles";

interface AppSidebarProps {
  tenantId?: string;
  tenant?: TenantListResponse | null;
  tenants?: TenantListResponse[];
  user?: { id?: string; name?: string; email?: string } | null;
  onLogout?: () => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
}

export function AppSidebar({
  tenantId,
  tenant,
  tenants = [],
  user,
  onLogout,
  isCollapsed,
  onToggleCollapse
}: AppSidebarProps) {
  const { t } = useLocale();
  const pathname = usePathname();
  const reduced = usePrefersReducedMotion();
  const navRef = useRef<HTMLElement>(null);
  const itemsRef = useRef<(HTMLDivElement | null)[]>([]);

  const isActive = (href: string) => pathname === href || pathname.startsWith(href + '/');

  // Single source of truth from lib/nav-config (P2 dedupe).
  const navItems = allNavItems(tenantId, t).map((it) => ({
    href: it.href,
    label: t(it.labelKey),
    icon: it.icon,
  }));

  // Width transition now driven by Tailwind (transition-[width] + w-* classes on
  // the <aside>); GSAP was reading layout every collapse toggle and forcing
  // a reflow of every child. Pure CSS handles it in a single paint.
  // (GSAP width tween removed.)

  useEffect(() => {
    if (reduced) return; // motion-craft §8
    const ctx = gsap.context(() => {
      const targets = itemsRef.current.filter(Boolean);
      if (targets.length > 0) {
        gsap.fromTo(
          targets,
          { x: -20, opacity: 0 },
          {
            x: 0,
            opacity: 1,
            stagger: 0.05,
            duration: 0.4,
            ease: E.quart,
            clearProps: "transform,opacity",
          }
        );
      }
    });
    return () => ctx.revert();
  }, [tenantId, reduced]);

  return (
    <aside
      ref={navRef}
      className={cn(
        // Duo rail: floating glass side toolbar, inset from the canvas.
        "duo-rail relative z-30 hidden shrink-0 flex-col md:flex transition-[width]",
        isCollapsed ? 'w-20' : 'w-72'
      )}
    >
      {/* Collapse Toggle Button */}
      <SidebarCollapseToggle
        isCollapsed={isCollapsed}
        onToggleCollapse={onToggleCollapse}
      />

      {/* Brand Header */}
      <SidebarBrandHeader isCollapsed={isCollapsed} tenantId={tenantId} />

      {/* Group Selector */}
      <SidebarGroupSelector
        isCollapsed={isCollapsed}
        tenantId={tenantId}
        tenant={tenant}
        tenants={tenants}
        t={t}
      />

      {/* Navigation */}
      <SidebarNavLinks
        isCollapsed={isCollapsed}
        items={navItems}
        isActive={isActive}
        itemsRef={itemsRef}
      />

      <div className={cn("p-4 transition-[padding] duration-300", isCollapsed ? 'p-2' : 'p-6')}>
        {/* User Card */}
        <SidebarUserMenu
          isCollapsed={isCollapsed}
          user={user}
          onLogout={onLogout}
          t={t}
        />

        <SidebarFooterToggles isCollapsed={isCollapsed} />
      </div>
    </aside>
  );
}
