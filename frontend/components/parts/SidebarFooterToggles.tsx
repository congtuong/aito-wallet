"use client";

import { cn } from "@/components/parts/helpers/utils";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";

interface SidebarFooterTogglesProps {
  isCollapsed: boolean;
}

export function SidebarFooterToggles({
  isCollapsed
}: SidebarFooterTogglesProps) {
  return (
    <div className={cn(
      'mt-6 flex items-center gap-2',
      isCollapsed ? 'flex-col justify-center px-0' : 'justify-between px-2'
    )}>
      <LocaleToggle isCollapsed={isCollapsed} />
      <ThemeToggle isCollapsed={isCollapsed} />
    </div>
  );
}
