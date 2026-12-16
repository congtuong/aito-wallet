"use client";

import { useCurrentTenantMemberState } from "@/lib/hooks/use-current-tenant-member";
import { use, useEffect, useLayoutEffect, useMemo, useRef } from "react";
import gsap from "gsap";
import Link from "next/link";
import {
  ArrowDownRight,
  ArrowUpRight,
  CalendarClock,
  ChevronRight,
  Clock3,
  Share2,
} from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { formatVnd, shareTokenApi } from "@/lib/api";
import { useTenantDashboardData } from "@/lib/hooks/use-tenant-dashboard-data";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { statusLabel } from "@/components/finance/helpers/finance-status";
import { MyPositionCard } from "@/components/dashboard/MyPositionCard";
import { ThisMonthStats } from "@/components/dashboard/ThisMonthStats";
import { ActionQueue } from "@/components/dashboard/ActionQueue";
import dynamic from "next/dynamic";
import { QuickActionsCard } from "@/components/dashboard/QuickActionsCard";
import { PageHero } from "@/components/layouts/PageHero";
import { memberNetPosition } from "@/components/members/helpers/net-position";

// Recharts (~150KB min+gzip + d3 deps) loads on demand; charts render below
// the fold and are not needed for first paint.
const DashboardCharts = dynamic(
  () =>
    import("@/components/dashboard/DashboardCharts").then(
      (m) => m.DashboardCharts,
    ),
  {
    ssr: false,
    loading: () => (
      <div className="grid gap-4 md:grid-cols-2">
        {[0, 1].map((i) => (
          <div
            key={i}
            className="h-64 rounded-xl border border-border bg-card animate-pulse"
          />
        ))}
      </div>
    ),
  },
);
import { useAuth } from "@/components/cash-out/context/auth";
import { cn } from "@/components/parts/helpers/utils";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E, STAGGER } from "@/lib/motion/tokens";

