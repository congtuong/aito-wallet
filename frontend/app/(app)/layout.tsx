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
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        {/* Mobile Header */}
        <header className="flex h-16 items-center justify-between border-b bg-card/50 backdrop-blur-md px-4 md:hidden">
          <div className="flex items-center gap-2">
            <Trophy className="h-6 w-6 text-primary" />
            <span className="font-heading font-bold tracking-tight">
              CourtPay
            </span>
          </div>
          <div className="flex items-center gap-2">
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon" className="rounded-xl">
                  <Menu className="h-5 w-5" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                align="end"
                className="w-64 rounded-2xl p-2 shadow-2xl border-primary/5"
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
        <main className="flex-1 overflow-y-auto p-8 bg-slate-50/50">
          <div className="max-w-6xl mx-auto">{children}</div>
        </main>
      </div>

      <QuickActionOverlay tenantId={tenantId} />

      {showCopilotPanel && <CopilotSidePanel tenantId={tenantId} />}
      <DynamicIslandCopilot tenantId={tenantId} />
    </div>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <QuickActionProvider>
      <AppLayoutContent>{children}</AppLayoutContent>
    </QuickActionProvider>
  );
}
