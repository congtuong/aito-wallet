"use client";

import { cn } from "@/components/parts/helpers/utils";
import { NotificationPopover } from "@/components/NotificationPopover";
import { BrandMark } from "@/components/BrandMark";
import { BrandWordmark } from "@/components/BrandWordmark";
import { useLocale } from "@/components/members/context/locale-context";

interface SidebarBrandHeaderProps {
  isCollapsed: boolean;
  tenantId?: string;
}

export function SidebarBrandHeader({
  isCollapsed,
  tenantId,
}: SidebarBrandHeaderProps) {
  const { t } = useLocale();

  return (
    <div className={cn(
      "relative flex h-20 items-center border-b border-border/50 transition-opacity duration-300",
      isCollapsed ? "justify-center px-2" : "gap-3 px-8"
    )}>
      <BrandMark size={40} priority />
      <div className={cn(
        "transition-[opacity,transform] duration-300 ease-in-out flex flex-col overflow-hidden",
        isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs"
      )}>
        <BrandWordmark className="block whitespace-nowrap text-xl" />
        <span className="block text-xs font-medium text-muted-foreground  text-primary font-black whitespace-nowrap">{t("app.nav.groupManager")}</span>
      </div>
      <div className={cn(
        "absolute transition-[opacity,transform] duration-300",
        isCollapsed ? "right-1 bottom-1" : "right-4 top-4"
      )}>
        <NotificationPopover isCollapsed={isCollapsed} tenantId={tenantId} />
      </div>
    </div>
  );
}
