"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  ArrowDownRight,
  ArrowUpRight,
  Bell,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  KeyRound,
  Loader2,
  QrCode,
  Receipt,
  Send,
  Sparkles,
  Wallet,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/members/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { PortalFinance } from "./parts/PortalFinance";
import { CopilotKitBoundary } from "@/components/CopilotKitBoundary";
import { PageTransition } from "@/components/motion/PageTransition";
import {
  CopilotSessionProvider,
  useCopilotSession,
} from "@/lib/context/copilot-session-context";
import { MyPinForm } from "@/components/settings/group/MyPinForm";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { QuickActionOverlay } from "@/components/QuickActionOverlay";
import {
  QuickActionProvider,
  useQuickAction,
} from "@/components/parts/context/quick-action-context";
import { useAuth } from "@/components/cash-out/context/auth";
import { useLocale } from "@/components/members/context/locale-context";
import { netPositionFromDebtPairs } from "@/components/members/helpers/net-position";
import { tenantApi } from "@/components/settings/api/tenant";
import { formatVnd } from "@/lib/api";
import {
  cashOutApi,
  eventApi,
  memberApi,
  paymentApi,
  settlementApi,
  transferApi,
} from "@/lib/api";
import { toIntlLocale } from "@/lib/i18n";
import { useMediaQuery } from "@/lib/hooks/use-media-query";
import { fetchAllPages } from "@/lib/api/pagination";
import { statusLabel } from "@/components/finance/helpers/finance-status";
import type {
  MemberMeResponse,
  MemberResponse,
} from "@/components/members/types/member";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import type { EventListResponse } from "@/components/events/types/event";
import type { NetDebtPair } from "@/components/members/types/settlement";
import { PortalCalendar } from "./parts/PortalCalendar";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { PortalDonutCard } from "./parts/PortalCharts";
import { PortalIncomingEventCard } from "./parts/PortalIncomingEventCard";
import { PortalEventDetail } from "./parts/PortalEventDetail";
import { PortalExpenseDetail } from "./parts/PortalExpenseDetail";
import { PortalNotifications } from "./parts/PortalNotifications";
import { PortalNotificationsBell } from "./parts/PortalNotificationsBell";
import { PortalPager, paginate } from "./parts/portal-pager";
import {
  PortalMobileHeader,
  PortalRail,
  portalViewMeta,
  type PortalView,
} from "./parts/PortalNav";
import { PortalSection } from "./parts/portal-section";

const CopilotSidePanel = dynamic(
  () =>
    import("@/components/CopilotSidePanel").then(
      (module) => module.CopilotSidePanel,
    ),
  { ssr: false },
);

const DynamicIslandCopilot = dynamic(
  () =>
    import("@/components/DynamicIslandCopilot").then(
      (module) => module.DynamicIslandCopilot,
    ),
  { ssr: false },
);

interface Props {
  tenantId: string;
  member: MemberMeResponse;
  initialView?: PortalView;
  /** Event to open on mount, from `/share/events/<id>`. */
  initialEventId?: string | null;
}



