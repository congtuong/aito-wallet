"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { tenantApi } from "@/lib/api";
import type { TenantResponse } from "@/lib/types";
import { CopilotSidePanel } from "@/components/CopilotSidePanel";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { shouldShowCopilotPanel } from "@/lib/copilot-panel";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  LayoutDashboard,
  Users,
  Wallet,
  Settings,
  Menu,
  LogOut,
  User,
  Trophy,
  ChevronDown,
  Building2,
  Plus,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { DynamicIslandCopilot } from "@/components/DynamicIslandCopilot";
import { AppSidebar } from "@/components/AppSidebar";

import {
  QuickActionProvider,
  useQuickAction,
} from "@/lib/quick-action-context";
import { QuickActionOverlay } from "@/components/QuickActionOverlay";

import { Bell } from "lucide-react";
import { NotificationPopover } from "@/components/NotificationPopover";
import {
  CopilotSessionProvider,
  useCopilotSession,
} from "@/lib/copilot-session-context";
import { CopilotKitBoundary } from "@/components/CopilotKitBoundary";

function CopilotWrapper({ children }: { children: React.ReactNode }) {
  const { sessionId } = useCopilotSession();
  return (
    <CopilotKitBoundary sessionId={sessionId}>{children}</CopilotKitBoundary>
  );
}

function AppLayoutContent({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, logout, isLoading } = useAuth();
  const { isOpen: isQuickActionOpen, close: closeQuickAction } =
    useQuickAction();
  const [tenants, setTenants] = useState<TenantResponse[]>([]);

  useEffect(() => {
    if (!isLoading && !user) {
      router.push("/login");
    }
  }, [isLoading, router, user]);

  useEffect(() => {
    if (!user) return;
    tenantApi
      .list()
      .then(setTenants)
      .catch(() => {});
  }, [user]);

  // Extract tenantId from pathname if it exists
  const tenantIdMatch = pathname.match(/^\/t\/([^/]+)/);
  const tenantId = tenantIdMatch ? tenantIdMatch[1] : "";
  const [isCollapsed, setIsCollapsed] = useState(false);
  const showCopilotPanel = shouldShowCopilotPanel(pathname) && !!tenantId;

  if (isLoading || !user) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="text-lg">Loading...</div>
      </div>
    );
  }

  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(href + "/");

  const navItems = [
    {
      href: `/t/${tenantId}/dashboard`,
      label: "Dashboard",
      icon: LayoutDashboard,
    },
    { href: `/t/${tenantId}/finance`, label: "Finance", icon: Wallet },
    { href: `/t/${tenantId}/members`, label: "Community", icon: Users },
    { href: `/t/${tenantId}/settings`, label: "Settings", icon: Settings },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* Sidebar - Desktop */}
      <AppSidebar
        tenantId={tenantId}
        tenant={tenants.find((t) => t.id === tenantId)}
        tenants={tenants}
        user={user}
        onLogout={logout}
        isCollapsed={isCollapsed}
        onToggleCollapse={() => setIsCollapsed(!isCollapsed)}
      />

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0 overflow-x-auto overflow-y-hidden">
        {/* Mobile Header */}
        <header className="flex h-16 items-center justify-between border-b bg-card/50 backdrop-blur-md px-4 md:hidden sticky top-0 z-50">
          <div className="flex items-center gap-2 overflow-hidden mr-2">
            <Trophy className="h-6 w-6 text-primary shrink-0" />
            <div className="flex flex-col leading-none overflow-hidden">
              <span className="font-heading font-bold tracking-tight">
                CourtPay
              </span>
              {tenants.find((t) => t.id === tenantId) && (
                <span className="text-[10px] text-muted-foreground font-black uppercase truncate">
                  {tenants.find((t) => t.id === tenantId)?.name}
                </span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-1">
            {tenantId && <NotificationPopover tenantId={tenantId} />}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon" className="rounded-xl">
                  <Menu className="h-5 w-5" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                align="end"
                className="w-72 rounded-2xl p-2 shadow-2xl border-primary/5"
              >
                <DropdownMenuLabel className="px-4 py-2 text-xs uppercase tracking-widest text-muted-foreground font-black">
                  Navigation
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const active = isActive(item.href);
                  return (
                    <DropdownMenuItem
                      key={item.href}
                      asChild
                      className={`rounded-xl mb-1 p-3 ${active ? "bg-primary/10 text-primary" : ""}`}
                    >
                      <Link
                        href={item.href}
                        className="flex items-center gap-3"
                      >
                        <Icon className="h-4 w-4" />
                        <span className="font-bold">{item.label}</span>
                      </Link>
                    </DropdownMenuItem>
                  );
                })}

                <DropdownMenuSeparator />
                <DropdownMenuLabel className="px-4 py-2 text-xs uppercase tracking-widest text-muted-foreground font-black">
                  My Groups
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <div className="max-h-48 overflow-y-auto px-1">
                  {tenants.map((t) => (
                    <DropdownMenuItem
                      key={t.id}
                      asChild
                      className={`rounded-xl mb-1 p-3 ${t.id === tenantId ? "bg-primary/5 text-primary" : ""}`}
                    >
                      <Link
                        href={`/t/${t.id}/dashboard`}
                        className="flex items-center gap-3"
                      >
                        <Building2 className="h-4 w-4" />
                        <span className="font-bold truncate">{t.name}</span>
                      </Link>
                    </DropdownMenuItem>
                  ))}
                  <DropdownMenuItem asChild className="rounded-xl mb-1 p-3">
                    <Link href="/join" className="flex items-center gap-3">
                      <div className="h-6 w-6 rounded-lg bg-emerald-500/10 flex items-center justify-center">
                        <Plus className="h-3 w-3 text-emerald-500" />
                      </div>
                      <span className="font-bold">Join New Group</span>
                    </Link>
                  </DropdownMenuItem>
                </div>

                <DropdownMenuSeparator />
                <DropdownMenuLabel className="px-4 py-2 text-xs uppercase tracking-widest text-muted-foreground font-black">
                  My Account
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem asChild className="rounded-xl p-3">
                  <Link href="/profile" className="flex items-center gap-3">
                    <User className="h-4 w-4" />
                    <span className="font-bold">Profile</span>
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuItem
                  onClick={logout}
                  className="rounded-xl p-3 text-destructive focus:bg-destructive/10 focus:text-destructive"
                >
                  <LogOut className="mr-2 h-4 w-4" />
                  <span className="font-bold">Logout</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        {/* Main Content */}
        <main className="flex-1 overflow-auto p-4 md:p-8 bg-slate-50/50 custom-scrollbar">
          <div className="max-w-6xl mx-auto">{children}</div>
        </main>
      </div>

      <QuickActionOverlay tenantId={tenantId} />

      {showCopilotPanel && <CopilotSidePanel tenantId={tenantId} />}
      {showCopilotPanel && <DynamicIslandCopilot tenantId={tenantId} />}
    </div>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const tenantIdMatch = pathname.match(/^\/t\/([^/]+)/);
  const tenantId = tenantIdMatch ? tenantIdMatch[1] : undefined;

  return (
    <QuickActionProvider>
      <CopilotSessionProvider tenantId={tenantId}>
        <CopilotWrapper>
          <AppLayoutContent>{children}</AppLayoutContent>
        </CopilotWrapper>
      </CopilotSessionProvider>
    </QuickActionProvider>
  );
}
