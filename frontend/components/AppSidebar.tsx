"use client";

import { useRef, useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import gsap from "gsap";
import {
  LayoutDashboard,
  Users,
  Wallet,
  Settings,
  Trophy,
  ChevronDown,
  Building2,
  User as UserIcon,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Receipt,
  Plus,
  HelpCircle
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { cn } from "@/lib/utils";
import { useLocale } from "@/lib/locale-context";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { TenantResponse } from "@/lib/types";

import { NotificationPopover } from "@/components/NotificationPopover";

interface AppSidebarProps {
  tenantId?: string;
  tenant?: TenantResponse | null;
  tenants?: TenantResponse[];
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
  const navRef = useRef<HTMLElement>(null);
  const itemsRef = useRef<(HTMLDivElement | null)[]>([]);

  const isActive = (href: string) => pathname === href || pathname.startsWith(href + '/');

  const navItems = [
    ...(tenantId
      ? [
          { href: `/t/${tenantId}/dashboard`, label: t('common.dashboard'), icon: LayoutDashboard },
          { href: `/t/${tenantId}/finance`, label: t('common.finance'), icon: Wallet },
          { href: `/t/${tenantId}/debts`, label: t('common.debts'), icon: Receipt },
          { href: `/t/${tenantId}/members`, label: t('common.community'), icon: Users },
          { href: `/t/${tenantId}/settings`, label: t('common.settings'), icon: Settings },
        ]
      : []),
    { href: "/guide", label: t('common.userGuide'), icon: HelpCircle },
  ];

  useEffect(() => {
    const ctx = gsap.context(() => {
      if (navRef.current) {
        gsap.to(navRef.current, {
          width: isCollapsed ? "5rem" : "18rem",
          duration: 0.4,
          ease: "power3.inOut"
        });
      }
    });
    return () => ctx.revert();
  }, [isCollapsed]);

  useEffect(() => {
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
            ease: "power2.out"
          }
        );
      }
    });
    return () => ctx.revert();
  }, [tenantId]);

  return (
    <aside
      ref={navRef}
      className={cn(
        "relative z-30 hidden shrink-0 flex-col border-r border-slate-200/50 bg-white/60 backdrop-blur-md dark:border-slate-700/40 dark:bg-slate-900/80 md:flex",
        isCollapsed ? 'w-20' : 'w-72'
      )}
    >
      {/* Collapse Toggle Button */}
      <Button
        variant="ghost"
        size="icon"
        onClick={onToggleCollapse}
        className="absolute -right-3 top-24 z-50 h-6 w-6 rounded-full border border-slate-200 bg-white shadow-md transition-all hover:scale-110 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700"
      >
        {isCollapsed ? <ChevronRight className="h-3 w-3 text-slate-400" /> : <ChevronLeft className="h-3 w-3 text-slate-400" />}
      </Button>

      {/* Brand Header */}
      <div className={cn(
        "relative flex h-20 items-center border-b border-slate-200/50 transition-all duration-300",
        isCollapsed ? "justify-center px-2" : "gap-3 px-8"
      )}>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-lg">
          <Trophy className="h-6 w-6" />
        </div>
        <div className={cn(
          "transition-all duration-300 ease-in-out flex flex-col overflow-hidden",
          isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs"
        )}>
          <span className="block whitespace-nowrap text-xl font-bold tracking-tight text-foreground">CourtPay</span>
          <span className="block text-[10px] uppercase tracking-[0.2em] text-primary font-black whitespace-nowrap">Group Manager</span>
        </div>
        <div className={cn(
          "absolute transition-all duration-300",
          isCollapsed ? "right-1 bottom-1" : "right-4 top-4"
        )}>
          <NotificationPopover isCollapsed={isCollapsed} />
        </div>
      </div>

      {/* Group Selector */}
      <div className={cn("p-4 transition-all duration-300", isCollapsed ? 'p-2' : 'px-6')}>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="outline"
              className={cn(
                "h-14 w-full justify-start gap-3 rounded-[2rem] border-slate-200/50 bg-white/50 transition-all duration-300 hover:bg-white hover:shadow-lg dark:border-slate-700/40 dark:bg-slate-800/70 dark:hover:bg-slate-800",
                isCollapsed ? 'h-12 justify-center gap-0 px-0' : 'px-4'
              )}
            >
              <div className="h-8 w-8 rounded-xl bg-muted flex items-center justify-center shrink-0">
                <Building2 className="h-4 w-4 text-muted-foreground" />
              </div>
              <div className={cn(
                "flex flex-col items-start transition-all duration-300 ease-in-out overflow-hidden",
                isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs ml-2"
              )}>
                 <span className="text-[10px] uppercase font-bold text-muted-foreground leading-none mb-1 whitespace-nowrap tracking-wider">{t('app.nav.myGroups')}</span>
                 <span className="text-sm font-bold text-foreground truncate whitespace-nowrap">
                   {tenant?.name ?? t('common.selectGroup')}
                 </span>
              </div>
              <ChevronDown className={cn(
                "ml-auto h-4 w-4 shrink-0 opacity-30 transition-all duration-300",
                isCollapsed ? "opacity-0 scale-0 w-0" : "opacity-30 scale-100 w-4"
              )} />
            </Button>
          </DropdownMenuTrigger>
           <DropdownMenuContent align={isCollapsed ? "center" : "start"} className="w-64 rounded-[2rem] border border-white/50 bg-white/95 p-2 shadow-2xl backdrop-blur-xl dark:border-slate-700/40 dark:bg-slate-900/95">
            <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-slate-400 font-black">{t('app.nav.myGroups')}</DropdownMenuLabel>
            <DropdownMenuSeparator className="opacity-50" />
            {tenants.map((t) => (
              <DropdownMenuItem
                key={t.id}
                asChild
                className={`rounded-2xl mb-1 p-3 cursor-pointer transition-all ${t.id === tenantId ? "bg-primary/10 text-primary border border-primary/20" : "hover:bg-muted"}`}
              >
                <Link href={`/t/${t.id}/dashboard`} className="flex items-center gap-3">
                  <Building2 className="h-4 w-4" />
                  <span className="font-bold">{t.name}</span>
                </Link>
              </DropdownMenuItem>
            ))}
            <DropdownMenuSeparator className="opacity-50" />
            <DropdownMenuItem asChild className="rounded-2xl p-3 cursor-pointer hover:bg-emerald-50 group">
              <Link href="/init" className="flex items-center gap-3">
                <div className="h-8 w-8 rounded-xl bg-emerald-500/10 flex items-center justify-center group-hover:scale-110 transition-transform">
                  <Plus className="h-4 w-4 text-emerald-500" />
                </div>
                <span className="font-bold text-emerald-600">{t('app.nav.joinGroup')}</span>
              </Link>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {/* Navigation */}
      <nav className={cn("flex-1 space-y-2 p-4 transition-all duration-300 overflow-y-auto", isCollapsed ? 'p-2' : 'p-6')}>
        {navItems.map((item, idx) => {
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
                    "group w-full h-12 justify-start gap-4 rounded-2xl transition-all duration-300 relative overflow-hidden",
                    isCollapsed ? 'justify-center gap-0 px-0' : 'px-4',
                    active
                      ? "bg-primary text-primary-foreground shadow-xl shadow-primary/10"
                      : "text-muted-foreground hover:bg-muted hover:text-foreground"
                  )}
                >
                  <Icon className={`h-5 w-5 shrink-0 transition-transform duration-300 group-hover:scale-110`} />
                  <span className={cn(
                    "font-bold tracking-tight transition-all duration-300 whitespace-nowrap overflow-hidden inline-block",
                    isCollapsed ? "opacity-0 max-w-0 -translate-x-2" : "opacity-100 max-w-xs translate-x-0"
                  )}>
                    {item.label}
                  </span>
                  {active && (
                    <div className={cn(
                      "absolute right-4 h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse",
                      isCollapsed ? "opacity-0 scale-0" : "opacity-100 scale-100"
                    )} />
                  )}
                </Button>
              </Link>
            </div>
          );
        })}
      </nav>

      <div className={cn("p-4 transition-all duration-300", isCollapsed ? 'p-2' : 'p-6')}>
        <Separator className="mb-6 opacity-50" />

        {/* User Card */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              className={cn(
                "h-16 w-full justify-start gap-3 rounded-[2rem] transition-all hover:bg-white hover:shadow-lg dark:hover:bg-slate-800",
                isCollapsed ? 'justify-center gap-0 px-0' : 'p-2'
              )}
            >
              <div className="h-12 w-12 shrink-0 rounded-2xl bg-gradient-to-br from-slate-900 to-slate-700 flex items-center justify-center text-white shadow-lg group-hover:scale-105 transition-transform">
                <UserIcon className="h-6 w-6" />
              </div>
              <div className={cn(
                "flex flex-col items-start transition-all duration-300 ease-in-out overflow-hidden",
                isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs ml-2"
              )}>
                <span className="text-sm font-black text-slate-900 dark:text-slate-100 truncate whitespace-nowrap">{user?.name}</span>
                <span className="text-[10px] text-slate-400 uppercase font-bold tracking-wider truncate whitespace-nowrap">
                  {user?.email}
                </span>
              </div>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" side={isCollapsed ? "right" : "top"} className="w-64 rounded-[2rem] border border-white/50 bg-white/95 p-2 shadow-2xl backdrop-blur-xl dark:border-slate-700/40 dark:bg-slate-900/95">
            <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-slate-400 font-black">{t('app.nav.account')}</DropdownMenuLabel>
            <DropdownMenuSeparator className="opacity-50" />
            <DropdownMenuItem asChild className="rounded-2xl p-3 cursor-pointer hover:bg-slate-50">
              <Link href="/profile" className="flex items-center gap-3">
                <UserIcon className="h-4 w-4" />
                <span className="font-bold">{t('app.nav.profile')}</span>
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem
              onClick={onLogout}
              className="rounded-2xl p-3 cursor-pointer text-rose-600 focus:bg-rose-50 focus:text-rose-600 font-bold"
            >
              <LogOut className="mr-2 h-4 w-4" />
              <span>{t('app.nav.signOut')}</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>

        <div className={cn(
          'mt-6 flex items-center gap-2',
          isCollapsed ? 'flex-col justify-center px-0' : 'justify-between px-2'
        )}>
          <LocaleToggle isCollapsed={isCollapsed} />
          <ThemeToggle isCollapsed={isCollapsed} />
        </div>
      </div>
    </aside>
  );
}