function formatEventDate(
  value: string | null,
  intlLocale: string,
): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(intlLocale, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

/** The member/ghost surface of a group. Rendered on the share page, with no
 *  management sidebar or admin navigation. */
export function MemberPortal(props: Props) {
  return (
    <QuickActionProvider>
      <MemberPortalInner {...props} />
    </QuickActionProvider>
  );
}

function MemberPortalInner({
  tenantId,
  member,
  initialView = "overview",
  initialEventId = null,
}: Props) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const router = useRouter();
  const { logout } = useAuth();
  const { open } = useQuickAction();

  const [tenantName, setTenantName] = useState("");
  const [simplified, setSimplified] = useState<NetDebtPair[]>([]);
  const [expenses, setExpenses] = useState<CashOutResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [events, setEvents] = useState<EventListResponse[]>([]);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [qrTransfer, setQrTransfer] = useState<TransferResponse | null>(null);
  const [selectedExpense, setSelectedExpense] =
    useState<CashOutResponse | null>(null);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(
    initialEventId,
  );
  const [convertOnEventOpen, setConvertOnEventOpen] = useState(false);
  const activeView = initialView;
  const [isRailCollapsed, setIsRailCollapsed] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [expensesPage, setExpensesPage] = useState(1);
  const [historyPage, setHistoryPage] = useState(1);
  const [paymentsPage, setPaymentsPage] = useState(1);
  const [eventsPage, setEventsPage] = useState(1);
  const [membersPage, setMembersPage] = useState(1);
  const [pinOpen, setPinOpen] = useState(false);
  const mainRef = useRef<HTMLDivElement>(null);
  const hasLoaded = useRef(false);
  // The rail is the desktop navigation; the mobile top bar is below md.
  // Mount the bell in exactly one of them so its poll runs once.
  const isDesktopNav = useMediaQuery("(min-width: 768px)");

  const refresh = useCallback(
    () => setRefreshKey((key) => key + 1),
    [],
  );

  // A member's balances also move when someone else confirms a payment, so a
  // mounted tab must re-read on return. Without this the portal only refreshed
  // after the member's own writes and showed stale debt indefinitely.
  useEffect(() => {
    let lastRefresh = 0;
    const refreshIfStale = () => {
      if (Date.now() - lastRefresh < 3_000) return;
      lastRefresh = Date.now();
      refresh();
    };
    const onVisibility = () => {
      if (document.visibilityState === "visible") refreshIfStale();
    };
    window.addEventListener("focus", refreshIfStale);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.removeEventListener("focus", refreshIfStale);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [refresh]);

  const selectView = (view: PortalView) => {
    router.push(`/t/${tenantId}/share/${view}`);
  };

  const notificationsBell = (
    <PortalNotificationsBell
      tenantId={tenantId}
      unreadCount={unreadCount}
      onUnreadChange={setUnreadCount}
      onOpenAll={() => selectView("notifications")}
    />
  );

  useEffect(() => {
    let cancelled = false;
    if (!hasLoaded.current) setIsLoading(true);

    void Promise.allSettled([
      tenantApi.get(tenantId),
      settlementApi.simplified(tenantId),
      fetchAllPages((page) =>
        cashOutApi.list(tenantId, { page, page_size: 100 }),
      ),
      fetchAllPages((page) => transferApi.list(tenantId, page, 100)),
      fetchAllPages((page) =>
        eventApi.list(tenantId, { page, page_size: 100 }),
      ),
      memberApi.listAll(tenantId),
    ]).then((results) => {
      if (cancelled) return;
      const [
        tenantRes,
        simplifiedRes,
        expenseRes,
        transferRes,
        eventRes,
        memberRes,
      ] = results;

      if (tenantRes.status === "fulfilled") setTenantName(tenantRes.value.name);
      if (simplifiedRes.status === "fulfilled")
        setSimplified(simplifiedRes.value);
      if (expenseRes.status === "fulfilled") setExpenses(expenseRes.value);
      if (transferRes.status === "fulfilled")
        setTransfers(transferRes.value);
      if (eventRes.status === "fulfilled") setEvents(eventRes.value);
      if (memberRes.status === "fulfilled") setMembers(memberRes.value);
      hasLoaded.current = true;
      setIsLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshKey]);

  const position = useMemo(() => {
    const owedToYou = simplified
      .filter((debt) => debt.to_member_id === member.id)
      .reduce((total, debt) => total + debt.net_amount, 0);
    const youOwe = simplified
      .filter((debt) => debt.from_member_id === member.id)
      .reduce((total, debt) => total + debt.net_amount, 0);
    return {
      owedToYou,
      youOwe,
      net: netPositionFromDebtPairs(simplified, member.id),
    };
  }, [simplified, member.id]);
  const net = position.net;
  // PIN-only ghosts have no User row, and event RSVP requires a verified
  // account. Hide the write controls rather than let them 401.
  const canRsvp = Boolean(member.user_id);
  const isRealMember = Boolean(member.user_id);

  const myExpenses = useMemo(
    () =>
      expenses.filter(
        (expense) =>
          expense.paid_by === member.id ||
          expense.created_by === member.id ||
          expense.line_items.some((line) =>
            line.splits.some((split) => split.member_id === member.id),
          ),
      ),
    [expenses, member.id],
  );

  const myPendingApprovals = useMemo(
    () =>
      myExpenses.filter((expense) => {
        if (expense.status !== "pending_approval") return false;
        const voterIds = new Set(
          expense.line_items.flatMap((line) =>
            line.splits
              .filter((split) => split.share_amount > 0)
              .map((split) => split.member_id),
          ),
        );
        if (!voterIds.has(member.id)) return false;
        return !expense.approvals.some(
          (approval) => approval.member_id === member.id,
        );
      }),
    [myExpenses, member.id],
  );

  const openMemberTransfers = useMemo(
    () =>
      transfers.filter(
        (transfer) =>
          // A top-up / overpayment credit has no sender: it is not a member
          // paying this one, so it never belongs in the payment lists.
          Boolean(transfer.from_member_id) &&
          (transfer.from_member_id === member.id ||
            transfer.to_member_id === member.id) &&
          ["pending", "progressing", "partially_paid"].includes(
            transfer.status,
          ),
      ),
    [transfers, member.id],
  );

  // What the member can act on: money they still owe, or a payment they must
  // confirm. Everything else is waiting on the counterparty.
  const actionableTransfers = useMemo(
    () =>
      openMemberTransfers.filter(
        (transfer) =>
          (transfer.from_member_id === member.id &&
            transfer.status !== "progressing") ||
          (transfer.to_member_id === member.id &&
            transfer.status === "progressing"),
      ),
    [openMemberTransfers, member.id],
  );

  const waitingTransfers = useMemo(
    () =>
      openMemberTransfers.filter(
        (transfer) => !actionableTransfers.includes(transfer),
      ),
    [openMemberTransfers, actionableTransfers],
  );

  const completedTransfers = useMemo(
    () =>
      transfers.filter(
        (transfer) =>
          Boolean(transfer.from_member_id) &&
          transfer.status === "completed" &&
          (transfer.from_member_id === member.id ||
            transfer.to_member_id === member.id),
      ),
    [transfers, member.id],
  );

  const directory = useMemo(
    () =>
      members
        .filter((entry) => !entry.archived_at)
        .sort((a, b) => a.name.localeCompare(b.name)),
    [members],
  );

  const openEvents = useMemo(
    () =>
      events
        .filter((event) => event.status === "open")
        .sort((a, b) => (a.start_time ?? "").localeCompare(b.start_time ?? "")),
    [events],
  );

  const expensesView = paginate(myExpenses, expensesPage, 6);
  const historyView = paginate(completedTransfers, historyPage, 5);
  const paymentsView = paginate(actionableTransfers, paymentsPage, 5);
  const eventsView = paginate(events, eventsPage, 6);
  const membersView = paginate(directory, membersPage, 6);

  const spendByCategory = useMemo(() => {
    const byCategory = new Map<string, number>();
    for (const expense of myExpenses) {
      if (expense.status === "pending_approval" || expense.status === "cancelled") {
        continue;
      }
      const share = expense.line_items.reduce(
        (total, line) =>
          total +
          (line.splits.find((split) => split.member_id === member.id)
            ?.share_amount ?? 0),
        0,
      );
      if (share <= 0) continue;
      const category = expense.category || "other";
      byCategory.set(category, (byCategory.get(category) ?? 0) + share);
    }
    return [...byCategory.entries()]
      .map(([category, value]) => ({
        name: t(`cashOut.category.${category}`),
        value,
      }))
      .sort((a, b) => b.value - a.value);
  }, [myExpenses, member.id, t]);

  const positionData = useMemo(
    () =>
      [
        { name: t("share.portal.owedToYou"), value: position.owedToYou },
        { name: t("share.portal.youOwe"), value: position.youOwe },
      ].filter((entry) => entry.value > 0),
    [position.owedToYou, position.youOwe, t],
  );

  const nextEvent = openEvents[0] ?? null;
  const nextEventDate = nextEvent
    ? formatEventDate(nextEvent.start_time, intlLocale)
    : "";

  const myShare = (expense: CashOutResponse) =>
    expense.line_items.reduce(
      (total, line) =>
        total +
        (line.splits.find((split) => split.member_id === member.id)
          ?.share_amount ?? 0),
      0,
    );

  const handleTransferAction = async (
    transfer: TransferResponse,
    action: "request" | "approve" | "reject",
  ) => {
    setProcessingId(transfer.id);
    try {
      if (action === "request") {
        await paymentApi.requestReview(tenantId, transfer.id);
        toast.success(t("finance.transfer.reviewSent"));
      } else if (action === "approve") {
        await paymentApi.approvePayment(tenantId, transfer.id);
        toast.success(t("finance.transfer.approved"));
      } else {
        await paymentApi.rejectPayment(tenantId, transfer.id);
        toast.success(t("finance.transfer.rejected"));
      }
      refresh();
    } catch {
      toast.error(t("share.portal.loadFailed"));
    } finally {
      setProcessingId(null);
    }
  };

  const handleVote = async (eventId: string, vote: "yes" | "no") => {
    try {
      await eventApi.vote(tenantId, eventId, vote);
      refresh();
    } catch {
      toast.error(t("share.portal.loadFailed"));
    }
  };

  const handleUnvote = async (eventId: string) => {
    try {
      await eventApi.unvote(tenantId, eventId);
      refresh();
    } catch {
      toast.error(t("share.portal.loadFailed"));
    }
  };

  const openExpenseFromEvent = async (cashOutId: string) => {
    setConvertOnEventOpen(false);
    setSelectedEventId(null);
    try {
      const expense = await cashOutApi.get(tenantId, cashOutId);
      setSelectedExpense(expense);
    } catch {
      toast.error(t("share.portal.loadFailed"));
    }
  };

  const handleLogout = () => {
    const isGhost = !member.user_id;
    logout();
    toast.success(t("share.portal.signedOut"));
    router.replace(
      isGhost ? `/t/${tenantId}/share/pin` : "/login",
    );
  };

  const meta = portalViewMeta(activeView);

  const shell = (
      <div className="flex min-h-[100dvh] bg-transparent md:h-screen md:overflow-hidden md:gap-3 md:p-3">
        <PortalRail
          tenantName={tenantName || t("share.tenantFallback")}
          memberName={member.name}
          active={activeView}
          isCollapsed={isRailCollapsed}
          onToggleCollapse={() => setIsRailCollapsed((value) => !value)}
          onSelect={selectView}
          onChangePin={() => setPinOpen(true)}
          onLogout={handleLogout}
          notifications={isDesktopNav ? notificationsBell : undefined}
        />

        <div className="duo-canvas relative z-10 flex min-w-0 flex-1 flex-col overflow-visible pt-[calc(4.75rem+env(safe-area-inset-top))] md:overflow-hidden md:pt-0">
          <PortalMobileHeader
            tenantName={tenantName || t("share.tenantFallback")}
            memberName={member.name}
            active={activeView}
            onSelect={selectView}
            onChangePin={() => setPinOpen(true)}
            onLogout={handleLogout}
            notifications={isDesktopNav ? undefined : notificationsBell}
          />

          <div
            ref={mainRef}
            className="custom-scrollbar relative z-0 flex-1 overflow-visible px-3 pb-[calc(5rem+env(safe-area-inset-bottom))] pt-4 md:h-full md:overflow-y-auto md:px-6 md:pb-6 md:pt-5"
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="truncate text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                  {t("share.portal.title")} ·{" "}
                  {tenantName || t("share.tenantFallback")}
                </p>
                <h1 className="truncate text-2xl font-semibold tracking-tight text-foreground md:text-3xl">
                  {t(meta.labelKey)}
                </h1>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  {t(meta.subtitleKey)}
                </p>
              </div>
            </div>

            <PageTransition>
            {activeView === "overview" ? (
              <>
                <div className="grid gap-4 lg:grid-cols-5">
                  <Card className="duo-glass rounded-[var(--duo-radius)] lg:col-span-3">
                    <CardContent className="p-5">
                      <p className="text-xs font-medium text-muted-foreground">
                        {t("share.portal.position")}
                      </p>
                      {isLoading ? (
                        <div className="mt-3 h-9 w-40 animate-pulse rounded-md bg-muted" />
                      ) : (
                        <>
                          <p
                            className={`mt-2 flex items-center gap-2 text-3xl font-semibold tracking-tight tabular-nums ${
                              net > 0
                                ? "text-accent"
                                : net < 0
                                  ? "text-destructive"
                                  : "text-foreground"
                            }`}
                          >
                            {net === 0 ? (
                              t("share.portal.settled")
                            ) : (
                              <>
                                {net > 0 ? (
                                  <ArrowDownRight className="h-6 w-6" />
                                ) : (
                                  <ArrowUpRight className="h-6 w-6" />
                                )}
                                {formatVnd(Math.abs(net))}
                              </>
                            )}
                          </p>
                          <p className="mt-1 text-sm text-muted-foreground">
                            {net > 0
                              ? t("share.portal.owedToYou")
                              : net < 0
                                ? t("share.portal.youOwe")
                                : t("share.portal.settled")}
                          </p>
                          <p className="mt-2 text-xs text-muted-foreground">
                            {t("share.portal.owedToYou")}:{" "}
                            {formatVnd(position.owedToYou)} ·{" "}
                            {t("share.portal.youOwe")}:{" "}
                            {formatVnd(position.youOwe)}
                          </p>
                        </>
                      )}

                      <div className="mt-4 flex flex-wrap gap-2">
                        <Button
                          className="h-9 rounded-lg"
                          onClick={() => selectView("settle")}
                        >
                          <QrCode className="mr-2 h-4 w-4" />
                          {t("share.portal.settleUp")}
                        </Button>
                        <Button
                          variant="outline"
                          className="h-9 rounded-lg"
                          onClick={() => setPinOpen(true)}
                        >
                          <KeyRound className="mr-2 h-4 w-4" />
                          {t("share.portal.changePin")}
                        </Button>
                      </div>
                    </CardContent>
                  </Card>

                  <Card className="duo-glass rounded-[var(--duo-radius)] lg:col-span-2">
                    <CardHeader className="px-4 pb-2 pt-4">
                      <CardTitle className="text-xs font-medium text-muted-foreground">
                        {t("quickAction.title")}
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-1.5 p-3 pt-1">
                      <PortalAction
                        icon={Receipt}
                        label={t("share.portal.submitExpense")}
                        hint={t("share.portal.submitExpenseHint")}
                        onClick={() => open("expense")}
                      />
                      <PortalAction
                        icon={Sparkles}
                        label={t("share.portal.settleUp")}
                        hint={t("share.portal.settleHint")}
                        onClick={() => selectView("settle")}
                      />
                    </CardContent>
                  </Card>
                </div>

                <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <OverviewCard
                    icon={ClipboardCheck}
                    label={t("share.portal.pendingApprovals")}
                    value={myPendingApprovals.length}
                    openLabel={t("share.portal.open")}
                    onClick={() => selectView("expenses")}
                  />
                  <OverviewCard
                    icon={Send}
                    label={t("share.portal.needsAction")}
                    value={actionableTransfers.length}
                    openLabel={t("share.portal.open")}
                    onClick={() => selectView("payments")}
                  />
                  <OverviewCard
                    icon={CalendarDays}
                    label={t("share.portal.events")}
                    value={openEvents.length}
                    openLabel={t("share.portal.open")}
                    onClick={() => selectView("events")}
                  />
                  <OverviewCard
                    icon={Bell}
                    label={t("share.portal.notifications")}
                    value={unreadCount}
                    openLabel={t("share.portal.open")}
                    onClick={() => selectView("notifications")}
                  />
                </div>

                <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  <PortalIncomingEventCard
                    event={nextEvent}
                    dateLabel={nextEventDate}
                    onOpen={(eventId) => setSelectedEventId(eventId)}
                    onBrowse={() => selectView("events")}
                  />
                  <PortalDonutCard
                    title={t("share.portal.charts.spendTitle")}
                    help={t("share.portal.charts.spendHelp")}
                    emptyLabel={t("share.portal.charts.noSpend")}
                    data={spendByCategory}
                  />
                  <PortalDonutCard
                    title={t("share.portal.charts.positionTitle")}
                    help={t("share.portal.charts.positionHelp")}
                    emptyLabel={t("share.portal.settled")}
                    data={positionData}
                    colorIndices={[0, 4]}
                  />
                </div>
              </>
            ) : null}

            {activeView === "expenses" ? (
              <>
                <Button
                  className="mb-4 h-10 rounded-xl"
                  onClick={() => open("expense")}
                >
                  <Receipt className="mr-2 h-4 w-4" />
                  {t("share.portal.submitExpense")}
                </Button>
                <PortalSection
                  title={t("share.portal.myExpenses")}
                  empty={t("share.portal.noExpenses")}
                  isEmpty={!isLoading && myExpenses.length === 0}
                  action={
                    <PortalPager
                      page={expensesView.page}
                      pages={expensesView.pages}
                      onPageChange={setExpensesPage}
                    />
                  }
                >
                  {expensesView.items.map((expense) => {
                    const paidByMe = expense.paid_by === member.id;
                    return (
                      <button
                        type="button"
                        key={expense.id}
                        onClick={() => setSelectedExpense(expense)}
                        className="flex w-full items-center justify-between gap-3 py-3 text-left hover:bg-muted/40"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-foreground">
                            {expense.title || expense.category}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {new Date(expense.created_at).toLocaleDateString(
                              intlLocale,
                            )}{" "}
                            · {statusLabel(expense.status, "cashout", t)}
                          </p>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="text-sm font-semibold tabular-nums text-foreground">
                            {formatVnd(myShare(expense))}
                          </p>
                          <p className="text-[11px] text-muted-foreground">
                            {t("share.portal.yourShare")}
                          </p>
                          {paidByMe ? (
                            <p className="text-[11px] text-muted-foreground">
                              {t("share.portal.paidTotal", {
                                amount: formatVnd(expense.total_amount),
                              })}
                            </p>
                          ) : null}
                        </div>
                      </button>
                    );
                  })}
                </PortalSection>
              </>
            ) : null}

            {activeView === "payments" ? (
              <>
                <PortalSection
                  title={t("share.portal.actionRequired")}
                  empty={t("share.portal.noActionRequired")}
                  isEmpty={!isLoading && actionableTransfers.length === 0}
                  action={
                    <PortalPager
                      page={paymentsView.page}
                      pages={paymentsView.pages}
                      onPageChange={setPaymentsPage}
                    />
                  }
                >
                  {paymentsView.items.map((transfer) => (
                    <TransferRow
                      key={transfer.id}
                      transfer={transfer}
                      memberId={member.id}
                      busy={processingId === transfer.id}
                      onQr={setQrTransfer}
                      onRequest={(row) =>
                        void handleTransferAction(row, "request")
                      }
                      onApprove={(row) =>
                        void handleTransferAction(row, "approve")
                      }
                      onReject={(row) =>
                        void handleTransferAction(row, "reject")
                      }
                    />
                  ))}
                </PortalSection>

                <PortalSection
                  title={t("share.portal.waitingOthers")}
                  empty={t("share.portal.noWaiting")}
                  isEmpty={!isLoading && waitingTransfers.length === 0}
                >
                  {waitingTransfers.map((transfer) => (
                    <TransferRow
                      key={transfer.id}
                      transfer={transfer}
                      memberId={member.id}
                      busy={false}
                      onQr={setQrTransfer}
                      onRequest={() => {}}
                      onApprove={() => {}}
                      onReject={() => {}}
                    />
                  ))}
                </PortalSection>

                <PortalSection
                  title={t("share.portal.paymentHistory")}
                  empty={t("share.portal.noPaymentHistory")}
                  isEmpty={!isLoading && completedTransfers.length === 0}
                  action={
                    <PortalPager
                      page={historyView.page}
                      pages={historyView.pages}
                      onPageChange={setHistoryPage}
                    />
                  }
                >
                  {historyView.items.map((transfer) => {
                    const outgoing = transfer.from_member_id === member.id;
                    const counterparty = outgoing
                      ? transfer.to_member_name
                      : transfer.from_member_name;
                    return (
                      <div
                        key={transfer.id}
                        className="flex items-center justify-between gap-3 py-3"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-foreground">
                            {outgoing
                              ? t("share.portal.payTo", {
                                  name: counterparty ?? "—",
                                })
                              : t("share.portal.paysYou", {
                                  name: counterparty ?? "—",
                                })}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {new Date(
                              transfer.completed_at ?? transfer.created_at,
                            ).toLocaleDateString(intlLocale)}
                          </p>
                        </div>
                        <div className="shrink-0 text-right">
                          <p className="text-sm font-semibold tabular-nums text-foreground">
                            {formatVnd(transfer.amount)}
                          </p>
                          <p className="text-[11px] text-accent">
                            {t("share.portal.completed")}
                          </p>
                        </div>
                      </div>
                    );
                  })}
                </PortalSection>
              </>
            ) : null}

            {activeView === "settle" ? (
              <PortalFinance
                tenantId={tenantId}
                member={member}
                simplified={simplified}
                transfers={transfers}
                refreshKey={refreshKey}
                onChanged={refresh}
              />
            ) : null}

            {activeView === "events" ? (
              <>
                <PortalSection
                  title={t("share.portal.events")}
                  empty={t("share.portal.noEvents")}
                  isEmpty={!isLoading && events.length === 0}
                  action={
                    <PortalPager
                      page={eventsView.page}
                      pages={eventsView.pages}
                      onPageChange={setEventsPage}
                    />
                  }
                >
                  {eventsView.items.map((event) => (
                    <div
                      key={event.id}
                      className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setConvertOnEventOpen(false);
                          setSelectedEventId(event.id);
                        }}
                        className="min-w-0 text-left"
                      >
                        <span className="flex min-w-0 flex-wrap items-center gap-2">
                          <span className="truncate text-sm font-medium text-foreground hover:underline">
                            {event.title}
                          </span>
                          <EventStatusPill status={event.status} />
                        </span>
                        <p className="text-xs text-muted-foreground">
                          {formatEventDate(event.start_time, intlLocale)}
                          {event.location ? ` · ${event.location}` : ""} ·{" "}
                          {t("share.portal.votes", {
                            count: event.vote_count,
                          })}
                        </p>
                      </button>
                      <div className="flex flex-wrap items-center gap-2">
                        {event.status === "open" && canRsvp ? (
                          <>
                            {event.is_joined ? (
                              <>
                                <span className="inline-flex items-center gap-1 text-xs font-medium text-accent">
                                  <CheckCircle2 className="h-3.5 w-3.5" />
                                  {t("share.portal.youAreIn")}
                                </span>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-8 rounded-lg"
                                  onClick={() => void handleUnvote(event.id)}
                                >
                                  {t("share.portal.undo")}
                                </Button>
                              </>
                            ) : (
                              <Button
                                size="sm"
                                className="h-8 rounded-lg"
                                onClick={() => void handleVote(event.id, "yes")}
                              >
                                {t("share.portal.join")}
                              </Button>
                            )}
                            <Button
                              size="sm"
                              variant="outline"
                              className="h-8 rounded-lg"
                              onClick={() => void handleVote(event.id, "no")}
                            >
                              {t("share.portal.cantGo")}
                            </Button>
                          </>
                        ) : null}
                        {event.created_by_member_id === member.id &&
                        event.status === "voting_closed" ? (
                          <Button
                            size="sm"
                            className="h-8 rounded-lg"
                            onClick={() => {
                              setConvertOnEventOpen(true);
                              setSelectedEventId(event.id);
                            }}
                          >
                            <Wallet className="mr-1.5 h-3.5 w-3.5" />
                            {t("events.detail.convert")}
                          </Button>
                        ) : event.status !== "open" ||
                          event.created_by_member_id === member.id ? (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-8 rounded-lg"
                            onClick={() => {
                              setConvertOnEventOpen(false);
                              setSelectedEventId(event.id);
                            }}
                          >
                            {event.created_by_member_id === member.id
                              ? t("share.portal.manageEvent")
                              : t("share.portal.viewEvent")}
                          </Button>
                        ) : null}
                        {event.status === "open" && !canRsvp ? (
                          <span className="text-[11px] text-muted-foreground">
                            {t("share.portal.rsvpAccountOnly")}
                          </span>
                        ) : null}
                      </div>
                    </div>
                  ))}
                </PortalSection>

                <PortalCalendar
                  tenantId={tenantId}
                  refreshKey={refreshKey}
                  onEventClick={(event) => {
                    setConvertOnEventOpen(false);
                    setSelectedEventId(event.id);
                  }}
                />
              </>
            ) : null}

            {activeView === "members" ? (
              <PortalSection
                title={t("share.portal.members")}
                empty={t("share.portal.noMembers")}
                isEmpty={!isLoading && directory.length === 0}
                action={
                  <PortalPager
                    page={membersView.page}
                    pages={membersView.pages}
                    onPageChange={setMembersPage}
                  />
                }
              >
                {membersView.items.map((entry) => (
                  <div
                    key={entry.id}
                    className="flex items-center justify-between gap-3 py-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">
                        {entry.name}
                        {entry.id === member.id
                          ? ` · ${t("share.portal.you")}`
                          : ""}
                      </p>
                      <p className="truncate text-xs text-muted-foreground">
                        {entry.phone || entry.email || "—"}
                      </p>
                    </div>
                    <span className="shrink-0 rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                      {t(
                        `members.role.${
                          entry.role === "tenant_admin" ? "admin" : entry.role
                        }`,
                      )}
                    </span>
                  </div>
                ))}
              </PortalSection>
            ) : null}

            {activeView === "notifications" ? (
              <PortalNotifications
                tenantId={tenantId}
                onUnreadChange={setUnreadCount}
              />
            ) : null}

            </PageTransition>

            <p className="mt-6 flex items-center justify-center gap-1.5 text-[11px] text-muted-foreground">
              <Wallet className="h-3 w-3" />
              {t("share.legal")}
            </p>
          </div>
        </div>

        {isRealMember ? (
          <>
            <CopilotSidePanel
              tenantId={tenantId}
              mobileFabOffsetClassName="bottom-[calc(1rem+env(safe-area-inset-bottom))]"
            />
            <DynamicIslandCopilot tenantId={tenantId} />
          </>
        ) : null}
      </div>
  );

  return (
    <>
      {isRealMember ? (
        <PortalCopilotProvider tenantId={tenantId}>
          {shell}
        </PortalCopilotProvider>
      ) : (
        shell
      )}

      <PortalExpenseDetail
        expense={selectedExpense}
        memberId={member.id}
        memberRole={member.role}
        members={members}
        onClose={() => setSelectedExpense(null)}
        onChanged={refresh}
      />

      <PortalEventDetail
        tenantId={tenantId}
        eventId={selectedEventId}
        canRsvp={canRsvp}
        currentMember={member}
        members={members}
        startInConvert={convertOnEventOpen}
        onOpenExpense={(cashOutId) => void openExpenseFromEvent(cashOutId)}
        onClose={() => {
          setConvertOnEventOpen(false);
          setSelectedEventId(null);
          // The detail came from a `/share/events/<id>` URL: drop the id so
          // a refresh or back-button lands on the list, not a dead panel.
          if (initialEventId) {
            router.replace(`/t/${tenantId}/share/events`);
          }
        }}
        onChanged={refresh}
      />

      <QuickActionOverlay tenantId={tenantId} onSuccess={refresh} />

      {qrTransfer ? (
        <SimpleTransferQrModal
          tenantId={tenantId}
          transferId={qrTransfer.id}
          amount={qrTransfer.remaining_amount || qrTransfer.amount}
          receiverName={qrTransfer.to_member_name ?? t("finance.receiver")}
          onSuccess={() => {
            setQrTransfer(null);
            refresh();
          }}
        />
      ) : null}

      <Dialog open={pinOpen} onOpenChange={setPinOpen}>
        <DialogContent className="sm:max-w-md rounded-2xl">
          <DialogHeader>
            <DialogTitle>{t("share.portal.changePinTitle")}</DialogTitle>
            <DialogDescription>
              {t("share.portal.changePinDesc")}
            </DialogDescription>
          </DialogHeader>
          <MyPinForm
            tenantId={tenantId}
            hasPin={Boolean(member.has_pin)}
            onChanged={refresh}
          />
        </DialogContent>
      </Dialog>
    </>
  );
}

