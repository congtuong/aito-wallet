"use client";

import { use, useEffect, useRef, useState, useCallback } from "react";
import gsap from "gsap";
import Link from "next/link";
import {
  ArrowDownRight,
  ArrowUpRight,
  CalendarClock,
  ChevronRight,
  Loader2,
  PlusCircle,
  Send,
  Settings,
  Share2,
  UserPlus,
  Wallet,
} from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  tenantApi,
  memberApi,
  cashOutApi,
  transferApi,
  reportApi,
  recurringApi,
  formatVnd,
} from "@/lib/api";
import type {
  CashOutResponse,
  DebtSummaryResponse,
  MemberResponse,
  RecurringCashOutResponse,
  ReportSummary,
  TenantResponse,
  TransferResponse,
} from "@/lib/types";
import { useQuickAction } from "@/lib/quick-action-context";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { MyPositionCard } from "@/components/dashboard/MyPositionCard";
import { ThisMonthStats } from "@/components/dashboard/ThisMonthStats";
import { ActionQueue } from "@/components/dashboard/ActionQueue";
import { DashboardCharts } from "@/components/dashboard/DashboardCharts";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { cn } from "@/lib/utils";

export default function DashboardPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const containerRef = useRef<HTMLDivElement>(null);

  const { user } = useAuth();
  const [isLoading, setIsLoading] = useState(true);
  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [recentCashOuts, setRecentCashOuts] = useState<CashOutResponse[]>([]);
  const [chartCashOuts, setChartCashOuts] = useState<CashOutResponse[]>([]);
  const [allTransfers, setAllTransfers] = useState<TransferResponse[]>([]);
  const [pendingTransfers, setPendingTransfers] = useState<TransferResponse[]>(
    [],
  );
  const [reportSummary, setReportSummary] = useState<ReportSummary | null>(
    null,
  );
  const [debtSummary, setDebtSummary] = useState<DebtSummaryResponse | null>(
    null,
  );
  const [upcomingRecurring, setUpcomingRecurring] = useState<
    RecurringCashOutResponse[]
  >([]);

  const { open: openQuickAction } = useQuickAction();
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const currentMember = findCurrentTenantMember(members, user?.id);
  const isAdmin =
    currentMember?.role === "admin" || currentMember?.role === "owner";

  const refreshData = useCallback(() => {
    Promise.allSettled([
      tenantApi.get(tenantId),
      memberApi.list(tenantId),
      cashOutApi.list(tenantId, { limit: "5" }),
      cashOutApi.list(tenantId, { limit: "200" }),
      transferApi.list(tenantId, 1, 100, "progressing"),
      transferApi.list(tenantId, 1, 200),
      reportApi.summary(tenantId),
      transferApi
        .debtSummary(tenantId)
        .catch(() => null as unknown as DebtSummaryResponse),
      recurringApi.list(tenantId, 1, 5).catch(
        () => ({ items: [] }) as unknown as { items: RecurringCashOutResponse[] },
      ),
    ]).then(
      ([
        tenantResult,
        membersResult,
        cashOutsResult,
        cashOutsChartResult,
        transfersResult,
        transfersAllResult,
        reportResult,
        debtResult,
        recurringResult,
      ]) => {
        if (tenantResult.status === "fulfilled" && tenantResult.value) {
          setTenant(tenantResult.value);
        }
        if (membersResult.status === "fulfilled" && membersResult.value) {
          setMembers(membersResult.value.items);
        }
        if (cashOutsResult.status === "fulfilled" && cashOutsResult.value) {
          setRecentCashOuts(cashOutsResult.value.items);
        }
        if (cashOutsChartResult.status === "fulfilled" && cashOutsChartResult.value) {
          setChartCashOuts(cashOutsChartResult.value.items);
        }
        if (transfersResult.status === "fulfilled" && transfersResult.value) {
          setPendingTransfers(transfersResult.value.items);
        }
        if (transfersAllResult.status === "fulfilled" && transfersAllResult.value) {
          setAllTransfers(transfersAllResult.value.items);
        }
        if (reportResult.status === "fulfilled" && reportResult.value) {
          setReportSummary(reportResult.value);
        }
        if (debtResult.status === "fulfilled" && debtResult.value) {
          setDebtSummary(debtResult.value as DebtSummaryResponse);
        }
        if (recurringResult.status === "fulfilled" && recurringResult.value) {
          const items = (recurringResult.value as { items: RecurringCashOutResponse[] })
            .items;
          setUpcomingRecurring(
            items
              .filter((r) => r.is_active && r.next_run)
              .sort(
                (a, b) =>
                  new Date(a.next_run ?? 0).getTime() -
                  new Date(b.next_run ?? 0).getTime(),
              )
              .slice(0, 3),
          );
        }
        setIsLoading(false);
      },
    );
  }, [tenantId]);

  const [prevTenantId, setPrevTenantId] = useState(tenantId);
  if (tenantId !== prevTenantId) {
    setPrevTenantId(tenantId);
    setIsLoading(true);
  }

  useEffect(() => {
    refreshData();
  }, [refreshData]);

  useEffect(() => {
    if (!isLoading) {
      const ctx = gsap.context(() => {
        gsap.fromTo(
          ".animate-header",
          { y: -20, opacity: 0 },
          { y: 0, opacity: 1, duration: 0.6, ease: "power3.out" },
        );
        gsap.fromTo(
          ".animate-section",
          { y: 16, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.5,
            stagger: 0.08,
            ease: "power2.out",
            delay: 0.15,
          },
        );
      }, containerRef);
      return () => ctx.revert();
    }
  }, [isLoading]);

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  const myRemainingAmount = currentMember?.remaining_debt ?? 0;
  const myCredit = currentMember?.credit ?? 0;
  // net = credit (others owe me) - remaining_debt (I owe others)
  const myNetPosition = myCredit - myRemainingAmount;
  const myPendingFromSummary = debtSummary?.my_pending_amount ?? 0;

  return (
    <div ref={containerRef} className="space-y-6 pb-12">
      {/* Hero strip */}
      <div className="animate-header flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-foreground">
            {tenant?.name || t("dashboard.titleFallback")}
          </h1>
          <p className="text-sm text-muted-foreground">
            {user?.name
              ? t("dashboard.greeting", { name: user.name.split(" ")[0] })
              : t("dashboard.heroSubtitle")}
          </p>
        </div>
        <Button
          variant="outline"
          className="h-9 rounded-lg"
          onClick={() => {
            const url = `${window.location.origin}/t/${tenantId}/share`;
            navigator.clipboard.writeText(url);
            toast.success(t("dashboard.shareCopied"));
          }}
        >
          <Share2 className="mr-2 h-4 w-4" />
          {t("dashboard.shareGroup")}
        </Button>
      </div>

      {/* Top row: My Position + Quick Actions */}
      <div className="animate-section grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-1">
          <MyPositionCard
            tenantId={tenantId}
            myRemainingAmount={myRemainingAmount}
            myCredit={myCredit}
            myNetPosition={myNetPosition}
          />
        </div>

        {/* Quick Actions */}
        <Card className="animate-section rounded-xl border border-border bg-card lg:col-span-2">
          <CardContent className="p-4 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
            <button
              onClick={() => openQuickAction("expense")}
              className="group flex items-center gap-3 rounded-lg border border-border bg-primary/5 hover:bg-primary/10 transition-colors px-3 py-2.5 text-left"
            >
              <div className="h-8 w-8 rounded-md bg-primary/10 flex items-center justify-center text-primary shrink-0">
                <PlusCircle className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-medium truncate">
                  {t("dashboard.actions.splitExpense")}
                </p>
                <p className="text-xs text-muted-foreground truncate">
                  {t("dashboard.actions.instantRecording")}
                </p>
              </div>
            </button>

            <button
              onClick={() => openQuickAction("transfer")}
              className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
            >
              <div className="h-8 w-8 rounded-md bg-sky-500/10 flex items-center justify-center text-sky-600 shrink-0">
                <Send className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-medium truncate">
                  {t("dashboard.actions.sendP2P")}
                </p>
                <p className="text-xs text-muted-foreground truncate">
                  {t("dashboard.actions.directTransfer")}
                </p>
              </div>
            </button>

            {isAdmin && (
              <button
                onClick={() => openQuickAction("topup")}
                className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
              >
                <div className="h-8 w-8 rounded-md bg-emerald-500/10 flex items-center justify-center text-emerald-600 shrink-0">
                  <Wallet className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium truncate">
                    {t("dashboard.actions.recordTopup")}
                  </p>
                  <p className="text-xs text-muted-foreground truncate">
                    {t("dashboard.actions.paymentReceived")}
                  </p>
                </div>
              </button>
            )}

            {isAdmin && (
              <button
                onClick={() => openQuickAction("member")}
                className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
              >
                <div className="h-8 w-8 rounded-md bg-blue-500/10 flex items-center justify-center text-blue-600 shrink-0">
                  <UserPlus className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium truncate">
                    {t("dashboard.actions.addMember")}
                  </p>
                  <p className="text-xs text-muted-foreground truncate">
                    {t("dashboard.actions.newMember")}
                  </p>
                </div>
              </button>
            )}

            <Link
              href={`/t/${tenantId}/settings`}
              className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
            >
              <div className="h-8 w-8 rounded-md bg-amber-500/10 flex items-center justify-center text-amber-600 shrink-0">
                <Settings className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-medium truncate">
                  {t("dashboard.actions.settings")}
                </p>
                <p className="text-xs text-muted-foreground truncate">
                  {t("dashboard.actions.manageGroup")}
                </p>
              </div>
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* This Month stats */}
      <div className="animate-section">
        <ThisMonthStats
          reportSummary={reportSummary}
          memberCount={members.length}
        />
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
            upcomingRecurring={upcomingRecurring}
          />
        </div>

        <Card className="animate-section rounded-xl border border-border bg-card overflow-hidden lg:col-span-2">
          <CardContent className="p-4">
            <div className="flex items-center justify-between mb-3">
              <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("dashboard.recent.title")}
              </p>
              <Link
                href={`/t/${tenantId}/finance`}
                className="text-xs font-medium text-primary flex items-center gap-1 hover:gap-1.5 transition-all"
              >
                {t("dashboard.recent.seeAll")}{" "}
                <ChevronRight className="h-3 w-3" />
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
                    const isOut = co.status !== "cancelled";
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
                                : "bg-muted text-muted-foreground",
                            )}
                          >
                            {isOut ? (
                              <ArrowUpRight className="h-4 w-4" />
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
                              isOut ? "text-destructive" : "text-muted-foreground",
                            )}
                          >
                            {isOut ? "-" : "+"}
                            {formatVnd(co.total_amount)}
                          </p>
                          <p className="text-[10px] uppercase tracking-wider text-muted-foreground">
                            {co.status}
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
