"use client";

import { useEffect, useState, useRef } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/cash-out/context/auth";
import { tenantApi } from "@/components/settings/api/tenant";
import type { TenantListResponse } from "@/components/settings/types/tenant";
import { Button } from "@/components/members/ui/button";
import { shouldShowCopilotPanel } from "@/lib/copilot/copilot-panel";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";
import { Menu, LogOut, User, Trophy, Building2, Plus } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

// CopilotKit runtime (~80KB+ for graphql client + chat UI) loads on demand.
// First paint ships a tiny stub until the user actually opens the panel.
const CopilotSidePanel = dynamic(
  () => import("@/components/CopilotSidePanel").then((m) => m.CopilotSidePanel),
  { ssr: false },
);
const DynamicIslandCopilot = dynamic(
  () =>
    import("@/components/DynamicIslandCopilot").then(
      (m) => m.DynamicIslandCopilot,
    ),
  { ssr: false },
);
import { AppSidebar } from "@/components/AppSidebar";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";

import { QuickActionProvider } from "@/components/parts/context/quick-action-context";
import { QuickActionOverlay } from "@/components/QuickActionOverlay";

import { NotificationPopover } from "@/components/NotificationPopover";
import {
  CopilotSessionProvider,
  useCopilotSession,
} from "@/lib/context/copilot-session-context";
import { CopilotKitBoundary } from "@/components/CopilotKitBoundary";
import { useLocale } from "@/components/members/context/locale-context";
import { allNavItems } from "@/lib/helpers/nav-config";
import { useCurrentTenant } from "@/lib/hooks/use-current-tenant";
import { PageTransition } from "@/components/motion/PageTransition";
import { EmailVerificationBanner } from "./components/EmailVerificationBanner";

function CopilotWrapper({
  children,
  tenantId,
}: {
  children: React.ReactNode;
  tenantId?: string;
}) {
  const { sessionId } = useCopilotSession();
  return (
    <CopilotKitBoundary sessionId={sessionId} tenantId={tenantId}>
      {children}
    </CopilotKitBoundary>
  );
}

