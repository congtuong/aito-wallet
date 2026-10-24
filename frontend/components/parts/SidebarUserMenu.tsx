"use client";

import Link from "next/link";
import { LogOut, User as UserIcon } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Separator } from "@/components/settings/ui/separator";
import { cn } from "@/components/parts/helpers/utils";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";

interface SidebarUserMenuProps {
  isCollapsed: boolean;
  user?: { id?: string; name?: string; email?: string } | null;
  onLogout?: () => void;
  t: (key: string) => string;
}

export function SidebarUserMenu({
  isCollapsed,
  user,
  onLogout,
  t
}: SidebarUserMenuProps) {
  return (
    <>
      <Separator className="mb-6 opacity-50" />

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            className={cn(
              "h-16 w-full justify-start gap-3 rounded-[2rem] transition-all hover:bg-card hover:shadow-lg dark:hover:bg-card",
              isCollapsed ? 'justify-center gap-0 px-0' : 'p-2'
            )}
          >
            <div className="h-12 w-12 shrink-0 rounded-2xl bg-gradient-to-br from-foreground to-muted flex items-center justify-center text-primary-foreground shadow-lg group-hover:scale-105 transition-transform">
              <UserIcon className="h-6 w-6" />
            </div>
            <div className={cn(
              "flex flex-col items-start transition-all duration-300 ease-in-out overflow-hidden",
              isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs ml-2"
            )}>
              <span className="text-sm font-black text-foreground dark:text-foreground truncate whitespace-nowrap">{user?.name}</span>
              <span className="text-[10px] text-muted-foreground uppercase font-bold tracking-wider truncate whitespace-nowrap">
                {user?.email}
              </span>
            </div>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" side={isCollapsed ? "right" : "top"} className="w-64 rounded-[2rem] border border-border/50 bg-card/95 p-2 shadow-2xl backdrop-blur-xl dark:border-border/40 dark:bg-card/95">
          <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-muted-foreground font-black">{t('app.nav.account')}</DropdownMenuLabel>
          <DropdownMenuSeparator className="opacity-50" />
          <DropdownMenuItem asChild className="rounded-2xl p-3 cursor-pointer hover:bg-muted">
            <Link href="/profile" className="flex items-center gap-3">
              <UserIcon className="h-4 w-4" />
              <span className="font-bold">{t('app.nav.profile')}</span>
            </Link>
          </DropdownMenuItem>
          <DropdownMenuItem
            onClick={onLogout}
            className="rounded-2xl p-3 cursor-pointer text-destructive focus:bg-destructive/10 focus:text-destructive font-bold"
          >
            <LogOut className="mr-2 h-4 w-4" />
            <span>{t('app.nav.signOut')}</span>
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </>
  );
}
