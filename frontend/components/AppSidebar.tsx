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
  PanelLeftClose,
  PanelLeftOpen,
  Receipt
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { NotificationPopover } from "@/components/NotificationPopover";
import { cn } from "@/lib/utils";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { TenantResponse, UserResponse } from "@/lib/types";

interface AppSidebarProps {
  tenantId: string;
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
  const pathname = usePathname();
  const navRef = useRef<HTMLElement>(null);
  const itemsRef = useRef<(HTMLDivElement | null)[]>([]);

  const isActive = (href: string) => pathname === href || pathname.startsWith(href + '/');

  const navItems = [
    { href: `/t/${tenantId}/dashboard`, label: "Dashboard", icon: LayoutDashboard },
    { href: `/t/${tenantId}/finance`, label: "Finance", icon: Wallet },
    { href: `/t/${tenantId}/debts`, label: "Debts", icon: Receipt },
    { href: `/t/${tenantId}/members`, label: "Community", icon: Users },
    { href: `/t/${tenantId}/settings`, label: "Settings", icon: Settings },
  ];

  useEffect(() => {
    if (navRef.current) {
      gsap.to(navRef.current, {
        width: isCollapsed ? "5rem" : "18rem",
        duration: 0.4,
        ease: "power3.inOut"
      });
    }
  }, [isCollapsed]);