function AppLayoutContent({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, logout, isLoading } = useAuth();
  const [tenants, setTenants] = useState<TenantListResponse[]>([]);
  const [hasLoadedTenants, setHasLoadedTenants] = useState(false);
  const { t } = useLocale();
  const { urlTenantId, tenantId: resolvedTenantId } = useCurrentTenant();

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
      .catch(() => {})
      .finally(() => setHasLoadedTenants(true));
  }, [user]);

  const isTenantScopedRoute = Boolean(urlTenantId);
  const requestedTenantId = resolvedTenantId;

  const hasAttemptedFetch = useRef(false);
  useEffect(() => {
    if (
      requestedTenantId &&
      !tenants.some((t) => t.id === requestedTenantId) &&
      !hasAttemptedFetch.current
    ) {
      hasAttemptedFetch.current = true;
      tenantApi
        .list()
        .then(setTenants)
        .catch(() => {})
        .finally(() => setHasLoadedTenants(true));
    }
  }, [requestedTenantId, tenants]);

  // Reset fetch flag when tenantId changes from URL
  useEffect(() => {
    hasAttemptedFetch.current = false;
  }, [urlTenantId]);

  const [isCollapsed, setIsCollapsed] = useState(false);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    requestAnimationFrame(() => setMounted(true));
  }, []);

  // Only use a tenant when it exists in the fetched list.
  const currentTenant = tenants.find((t) => t.id === requestedTenantId);
  const tenantId = currentTenant?.id;
  const showCopilotPanel =
    mounted && shouldShowCopilotPanel(pathname) && !!tenantId;

  // Only block rendering for tenant-scoped routes while tenant metadata is still loading.
  const isWaitingForTenant = isTenantScopedRoute && !hasLoadedTenants;

  useEffect(() => {
    if (!mounted || !user || !isTenantScopedRoute || isWaitingForTenant) {
      return;
    }

    if (!currentTenant) {
      router.push("/t/new");
    }
  }, [
    currentTenant,
    isTenantScopedRoute,
    isWaitingForTenant,
    mounted,
    router,
    user,
  ]);

  if (!mounted || isLoading || !user || isWaitingForTenant) {
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-4">
          <div className="h-12 w-12 rounded-2xl bg-slate-900 flex items-center justify-center text-white shadow-xl animate-bounce">
            <Trophy className="h-6 w-6" />
          </div>
          <div className="text-lg font-bold text-slate-900 animate-pulse">
            {isWaitingForTenant
              ? t("app.loading.syncGroup")
              : t("app.loading.initializing")}
          </div>
        </div>
      </div>
    );
  }

  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(href + "/");

  // Single source of truth from lib/nav-config (P2 dedupe).
  const navItems = allNavItems(tenantId, t).map((it) => ({
    href: it.href,
    label: t(it.labelKey),
    icon: it.icon,
  }));

  return (
    <div className="flex h-screen overflow-hidden bg-transparent">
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
      <div className="flex flex-1 flex-col min-w-0 overflow-x-auto overflow-y-hidden relative z-10">
        {/* Mobile Header */}
        <header className="sticky top-0 z-50 flex h-16 items-center justify-between border-b border-slate-200/50 bg-white/40 px-4 backdrop-blur-xl dark:border-slate-700/40 dark:bg-slate-900/70 md:hidden">
          <div className="flex items-center gap-2 overflow-hidden mr-2">
            <div className="w-8 h-8 rounded-xl bg-slate-900 flex items-center justify-center shadow-lg">
              <Trophy className="h-5 w-5 text-white shrink-0" />
            </div>
            <div className="flex flex-col leading-none overflow-hidden">
              <span className="font-bold tracking-tight text-slate-900">
                {t("common.courtpay")}
              </span>
              {currentTenant && (
                <span className="text-[10px] text-emerald-600 font-black uppercase truncate">
                  {currentTenant.name}
                </span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-1">
            <NotificationPopover />
            <LocaleToggle />
            <ThemeToggle />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="rounded-2xl hover:bg-white/50"
                >
                  <Menu className="h-5 w-5" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                align="end"
                className="w-72 rounded-[2rem] border border-white/50 bg-white/90 p-2 shadow-2xl backdrop-blur-xl dark:border-slate-700/40 dark:bg-slate-900/90"
              >
                <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-slate-400 font-black">
                  {t("app.mobile.navigation")}
                </DropdownMenuLabel>
                <DropdownMenuSeparator className="opacity-50" />
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const active = isActive(item.href);
                  return (
                    <DropdownMenuItem
                      key={item.href}
                      asChild
                      className={`rounded-2xl mb-1 p-3 transition-all ${active ? "bg-slate-900 text-white shadow-lg" : "hover:bg-slate-100"}`}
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

                <DropdownMenuSeparator className="opacity-50" />
                <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-slate-400 font-black">
                  {t("app.nav.myGroups")}
                </DropdownMenuLabel>
                <DropdownMenuSeparator className="opacity-50" />
                <div className="max-h-48 overflow-y-auto px-1">
                  {tenants.map((t) => (
                    <DropdownMenuItem
                      key={t.id}
                      asChild
                      className={`rounded-2xl mb-1 p-3 ${t.id === tenantId ? "bg-emerald-50 text-emerald-600 border border-emerald-100" : "hover:bg-slate-100"}`}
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
                  <DropdownMenuItem
                    asChild
                    className="rounded-2xl mb-1 p-3 hover:bg-emerald-50 group"
                  >
                    <Link href="/t/new" className="flex items-center gap-3">
                      <div className="h-8 w-8 rounded-xl bg-emerald-500/10 flex items-center justify-center group-hover:scale-110 transition-transform">
                        <Plus className="h-4 w-4 text-emerald-500" />
                      </div>
                      <span className="font-bold text-emerald-600">
                        {t("app.nav.joinGroup")}
                      </span>
                    </Link>
                  </DropdownMenuItem>
                </div>

                <DropdownMenuSeparator className="opacity-50" />
                <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-slate-400 font-black">
                  {t("app.nav.account")}
                </DropdownMenuLabel>
                <DropdownMenuSeparator className="opacity-50" />
                <DropdownMenuItem
                  asChild
                  className="rounded-2xl p-3 hover:bg-slate-100"
                >
                  <Link href="/profile" className="flex items-center gap-3">
                    <User className="h-4 w-4" />
                    <span className="font-bold">{t("app.nav.profile")}</span>
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuItem
                  onClick={logout}
                  className="rounded-2xl p-3 text-rose-600 focus:bg-rose-50 focus:text-rose-600 font-bold"
                >
                  <LogOut className="mr-2 h-4 w-4" />
                  <span>{t("app.nav.signOut")}</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        {/* Verification banner (only renders when email_verified=false) */}
        <EmailVerificationBanner />

        {/* Main Content */}
        <main
          id="main"
          className="flex-1 overflow-auto p-4 md:p-8 custom-scrollbar relative z-0"
        >
          <div className="max-w-6xl mx-auto overflow-x-hidden">
            <PageTransition>{children}</PageTransition>
          </div>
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
        <CopilotWrapper tenantId={tenantId}>
          <AppLayoutContent>{children}</AppLayoutContent>
        </CopilotWrapper>
      </CopilotSessionProvider>
    </QuickActionProvider>
  );
}
