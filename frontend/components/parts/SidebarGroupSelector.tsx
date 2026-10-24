"use client";

import Link from "next/link";
import { Building2, ChevronDown, Plus } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";
import type { TenantListResponse } from "@/components/settings/types/tenant";

interface SidebarGroupSelectorProps {
  isCollapsed: boolean;
  tenantId?: string;
  tenant?: TenantListResponse | null;
  tenants: TenantListResponse[];
  t: (key: string) => string;
}

export function SidebarGroupSelector({
  isCollapsed,
  tenantId,
  tenant,
  tenants,
  t
}: SidebarGroupSelectorProps) {
  return (
    <div className={cn("p-4 transition-[padding] duration-300", isCollapsed ? 'p-2' : 'px-6')}>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="outline"
            className={cn(
              "h-12 w-full justify-start gap-3 rounded-lg border-border/50 bg-card/50 transition-[box-shadow] duration-300 hover:bg-card hover:shadow-lg dark:border-border/40 dark:bg-card/70 dark:hover:bg-card",
              isCollapsed ? 'h-12 justify-center gap-0 px-0' : 'px-4'
            )}
          >
            <div className="h-8 w-8 rounded-xl bg-muted flex items-center justify-center shrink-0">
              <Building2 className="h-4 w-4 text-muted-foreground" />
            </div>
            <div className={cn(
              "flex flex-col items-start transition-[grid-template-rows] duration-300 ease-in-out overflow-hidden",
              isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs ml-2"
            )}>
 <span className="text-xs font-medium font-bold text-foreground/70 leading-none mb-1 whitespace-nowrap">{t('app.nav.myGroups')}</span>
              <span className="text-sm font-bold text-foreground truncate whitespace-nowrap">
                {tenant?.name ?? t('common.selectGroup')}
              </span>
            </div>
            <ChevronDown className={cn(
              "ml-auto h-4 w-4 shrink-0 text-foreground/60 transition-transform duration-300",
              isCollapsed ? "opacity-0 scale-0 w-0" : "opacity-100 scale-100 w-4"
            )} />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align={isCollapsed ? "center" : "start"} className="w-64 rounded-[2rem] border border-border/50 bg-card/95 p-2 shadow-2xl backdrop-blur-xl dark:border-border/40 dark:bg-card/95">
          <DropdownMenuLabel className="px-4 py-2 text-xs font-medium text-muted-foreground  text-muted-foreground font-black">{t('app.nav.myGroups')}</DropdownMenuLabel>
          <DropdownMenuSeparator className="opacity-50" />
          {tenants.map((item) => (
            <DropdownMenuItem
              key={item.id}
              asChild
              className={`rounded-lg mb-1 p-2 cursor-pointer transition-colors ${item.id === tenantId ? "bg-primary/10 text-primary border border-primary/20" : "hover:bg-muted"}`}
            >
              <Link href={`/t/${item.id}/dashboard`} className="flex items-center gap-3">
                <Building2 className="h-4 w-4" />
                <span className="font-bold">{item.name}</span>
              </Link>
            </DropdownMenuItem>
          ))}
          <DropdownMenuSeparator className="opacity-50" />
          <DropdownMenuItem asChild className="rounded-2xl p-3 cursor-pointer hover:bg-primary/10 group">
            <Link href="/t/new" className="flex items-center gap-3">
              <div className="h-8 w-8 rounded-xl bg-primary/10 flex items-center justify-center group-hover:scale-110 transition-transform">
                <Plus className="h-4 w-4 text-primary" />
              </div>
              <span className="font-bold text-foreground group-hover:text-primary transition-colors">{t('app.nav.joinGroup')}</span>
            </Link>
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}
