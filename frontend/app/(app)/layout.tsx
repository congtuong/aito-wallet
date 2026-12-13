"use client";

import { useEffect, useState, useRef } from "react";
import gsap from "gsap";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/cash-out/context/auth";
import { tenantApi } from "@/components/settings/api/tenant";
import { memberApi } from "@/components/members/api/member";
import { isStaffRole } from "@/lib/helpers/roles";
import { memberSurfaceRedirectPath } from "@/lib/helpers/member-surface";
import type { TenantListResponse } from "@/components/settings/types/tenant";
import { shouldShowCopilotPanel } from "@/lib/copilot/copilot-panel";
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
import { BrandMark } from "@/components/BrandMark";
import { AppSidebar } from "@/components/AppSidebar";
import { AppMobileHeader } from "@/components/parts/AppMobileHeader";
import { MobileTabBar } from "@/components/parts/MobileTabBar";

import { QuickActionProvider } from "@/components/parts/context/quick-action-context";
import { QuickActionOverlay } from "@/components/QuickActionOverlay";
import { emitDataRefresh } from "@/lib/hooks/use-data-refresh";

import {
  CopilotSessionProvider,
  useCopilotSession,
} from "@/lib/context/copilot-session-context";
import { CopilotKitBoundary } from "@/components/CopilotKitBoundary";
import { useLocale } from "@/components/members/context/locale-context";
import { allNavItems } from "@/lib/helpers/nav-config";
import { sessionView } from "@/lib/helpers/session-view";
import { SessionUnavailable } from "@/components/auth/SessionUnavailable";
import { useCurrentTenant } from "@/lib/hooks/use-current-tenant";
import { PageTransition } from "@/components/motion/PageTransition";
import { useMediaQuery } from "@/lib/hooks/use-media-query";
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
  const { user, logout, hasCheckedSession, sessionUnavailable, retrySession } =
    useAuth();
  const session = sessionView({ hasCheckedSession, sessionUnavailable, user });
  const [tenants, setTenants] = useState<TenantListResponse[]>([]);
  const [hasLoadedTenants, setHasLoadedTenants] = useState(false);
  const { t } = useLocale();
  const { urlTenantId, tenantId: resolvedTenantId } = useCurrentTenant();

  // Duo shell: the mobile header carries a liquid scroll-progress line.
  // GSAP writes a compositor-only scaleX so the scroller never re-lays out.
  const mainRef = useRef<HTMLElement>(null);
  const progressRef = useRef<HTMLDivElement>(null);
  // The desktop rail is `hidden` on phones but would still mount its menus
  // and hover effects; keep it out of the phone tree entirely.
  const isCompact = useMediaQuery("(max-width: 767px)");

  // Staff (owner/admin/tenant_admin) use the management shell; members and
  // ghosts are sent to the share-page portal instead. The result is keyed by
  // tenant so a tenant switch counts as "not checked yet" without a
  // synchronous setState in the effect.
  const [membership, setMembership] = useState<{
    tenantId: string;
    role: string | null;
  } | null>(null);

  // Wait for the client to settle the stored session before deciding the
  // reader is signed out. The session lives in localStorage, so during
  // hydration the server's state (no user) is what React reuses — guarding
  // on `!user` alone bounces a signed-in reader to the login page on
  // every full page load. `unavailable` is not signed out either: the
  // tokens are kept and the person gets a retry instead of a password form.
  useEffect(() => {
    if (session === "anonymous") {
      router.push("/login");
    }
  }, [router, session]);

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

  // Resolve the caller's role in the active tenant. A member/ghost must
  // not see the management shell — the share page is their surface.
  useEffect(() => {
    if (!user || !requestedTenantId) return;
    let cancelled = false;
    // Start this in parallel with the tenant-list fetch: the URL already
    // tells us which tenant to check, so there is no reason to wait for the
    // list to resolve before asking for the caller's role.
    const currentTenantId = requestedTenantId;
    memberApi
      .me(currentTenantId)
      .then((result) => {
        if (!cancelled) {
          setMembership({ tenantId: currentTenantId, role: result.role });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setMembership({ tenantId: currentTenantId, role: null });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [user, requestedTenantId]);

  const membershipSettled =
    !user || !tenantId || membership?.tenantId === tenantId;
  const membershipRole =
    membership && membership.tenantId === tenantId ? membership.role : null;
  const isMemberSurface =
    membershipSettled &&
    Boolean(membershipRole) &&
    !isStaffRole(membershipRole);

  const memberDestination = memberSurfaceRedirectPath(
    tenantId ?? "",
    pathname,
    membershipRole,
    membershipSettled,
  );

  useEffect(() => {
    // Staff keep `/finance`; members land on the portal view that matches the
    // management route they asked for. Telegram linking is onboarding and is
    // left reachable (the helper returns null for it).
    if (!isTenantScopedRoute || !tenantId || !memberDestination) return;
    router.replace(memberDestination);
  }, [isTenantScopedRoute, memberDestination, router, tenantId]);

  // Duo shell: drive the mobile header's liquid scroll-progress line.
  // Compact viewports scroll the document (fixed bars, native momentum);
  // desktop keeps the inset canvas as the scroll container.
  useEffect(() => {
    const scroller = mainRef.current;
    const bar = progressRef.current;
    if (!scroller || !bar) return;

    const compact = window.matchMedia("(max-width: 767px)");
    let raf = 0;
    const update = () => {
      raf = 0;
      const isCompact = compact.matches;
      const top = isCompact ? window.scrollY : scroller.scrollTop;
      const max = isCompact
        ? document.documentElement.scrollHeight - window.innerHeight
        : scroller.scrollHeight - scroller.clientHeight;
      const progress = max > 0 ? Math.min(Math.max(top / max, 0), 1) : 0;
      gsap.set(bar, { scaleX: progress });
    };
    const onScroll = () => {
      if (raf) return;
      raf = requestAnimationFrame(update);
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    scroller.addEventListener("scroll", onScroll, { passive: true });
    compact.addEventListener("change", update);
    update();
    return () => {
      window.removeEventListener("scroll", onScroll);
      scroller.removeEventListener("scroll", onScroll);
      compact.removeEventListener("change", update);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [isWaitingForTenant, mounted]);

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

  // The API could not confirm the stored session. The tokens are still on
  // the device, so this is a retry view — not a reason to ask for a password.
  if (session === "unavailable") {
    return (
      <div className="flex h-screen items-center justify-center bg-background px-6">
        <div className="flex flex-col items-center gap-4">
          <BrandMark size={48} priority />
          <SessionUnavailable onRetry={retrySession} />
        </div>
      </div>
    );
  }

  if (
    !mounted ||
    !hasCheckedSession ||
    !user ||
    isWaitingForTenant ||
    (isTenantScopedRoute && !membershipSettled)
  ) {
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-4">
          <div className="animate-bounce">
            <BrandMark size={48} priority />
          </div>
          <div className="text-lg font-bold text-foreground animate-pulse">
            {isWaitingForTenant
              ? t("app.loading.syncGroup")
              : t("app.loading.initializing")}
          </div>
        </div>
      </div>
    );
  }

  // The URL already names the tenant; using it keeps the header and tab bar
  // stable on the first paint instead of popping in after the groups load.
  const shellTenantId = tenantId ?? urlTenantId;
  const activeTab = allNavItems(shellTenantId, t).find(
    (it) => pathname === it.href || pathname.startsWith(`${it.href}/`),
  );
  const activeNavLabel = activeTab
    ? t(activeTab.labelKey)
    : t("common.courtpay");

  // Member onboarding (post-share registration) lives inside the member
  // surface, not the management shell: show the page alone instead of a
  // staff rail the member has no access to.
  if (isMemberSurface && /^\/t\/[^/]+\/telegram-link\/?$/.test(pathname)) {
    return (
      <div className="min-h-[100dvh] bg-transparent">
        <main id="main">{children}</main>
      </div>
    );
  }

  return (
    <div className="flex min-h-[100dvh] bg-transparent md:h-[100dvh] md:overflow-hidden md:gap-3 md:p-3">
      {/* Duo rail — the floating side toolbar (not mounted on compact). */}
      {!isCompact ? (
        <AppSidebar
          tenantId={tenantId}
          tenant={tenants.find((t) => t.id === tenantId)}
          tenants={tenants}
          user={user}
          onLogout={logout}
          isCollapsed={isCollapsed}
          onToggleCollapse={() => setIsCollapsed(!isCollapsed)}
        />
      ) : null}

      {/* Main Content Area — the inset "inner display" canvas. */}
      <div className="duo-canvas relative z-10 flex min-w-0 flex-1 flex-col overflow-visible pt-[calc(3.25rem+env(safe-area-inset-top))] md:overflow-hidden md:pt-0">
        <AppMobileHeader
          tenantId={shellTenantId}
          tenantName={currentTenant?.name}
          tenants={tenants}
          activeLabel={activeNavLabel}
          onLogout={logout}
          progressRef={progressRef}
        />

        {/* Verification banner (only renders when email_verified=false) */}
        <EmailVerificationBanner />

        {/* Main Content */}
        <main
          ref={mainRef}
          id="main"
          className="custom-scrollbar relative z-0 flex-1 overflow-visible px-4 pb-[calc(4.5rem+env(safe-area-inset-bottom))] pt-4 md:h-full md:overflow-auto md:px-8 md:pb-24 md:pt-7"
        >
          <div className="w-full overflow-x-clip">
            <PageTransition>{children}</PageTransition>
          </div>
        </main>

        {/* iOS-style tab bar: a flex row, so the scroller ends above it. */}
        <MobileTabBar tenantId={shellTenantId} />
      </div>

      <QuickActionOverlay tenantId={tenantId} onSuccess={emitDataRefresh} />

      {showCopilotPanel && (
        <CopilotSidePanel
          tenantId={tenantId}
          mobileFabOffsetClassName="bottom-[calc(4.5rem+env(safe-area-inset-bottom))]"
        />
      )}
      {showCopilotPanel && <DynamicIslandCopilot tenantId={tenantId} />}
    </div>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const tenantIdMatch = pathname.match(
    /^\/t\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i,
  );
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
