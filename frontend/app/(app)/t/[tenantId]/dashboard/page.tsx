"use client";

import { use, useEffect, useRef, useState, useCallback } from "react";
import gsap from "gsap";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  tenantApi,
  memberApi,
  cashOutApi,
  transferApi,
  reportApi,
  formatVnd,
} from "@/lib/api";
import type {
  TenantResponse,
  MemberResponse,
  CashOutResponse,
  TransferResponse,
  ReportSummary,
} from "@/lib/types";
import {
  DollarSign,
  Users,
  TrendingUp,
  Clock,
  Loader2,
  PlusCircle,
  UserPlus,
  Wallet,
  AlertCircle,
  ChevronRight,
  ArrowUpRight,
  Share2,
  Settings,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { useQuickAction } from "@/lib/quick-action-context";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";

export default function DashboardPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const containerRef = useRef<HTMLDivElement>(null);
  const actionsRef = useRef<HTMLDivElement>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [recentCashOuts, setRecentCashOuts] = useState<CashOutResponse[]>([]);
  const [processingTransfers, setProcessingTransfers] = useState<
    TransferResponse[]
  >([]);
  const [reportSummary, setReportSummary] = useState<ReportSummary | null>(
    null,
  );
  const { open: openQuickAction } = useQuickAction();
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const refreshData = useCallback(() => {
    // Note: We do not call setIsLoading(true) here synchronously to avoid cascading renders.
    // It is handled by the render-phase sync below when tenantId changes.
    Promise.allSettled([
      tenantApi.get(tenantId),
      memberApi.list(tenantId),
      cashOutApi.list(tenantId, { limit: "5" }),
      transferApi.list(tenantId, 1, 100, "progressing"),
      reportApi.summary(tenantId),
    ]).then(
      ([
        tenantResult,
        membersResult,
        cashOutsResult,
        transfersResult,
        reportResult,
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
        if (transfersResult.status === "fulfilled" && transfersResult.value) {
          setProcessingTransfers(transfersResult.value.items);
        }
        if (reportResult.status === "fulfilled" && reportResult.value) {
          setReportSummary(reportResult.value);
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
        // 1. Staged Header Entrance
        gsap.fromTo(
          ".animate-header",
          { y: -30, opacity: 0 },
          { y: 0, opacity: 1, duration: 1, ease: "expo.out" },
        );

        // 2. High-energy Stagger for Quick Actions
        gsap.fromTo(
          ".animate-action",
          { scale: 0.4, opacity: 0, rotateY: 45 },
          {
            scale: 1,
            opacity: 1,
            rotateY: 0,
            duration: 0.8,
            stagger: {
              amount: 0.4,
              from: "start",
            },
            ease: "elastic.out(1, 0.75)",
            delay: 0.1,
          },
        );

        // 3. Stats Cards Reveal
        gsap.fromTo(
          ".animate-card",
          { y: 40, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.8,
            stagger: 0.1,
            ease: "power3.out",
            delay: 0.4,
          },
        );

        // 4. Subtle "Breathing" for Primary Action
        gsap.to(".primary-action-glow", {
          opacity: 0.4,
          scale: 1.2,
          duration: 2,
          repeat: -1,
          yoyo: true,
          ease: "sine.inOut",
        });

        // 5. Magnetic Hover Setup for Actions
        const actions = document.querySelectorAll(".animate-action");
        const mouseListeners: Array<{
          target: HTMLElement;
          move: (e: MouseEvent) => void;
          leave: () => void;
        }> = [];

        actions.forEach((el) => {
          const btn = el as HTMLElement;
          let rafId: number;

          const handleMove = (e: MouseEvent) => {
            if (rafId) cancelAnimationFrame(rafId);
            rafId = requestAnimationFrame(() => {
              const rect = btn.getBoundingClientRect();
              const x = e.clientX - rect.left - rect.width / 2;
              const y = e.clientY - rect.top - rect.height / 2;

              gsap.to(btn, {
                x: x * 0.15,
                y: y * 0.15,
                rotateX: -y * 0.1,
                rotateY: x * 0.1,
                duration: 0.4,
                ease: "power2.out",
                overwrite: "auto",
              });
            });
          };

          const handleLeave = () => {
            if (rafId) cancelAnimationFrame(rafId);
            gsap.to(btn, {
              x: 0,
              y: 0,
              rotateX: 0,
              rotateY: 0,
              duration: 0.6,
              ease: "elastic.out(1, 0.3)",
              overwrite: "auto",
            });
          };

          btn.addEventListener("mousemove", handleMove as EventListener);
          btn.addEventListener("mouseleave", handleLeave as EventListener);
          mouseListeners.push({
            target: btn,
            move: handleMove,
            leave: handleLeave,
          });
        });

        // Cleanup function for listeners
        return () => {
          mouseListeners.forEach(({ target, move, leave }) => {
            target.removeEventListener("mousemove", move as EventListener);
            target.removeEventListener("mouseleave", leave as EventListener);
          });
        };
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

  const totalFund = reportSummary
    ? reportSummary.total_payments - reportSummary.total_cash_outs
    : 0;
  const negativeMembers = members.filter((m) => m.balance < 0);
  const pendingReviewsCount =
    recentCashOuts.filter((m) => m.status === "open").length +
    processingTransfers.length;

  return (
    <div ref={containerRef} className="space-y-10 pb-12">
      {/* Premium Hero Card */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-6 md:p-8 rounded-[2rem] md:rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="flex items-center gap-6">
          <div className="h-16 w-16 shrink-0 rounded-2xl bg-primary/10 flex items-center justify-center text-primary shadow-inner">
            <TrendingUp className="h-8 w-8" />
          </div>
          <div className="space-y-1">
            <h1 className="text-4xl font-heading font-black tracking-tight text-foreground flex items-center gap-3">
              {tenant?.name || t("dashboard.titleFallback")}
            </h1>
            <p className="text-muted-foreground font-medium italic">
              {t("dashboard.heroSubtitle")}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 w-full md:w-auto">
          <Button
            variant="outline"
            className="h-12 px-6 rounded-xl border-primary/10 font-bold bg-card hover:bg-muted text-primary"
            onClick={() => {
              const url = `${window.location.origin}/t/${tenantId}/share`;
              navigator.clipboard.writeText(url);
              toast.success(t("dashboard.shareCopied"));
            }}
          >
            <Share2 className="mr-2 h-5 w-5" />
            {t("dashboard.shareGroup")}
          </Button>
        </div>
      </div>

      {/* Premium Quick Action Bar */}
      <div
        ref={actionsRef}
        className="flex md:grid md:grid-cols-4 gap-6 animate-action-container overflow-x-auto pb-4 md:pb-0 scrollbar-none -mx-4 px-4 md:mx-0 md:px-0 [perspective:1000px]"
      >
        <button
          onClick={() => openQuickAction("expense")}
          className="animate-action group relative h-32 rounded-[2rem] bg-gradient-to-br from-primary to-indigo-600 p-5 md:p-6 text-left shadow-xl shadow-primary/20 hover:shadow-primary/40 transition-all duration-300 overflow-hidden shrink-0 w-[160px] md:w-auto"
        >
          {/* Breathing Glow Element */}
          <div className="primary-action-glow absolute inset-0 bg-white/20 blur-2xl opacity-0 rounded-full" />

          <div className="absolute -top-2 -right-2 p-0 opacity-15 group-hover:scale-110 group-hover:rotate-12 transition-transform duration-700 pointer-events-none">
            <PlusCircle className="h-20 w-20 text-white" />
          </div>
          <div className="relative z-10 pointer-events-none">
            <div className="h-10 w-10 rounded-xl bg-white/20 flex items-center justify-center mb-3">
              <PlusCircle className="h-5 w-5 text-white" />
            </div>
            <p className="font-black text-white text-lg leading-tight mb-0.5">
              {t("dashboard.actions.splitExpense")}
            </p>
            <p className="text-[10px] text-white/70 uppercase font-black tracking-widest">
              {t("dashboard.actions.instantRecording")}
            </p>
          </div>
        </button>

        <button
          onClick={() => openQuickAction("topup")}
          className="animate-action group relative h-32 rounded-[2rem] bg-card border border-primary/5 p-5 md:p-6 text-left shadow-sm hover:shadow-xl hover:shadow-primary/5 hover:border-primary/10 transition-all duration-300 overflow-hidden shrink-0 w-[160px] md:w-auto"
        >
          <div className="absolute -top-2 -right-2 p-0 opacity-5 group-hover:scale-110 group-hover:-rotate-12 transition-transform duration-700 pointer-events-none">
            <Wallet className="h-20 w-20 text-primary" />
          </div>
          <div className="relative z-10 pointer-events-none">
            <div className="h-10 w-10 rounded-xl bg-emerald-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
              <Wallet className="h-5 w-5 text-emerald-500" />
            </div>
            <p className="font-black text-foreground text-lg leading-tight mb-0.5 group-hover:text-primary transition-colors">
              {t("dashboard.actions.recordTopup")}
            </p>
            <p className="text-[10px] text-muted-foreground uppercase font-black tracking-widest">
              {t("dashboard.actions.paymentReceived")}
            </p>
          </div>
        </button>

        <button
          onClick={() => openQuickAction("member")}
          className="animate-action group relative h-32 rounded-[2rem] bg-card border border-primary/5 p-5 md:p-6 text-left shadow-sm hover:shadow-xl hover:shadow-primary/5 hover:border-primary/10 transition-all duration-300 overflow-hidden shrink-0 w-[160px] md:w-auto"
        >
          <div className="absolute -top-2 -right-2 p-0 opacity-5 group-hover:scale-110 group-hover:rotate-12 transition-transform duration-700 pointer-events-none">
            <UserPlus className="h-20 w-20 text-primary" />
          </div>
          <div className="relative z-10 pointer-events-none">
            <div className="h-10 w-10 rounded-xl bg-blue-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
              <UserPlus className="h-5 w-5 text-blue-500" />
            </div>
            <p className="font-black text-foreground text-lg leading-tight mb-0.5 group-hover:text-primary transition-colors">
              {t("dashboard.actions.addMember")}
            </p>
            <p className="text-[10px] text-muted-foreground uppercase font-black tracking-widest">
              {t("dashboard.actions.newMember")}
            </p>
          </div>
        </button>

        <Link
          href={`/t/${tenantId}/settings`}
          className="animate-action group relative h-32 rounded-[2rem] bg-card border border-primary/5 p-5 md:p-6 text-left shadow-sm hover:shadow-xl hover:shadow-primary/5 hover:border-primary/10 transition-all duration-300 overflow-hidden shrink-0 w-[160px] md:w-auto block"
        >
          <div className="absolute -top-2 -right-2 p-0 opacity-5 group-hover:scale-110 group-hover:-rotate-12 transition-transform duration-700 pointer-events-none">
            <Settings className="h-20 w-20 text-primary" />
          </div>
          <div className="relative z-10 pointer-events-none">
            <div className="h-10 w-10 rounded-xl bg-amber-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
              <Settings className="h-5 w-5 text-amber-500" />
            </div>
            <p className="font-black text-foreground text-lg leading-tight mb-0.5 group-hover:text-primary transition-colors">
              {t("dashboard.actions.settings")}
            </p>
            <p className="text-[10px] text-muted-foreground uppercase font-black tracking-widest">
              {t("dashboard.actions.manageGroup")}
            </p>
          </div>
        </Link>
      </div>

      {/* Core Stats */}
      <div className="flex md:grid gap-6 md:grid-cols-3 overflow-x-auto pb-4 md:pb-0 scrollbar-none -mx-4 px-4 md:mx-0 md:px-0">
        <Card className="animate-card border-primary/5 bg-gradient-to-br from-primary to-indigo-600 text-white rounded-[2rem] md:rounded-[2.5rem] shadow-2xl relative overflow-hidden shrink-0 w-[280px] md:w-auto">
          <div className="absolute top-0 right-0 p-8 opacity-10">
            <DollarSign className="h-24 w-24" />
          </div>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold uppercase tracking-[0.2em] opacity-80 text-white">
              {t("dashboard.stats.groupBalance")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-4xl font-black tracking-tighter">
              {formatVnd(totalFund)}
            </div>
            <p className="text-xs mt-2 opacity-60 font-medium">
              {t("dashboard.stats.totalFund")}
            </p>
          </CardContent>
        </Card>

        <Card className="animate-card border-primary/5 bg-card rounded-[2rem] md:rounded-[2.5rem] shadow-sm relative overflow-hidden group shrink-0 w-[280px] md:w-auto">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground">
              {t("dashboard.stats.activeMembers")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-4xl font-black tracking-tighter text-foreground group-hover:text-primary transition-colors">
              {members.length}
            </div>
            <p className="text-xs mt-2 text-muted-foreground font-medium">
              {t("dashboard.stats.inGroup")}
            </p>
          </CardContent>
        </Card>

        <Card className="animate-card border-primary/5 bg-card rounded-[2rem] md:rounded-[2.5rem] shadow-sm relative overflow-hidden group">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground">
              {t("dashboard.stats.totalExpenses")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-4xl font-black tracking-tighter text-foreground group-hover:text-primary transition-colors">
              {formatVnd(reportSummary?.total_cash_outs || 0)}
            </div>
            <p className="text-xs mt-2 text-muted-foreground font-medium">
              {t("dashboard.stats.recordedTransactions")}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Needs Attention Section */}
      <div className="animate-card space-y-6">
        <h2 className="text-sm font-black uppercase tracking-[0.2em] text-muted-foreground flex items-center gap-2">
          <AlertCircle className="h-4 w-4 text-amber-500" />
          {t("dashboard.attention.title")}
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          <Link href={`/t/${tenantId}/members`}>
            <Card className="rounded-[2rem] border-primary/5 bg-amber-500/5 hover:bg-amber-500/10 transition-colors cursor-pointer">
              <CardContent className="p-6 flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="h-12 w-12 rounded-xl bg-amber-500/10 flex items-center justify-center">
                    <Users className="h-6 w-6 text-amber-600" />
                  </div>
                  <div>
                    <p className="font-bold text-lg">
                      {t("dashboard.attention.membersInDebt", {
                        count: negativeMembers.length,
                      })}
                    </p>
                    <p className="text-sm text-muted-foreground font-medium">
                      {t("dashboard.attention.actionRecommended")}
                    </p>
                  </div>
                </div>
                <ChevronRight className="h-5 w-5 text-muted-foreground" />
              </CardContent>
            </Card>
          </Link>

          <Link href={`/t/${tenantId}/finance`}>
            <Card className="rounded-[2rem] border-primary/5 bg-blue-500/5 hover:bg-blue-500/10 transition-colors cursor-pointer">
              <CardContent className="p-6 flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="h-12 w-12 rounded-xl bg-blue-500/10 flex items-center justify-center">
                    <Clock className="h-6 w-6 text-blue-600" />
                  </div>
                  <div>
                    <p className="font-bold text-lg">
                      {t("dashboard.attention.pendingReviews", {
                        count: pendingReviewsCount,
                      })}
                    </p>
                    <p className="text-sm text-muted-foreground font-medium">
                      {t("dashboard.attention.unconfirmed")}
                    </p>
                  </div>
                </div>
                <ChevronRight className="h-5 w-5 text-muted-foreground" />
              </CardContent>
            </Card>
          </Link>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="animate-card space-y-6">
        <div className="flex justify-between items-center px-2">
          <h2 className="text-sm font-black uppercase tracking-[0.2em] text-muted-foreground">
            {t("dashboard.recent.title")}
          </h2>
          <Link
            href={`/t/${tenantId}/finance`}
            className="text-xs font-black uppercase tracking-widest text-primary flex items-center gap-1 hover:gap-2 transition-all"
          >
            {t("dashboard.recent.seeAll")} <ChevronRight className="h-3 w-3" />
          </Link>
        </div>
        <Card className="rounded-[2rem] md:rounded-[2.5rem] border-primary/5 bg-card shadow-sm overflow-hidden">
          <CardContent className="p-2 space-y-1">
            <div className="max-h-[40vh] overflow-y-auto pr-2 custom-scrollbar space-y-1">
              {recentCashOuts.length === 0 ? (
                <p className="text-center py-12 text-muted-foreground italic">
                  {t("dashboard.recent.empty")}
                </p>
              ) : (
                recentCashOuts.map((cashOut) => (
                  <div
                    key={cashOut.id}
                    className="group flex items-center justify-between p-4 rounded-[1.5rem] hover:bg-muted transition-colors"
                  >
                    <div className="flex items-center gap-4">
                      <div className="h-10 w-10 rounded-xl bg-destructive/5 flex items-center justify-center text-destructive">
                        <ArrowUpRight className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="font-bold text-sm group-hover:text-primary transition-colors">
                          {cashOut.title}
                        </p>
                        <p className="text-[10px] text-muted-foreground uppercase font-black tracking-widest">
                          {new Date(cashOut.created_at).toLocaleDateString(
                            intlLocale,
                          )}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-black text-sm text-destructive">
                        -{formatVnd(cashOut.total_amount)}
                      </p>
                      <span className="text-[9px] font-black uppercase bg-muted px-2 py-0.5 rounded-full text-muted-foreground">
                        {cashOut.status}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