function PortalAction({
  icon: Icon,
  label,
  hint,
  onClick,
}: {
  icon: typeof Receipt;
  label: string;
  hint: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="duo-press group flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition-colors hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground transition-colors group-hover:text-primary">
        <Icon className="h-4 w-4" />
      </div>
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-foreground">{label}</p>
        <p className="truncate text-[11px] text-muted-foreground">{hint}</p>
      </div>
    </button>
  );
}


function TransferRow({
  transfer,
  memberId,
  busy,
  onQr,
  onRequest,
  onApprove,
  onReject,
}: {
  transfer: TransferResponse;
  memberId: string;
  busy: boolean;
  onQr: (transfer: TransferResponse) => void;
  onRequest: (transfer: TransferResponse) => void;
  onApprove: (transfer: TransferResponse) => void;
  onReject: (transfer: TransferResponse) => void;
}) {
  const { t } = useLocale();
  const outgoing = transfer.from_member_id === memberId;
  const counterparty = outgoing
    ? transfer.to_member_name ?? "—"
    : transfer.from_member_name ?? "—";

  return (
    <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-foreground">
          {outgoing
            ? t("share.portal.payTo", { name: counterparty })
            : t("share.portal.paysYou", { name: counterparty })}
        </p>
        <p className="text-xs text-muted-foreground">
          {formatVnd(transfer.remaining_amount || transfer.amount)} ·{" "}
          {statusLabel(transfer.status, "transfer", t)}
        </p>
        {transfer.paid_amount > 0 ? (
          <p className="text-[11px] text-muted-foreground">
            {t("share.portal.paidOf", {
              paid: formatVnd(transfer.paid_amount),
              total: formatVnd(transfer.amount),
            })}
          </p>
        ) : null}
        {outgoing && transfer.status === "progressing" ? (
          <p className="text-[11px] text-muted-foreground">
            {t("share.portal.waitingThemConfirm", { name: counterparty })}
          </p>
        ) : null}
        {!outgoing && transfer.status !== "progressing" ? (
          <p className="text-[11px] text-muted-foreground">
            {t("share.portal.waitingThemPay", { name: counterparty })}
          </p>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {outgoing &&
        (transfer.status === "pending" ||
          transfer.status === "partially_paid") ? (
          <Button
            size="sm"
            variant="outline"
            className="h-8 rounded-lg"
            onClick={() => onQr(transfer)}
          >
            <QrCode className="mr-1.5 h-3.5 w-3.5" />
            {t("share.portal.qr")}
          </Button>
        ) : null}
        {outgoing && transfer.status === "pending" ? (
          <Button
            size="sm"
            className="h-8 rounded-lg"
            disabled={busy}
            onClick={() => onRequest(transfer)}
          >
            {t("share.portal.ivePaid")}
          </Button>
        ) : null}
        {!outgoing && transfer.status === "progressing" ? (
          <>
            <Button
              size="sm"
              className="h-8 rounded-lg"
              disabled={busy}
              onClick={() => onApprove(transfer)}
            >
              <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" />
              {t("share.portal.confirmReceived")}
            </Button>
            <Button
              size="sm"
              variant="destructive"
              className="h-8 rounded-lg"
              disabled={busy}
              onClick={() => onReject(transfer)}
            >
              <XCircle className="mr-1.5 h-3.5 w-3.5" />
              {t("share.portal.reject")}
            </Button>
          </>
        ) : null}
      </div>
    </div>
  );
}

function OverviewCard({
  icon: Icon,
  label,
  value,
  openLabel,
  onClick,
}: {
  icon: typeof Receipt;
  label: string;
  value: number;
  openLabel: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="duo-glass duo-press flex flex-col gap-3 rounded-[var(--duo-radius)] p-4 text-left"
    >
      <div className="flex min-w-0 items-center gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Icon className="h-4 w-4" />
        </div>
        <span className="min-w-0 text-sm font-medium leading-tight text-foreground">
          {label}
        </span>
      </div>
      <div className="flex items-end justify-between gap-2">
        <span className="text-2xl font-semibold tabular-nums text-foreground">
          {value}
        </span>
        <span className="text-[11px] font-medium text-primary">
          {openLabel}
        </span>
      </div>
    </button>
  );
}

function PortalCopilotProvider({
  tenantId,
  children,
}: {
  tenantId: string;
  children: ReactNode;
}) {
  return (
    <CopilotSessionProvider tenantId={tenantId}>
      <PortalCopilotBridge tenantId={tenantId}>
        {children}
      </PortalCopilotBridge>
    </CopilotSessionProvider>
  );
}

function PortalCopilotBridge({
  tenantId,
  children,
}: {
  tenantId: string;
  children: ReactNode;
}) {
  const { sessionId } = useCopilotSession();
  return (
    <CopilotKitBoundary
      sessionId={sessionId}
      tenantId={tenantId}
      waitForProvider
      fallback={
        <div className="flex h-screen items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      }
    >
      {children}
    </CopilotKitBoundary>
  );
}