  useEffect(() => {
    if (navRef.current) {
      gsap.fromTo(
        itemsRef.current.filter(Boolean),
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
  }, [tenantId]);

  return (
    <aside
      ref={navRef}
      className={cn(
        "hidden flex-col border-r bg-card/50 backdrop-blur-xl md:flex relative shrink-0",
        isCollapsed ? 'w-20' : 'w-72'
      )}
    >
      {/* Collapse Toggle Button */}
      <Button
        variant="ghost"
        size="icon"
        onClick={onToggleCollapse}
        className="absolute -right-3 top-24 h-6 w-6 rounded-full border bg-background shadow-md z-50 hover:bg-accent"
      >
        {isCollapsed ? <ChevronRight className="h-3 w-3" /> : <ChevronLeft className="h-3 w-3" />}
      </Button>

      {/* Brand Header */}
      <div className={cn(
        "flex h-20 items-center border-b transition-all duration-300",
        isCollapsed ? "justify-center px-2" : "gap-3 px-8"
      )}>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-lg shadow-primary/20">
          <Trophy className="h-6 w-6" />
        </div>
        <div className={cn(
          "transition-all duration-300 ease-in-out flex flex-col overflow-hidden",
          isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs"
        )}>
          <span className="block text-xl font-heading font-bold tracking-tight whitespace-nowrap">CourtPay</span>
          <span className="block text-[10px] uppercase tracking-[0.2em] text-muted-foreground font-black whitespace-nowrap">Group Manager</span>
        </div>
      </div>

      {/* Group Selector */}
      <div className={cn("p-4 transition-all duration-300", isCollapsed ? 'p-2' : 'px-6')}>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="outline"
              className={cn(
                "w-full h-14 justify-start gap-3 rounded-2xl border-primary/5 bg-background/50 hover:bg-accent transition-all duration-300",
                isCollapsed ? 'h-12 justify-center gap-0 px-0' : 'px-4'
              )}
            >
              <div className="h-8 w-8 rounded-xl bg-primary/5 flex items-center justify-center shrink-0">
                <Building2 className="h-4 w-4 text-primary" />
              </div>
              <div className={cn(
                "flex flex-col items-start transition-all duration-300 ease-in-out overflow-hidden",
                isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs ml-2"
              )}>
                <span className="text-[10px] uppercase font-bold text-muted-foreground leading-none mb-1 whitespace-nowrap">Active Group</span>
                <span className="text-sm font-bold truncate whitespace-nowrap">
                  {tenant?.name ?? "Select Group"}
                </span>
              </div>
              <ChevronDown className={cn(
                "ml-auto h-4 w-4 shrink-0 opacity-50 transition-all duration-300",
                isCollapsed ? "opacity-0 scale-0 w-0" : "opacity-50 scale-100 w-4"
              )} />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align={isCollapsed ? "center" : "start"} className="w-64 rounded-2xl p-2 border-primary/5 shadow-2xl">
            <DropdownMenuLabel className="px-4 py-2 text-xs uppercase tracking-widest text-muted-foreground font-black">My Groups</DropdownMenuLabel>
            <DropdownMenuSeparator className="bg-primary/5" />
            {tenants.map((t) => (
              <DropdownMenuItem
                key={t.id}
                asChild
                className={`rounded-xl mb-1 p-3 cursor-pointer ${t.id === tenantId ? "bg-primary/10 text-primary" : "hover:bg-accent"}`}
              >
                <Link href={`/t/${t.id}/dashboard`} className="flex items-center gap-3">
                  <Building2 className="h-4 w-4" />
                  <span className="font-bold">{t.name}</span>
                </Link>
              </DropdownMenuItem>
            ))}
            <DropdownMenuSeparator className="bg-primary/5" />
            <DropdownMenuItem asChild className="rounded-xl p-3 cursor-pointer">
              <Link href="/join" className="flex items-center gap-3">
                <div className="h-6 w-6 rounded-lg bg-emerald-500/10 flex items-center justify-center">
                  <LayoutDashboard className="h-3 w-3 text-emerald-500" />
                </div>
                <span className="font-bold">Join New Group</span>
              </Link>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {/* Notifications - Below Group Selector */}
      {tenantId && (
        <div className={cn("px-4 pb-2 transition-all duration-300", isCollapsed ? 'px-2' : 'px-6')}>
          <div className={cn(
            "flex items-center gap-3 rounded-2xl border border-primary/5 bg-background/30 p-2",
            isCollapsed ? "justify-center gap-0 p-0 h-12" : "justify-between px-3 h-14"
          )}>
              <span className={cn(
                "text-xs font-bold text-muted-foreground uppercase tracking-widest pl-1 transition-all duration-300 whitespace-nowrap overflow-hidden inline-block",
                isCollapsed ? "opacity-0 max-w-0 -translate-x-2" : "opacity-100 max-w-xs translate-x-0"
              )}>
                Inbox
              </span>
            <NotificationPopover tenantId={tenantId} />
          </div>
        </div>
      )}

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
                    "group w-full h-12 justify-start gap-4 rounded-xl transition-all duration-300 relative overflow-hidden",
                    isCollapsed ? 'justify-center gap-0 px-0' : 'px-4',
                    active
                      ? "bg-primary text-primary-foreground shadow-lg shadow-primary/20"
                      : "text-muted-foreground hover:bg-primary/5 hover:text-primary"
                  )}
                >
                  <Icon className={`h-5 w-5 shrink-0 transition-transform duration-300 group-hover:scale-110 ${active ? "animate-pulse" : ""}`} />
                  <span className={cn(
                    "font-bold tracking-tight transition-all duration-300 whitespace-nowrap overflow-hidden inline-block",
                    isCollapsed ? "opacity-0 max-w-0 -translate-x-2" : "opacity-100 max-w-xs translate-x-0"
                  )}>
                    {item.label}
                  </span>
                  {active && (
                    <div className={cn(
                      "absolute right-4 h-1.5 w-1.5 rounded-full bg-white animate-ping transition-all duration-300",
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
        <Separator className="mb-6 opacity-20" />

        {/* User Card */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              className={cn(
                "w-full h-16 justify-start gap-3 rounded-2xl hover:bg-accent group transition-all",
                isCollapsed ? 'justify-center gap-0 px-0' : 'p-2'
              )}
            >
              <div className="h-12 w-12 shrink-0 rounded-xl bg-gradient-to-br from-primary to-indigo-600 flex items-center justify-center text-white shadow-lg group-hover:rotate-6 transition-transform">
                <UserIcon className="h-6 w-6" />
              </div>
              <div className={cn(
                "flex flex-col items-start transition-all duration-300 ease-in-out overflow-hidden",
                isCollapsed ? "opacity-0 -translate-x-4 max-w-0 pointer-events-none" : "opacity-100 translate-x-0 max-w-xs ml-2"
              )}>
                <span className="text-sm font-black truncate whitespace-nowrap">{user?.name}</span>
                <span className="text-[10px] text-muted-foreground uppercase font-bold tracking-tighter truncate whitespace-nowrap">
                  {user?.email}
                </span>
              </div>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" side={isCollapsed ? "right" : "bottom"} className="w-64 rounded-2xl p-2 border-primary/5 shadow-2xl">
            <DropdownMenuLabel className="px-4 py-2">Account Management</DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild className="rounded-xl p-3 cursor-pointer">
              <Link href="/profile" className="flex items-center gap-3">
                <UserIcon className="h-4 w-4" />
                <span className="font-bold">Profile Settings</span>
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem
              onClick={onLogout}
              className="rounded-xl p-3 cursor-pointer text-destructive focus:bg-destructive/10 focus:text-destructive"
            >
              <LogOut className="mr-2 h-4 w-4" />
              <span className="font-bold">Sign Out</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </aside>
  );
}