export default function DashboardPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const containerRef = useRef<HTMLDivElement>(null);

  const { user } = useAuth();
  const {
    members,
    recentCashOuts,
    chartCashOuts,
    pendingTransfers,
    allTransfers,
    reportSummary,
    debtSummary,
    upcomingRecurring,
    isLoading,
  } = useTenantDashboardData(tenantId);

  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const { member: currentMember, loading: memberLoading } =
    useCurrentTenantMemberState(tenantId);
  const isAdmin =
    currentMember?.role === "admin" || currentMember?.role === "owner";
  // Paint the dashboard once: waiting for the caller's own row avoids
  // rendering zeroed balances/admin actions and repainting them a moment
  // later when `/members/me` resolves.
  const pageLoading = isLoading || memberLoading;

  // The charts chunk loads in parallel with the dashboard aggregates instead
  // of mounting a second round of skeleton cards after the page appears.
  useEffect(() => {
    void import("@/components/dashboard/DashboardCharts");
  }, []);

  // Reveal animation for sections (motion-craft §1 stagger rule, ≤500ms total).
  // Must run in a layout effect: the sections are already painted when the
  // data resolves, so a passive effect would visibly blank them for one frame
  // before fading back in.
  useLayoutEffect(() => {
    if (pageLoading) return;
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        gsap.fromTo(
          ".animate-section",
          { y: 16, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: D.layout,
            stagger: STAGGER,
            ease: E.quart,
          },
        );
      }, containerRef);
      return () => ctx.revert();
    });
  }, [pageLoading]);

  // Pending cash-outs the current member still has to approve. Only members
  // with a non-zero share are voters; a vote already cast removes the item.
  const myPendingApprovals = useMemo(() => {
    if (!currentMember) return [];
    return chartCashOuts.filter((cashOut) => {
      if (cashOut.status !== "pending_approval") return false;
      const voterIds = new Set(
        cashOut.line_items.flatMap((line) =>
          line.splits
            .filter((split) => split.share_amount > 0)
            .map((split) => split.member_id),
        ),
      );
      if (!voterIds.has(currentMember.id)) return false;
      return !cashOut.approvals.some(
        (approval) => approval.member_id === currentMember.id,
      );
    });
  }, [chartCashOuts, currentMember]);

  const allPendingApprovals = chartCashOuts.filter(
    (cashOut) => cashOut.status === "pending_approval",
  );
  const pendingApprovalAmount = allPendingApprovals.reduce(
    (total, cashOut) => total + cashOut.total_amount,
    0,
  );

  if (pageLoading) {
    return (
      <div className="space-y-6 pb-12">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-2">
            <div className="h-8 w-64 animate-pulse rounded-lg bg-muted" />
            <div className="h-4 w-48 animate-pulse rounded bg-muted" />
          </div>
          <div className="h-9 w-32 animate-pulse rounded-lg bg-muted" />
        </div>
        <div className="grid gap-4 lg:grid-cols-5">
          <div className="h-56 animate-pulse rounded-2xl bg-muted/60 lg:col-span-3" />
          <div className="h-56 animate-pulse rounded-2xl bg-muted/60 lg:col-span-2" />
        </div>
        <div className="grid grid-cols-2 gap-3">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-28 animate-pulse rounded-xl bg-muted/60"
            />
          ))}
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-64 animate-pulse rounded-xl bg-muted/60"
            />
          ))}
        </div>
      </div>
    );
  }

  const myRemainingAmount = currentMember?.remaining_debt ?? 0;
  const myCredit = currentMember?.credit ?? 0;
  // `credit` is already the net positive balance; remaining_debt is the
  // negative side of that same position. Subtracting them double-counts debt.
  const myNetPosition = currentMember ? memberNetPosition(currentMember) : 0;
  const myPendingFromSummary = debtSummary?.my_pending_amount ?? 0;

  return (
    <div ref={containerRef} className="space-y-6 pb-12">
      <PageHero
        className="animate-header"
        title={t("common.dashboard")}
        subtitle={
          user?.name
            ? t("dashboard.greeting", { name: user.name.split(" ")[0] })
            : t("dashboard.heroSubtitle")
        }
        actions={
          <Button
            variant="outline"
            className="h-9 rounded-lg bg-background/70"
            onClick={async () => {
              try {
                const res = await shareTokenApi.get(tenantId);
                if (!res.share_token) {
                  toast.error(t("dashboard.shareMissing"));
                  return;
                }
                const url = `${window.location.origin}/t/${tenantId}/share?share_token=${encodeURIComponent(res.share_token)}`;
                await navigator.clipboard.writeText(url);
                toast.success(t("dashboard.shareCopied"));
              } catch {
                toast.error(t("dashboard.shareFailed"));
              }
            }}
          >
            <Share2 className="mr-2 h-4 w-4" />
            {t("dashboard.shareGroup")}
          </Button>
        }
      />

      {/* Top row: My Position + Quick Actions */}
      <div className="animate-section grid gap-4 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <MyPositionCard
            myRemainingAmount={myRemainingAmount}
            myCredit={myCredit}
            myNetPosition={myNetPosition}
          />
          <ThisMonthStats
            reportSummary={reportSummary}
            memberCount={members.length}
            pendingApprovalCount={
              reportSummary?.pending_cash_outs_count ??
              allPendingApprovals.length
            }
            pendingApprovalAmount={
              reportSummary?.pending_cash_outs_amount ?? pendingApprovalAmount
            }
          />
        </div>

        {/* Quick Actions */}
        <div className="lg:col-span-2">
          <QuickActionsCard tenantId={tenantId} isAdmin={isAdmin} />
        </div>
      </div>

      {/* Charts */}
      <DashboardCharts
        members={members}
        cashOuts={chartCashOuts}
        transfers={allTransfers}
      />

      {/* Bottom row: Action Queue + Recent Activity */}
      <div className="animate-section grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-1">
          <ActionQueue
            tenantId={tenantId}
            pendingSettlementCount={myPendingFromSummary > 0 ? 1 : 0}
            pendingTransfers={pendingTransfers}
            pendingApprovalCashOuts={myPendingApprovals}
            upcomingRecurring={upcomingRecurring}
          />
        </div>

        <Card className="animate-section rounded-xl border border-border bg-card overflow-hidden lg:col-span-2">
          <CardContent className="p-4">
            <div className="flex items-center justify-between mb-3">
              <p className="text-xs font-medium text-muted-foreground">
                {t("dashboard.recent.title")}
              </p>
              <Link
                href={`/t/${tenantId}/finance`}
                className="text-xs font-medium text-primary inline-flex items-center gap-1 hover:underline"
              >
                <span>{t("dashboard.recent.seeAll")}</span>
                <ChevronRight className="h-3 w-3 shrink-0" aria-hidden="true" />
              </Link>
            </div>

            <div className="max-h-[50vh] overflow-y-auto custom-scrollbar">
              {recentCashOuts.length === 0 ? (
                <p className="text-center py-10 text-sm text-muted-foreground">
                  {t("dashboard.recent.empty")}
                </p>
              ) : (
                <div className="divide-y divide-border">
                  {recentCashOuts.map((co) => {
                    const isCancelled = co.status === "cancelled";
                    const isPending = co.status === "pending_approval";
                    const isOut = !isCancelled && !isPending;
                    return (
                      <div
                        key={co.id}
                        className="flex items-center justify-between gap-3 py-2.5 px-1 hover:bg-muted/30 transition-colors rounded-md"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <div
                            className={cn(
                              "h-8 w-8 rounded-md flex items-center justify-center shrink-0",
                              isOut
                                ? "bg-destructive/10 text-destructive"
                                : isPending
                                  ? "bg-amber-500/10 text-amber-600"
                                  : "bg-muted text-muted-foreground",
                            )}
                          >
                            {isOut ? (
                              <ArrowUpRight className="h-4 w-4" />
                            ) : isPending ? (
                              <Clock3 className="h-4 w-4" />
                            ) : (
                              <ArrowDownRight className="h-4 w-4" />
                            )}
                          </div>
                          <div className="min-w-0">
                            <p className="text-sm font-medium truncate">
                              {co.title}
                            </p>
                            <p className="text-xs text-muted-foreground flex items-center gap-1.5">
                              <CalendarClock className="h-3 w-3" />
                              {new Date(co.created_at).toLocaleDateString(
                                intlLocale,
                              )}
                            </p>
                          </div>
                        </div>
                        <div className="text-right shrink-0">
                          <p
                            className={cn(
                              "text-sm font-semibold tabular-nums",
                              isOut
                                ? "text-destructive"
                                : isPending
                                  ? "text-amber-600"
                                  : "text-muted-foreground",
                            )}
                          >
                            {isOut ? "-" : ""}
                            {formatVnd(co.total_amount)}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {statusLabel(co.status, "cashout", t)}
                          </p>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
