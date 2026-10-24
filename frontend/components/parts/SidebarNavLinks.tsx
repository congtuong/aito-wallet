"use client";

import Link from "next/link";
import type { RefObject } from "react";
import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";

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
  return (
    <nav className={cn("flex-1 space-y-2 p-4 transition-[padding] duration-300 overflow-y-auto", isCollapsed ? 'p-2' : 'p-6')}>
      {items.map((item, idx) => {
        const Icon = item.icon;
        const active = isActive(item.href);
        return (
          <div
            key={item.href}
            ref={el => { itemsRef.current[idx] = el }}
          >
            <Link href={item.href}>
              <Button
                variant="ghost"
                className={cn(
                  "group w-full h-10 justify-start gap-3 rounded-lg transition-colors duration-300 relative overflow-hidden",
                  isCollapsed ? 'justify-center gap-0 px-0' : 'px-4',
                  active
                    ? "bg-primary text-primary-foreground shadow-xl shadow-primary/10"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <Icon className={`h-5 w-5 shrink-0 transition-transform duration-300 group-hover:scale-110`} />
                <span className={cn(
                  "font-medium tracking-tight transition-[opacity] duration-300 whitespace-nowrap overflow-hidden inline-block",
                  isCollapsed ? "opacity-0 max-w-0 -translate-x-2" : "opacity-100 max-w-xs translate-x-0"
                )}>
                  {item.label}
                </span>
                {active && (
                  <div className={cn(
                    "absolute right-4 h-1.5 w-1.5 rounded-full bg-accent animate-pulse",
                    isCollapsed ? "opacity-0 scale-0" : "opacity-100 scale-100"
                  )} />
                )}
              </Button>
            </Link>
          </div>
        );
      })}
    </nav>
  );
}
