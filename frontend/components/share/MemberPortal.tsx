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
import { CheckCircle2, Loader2, Receipt, Wallet } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { PortalFinance } from "./parts/PortalFinance";
import { PortalHome } from "./parts/PortalHome";
import { CopilotKitBoundary } from "@/components/CopilotKitBoundary";
import { PageTransition } from "@/components/motion/PageTransition";
import {
  CopilotSessionProvider,
  useCopilotSession,
} from "@/lib/context/copilot-session-context";
import { MyPinForm } from "@/components/settings/group/MyPinForm";
import { QuickActionOverlay } from "@/components/QuickActionOverlay";
import {
  QuickActionProvider,
  useQuickAction,
} from "@/components/parts/context/quick-action-context";
import { useAuth } from "@/components/cash-out/context/auth";
import { useLocale } from "@/components/members/context/locale-context";
import { tenantApi } from "@/components/settings/api/tenant";
import { formatVnd } from "@/lib/api";
import {
  cashOutApi,
  eventApi,
  memberApi,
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
import { PortalEventDetail } from "./parts/PortalEventDetail";
import { PortalExpenseDetail } from "./parts/PortalExpenseDetail";
import {
  getCashOutMemberSlots,
  hasExtraSlots,
} from "@/components/cash-out/helpers/cash-out-helpers";
import { PortalNotifications } from "./parts/PortalNotifications";
import { PortalSettings } from "./parts/PortalSettings";
import { PortalNotificationsBell } from "./parts/PortalNotificationsBell";
import { PortalPager, paginate } from "./parts/portal-pager";
import { memberShareWithSlots } from "./parts/portal-slots";
import {
  PortalMobileHeader,
  PortalMobileNav,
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
  const [selectedExpense, setSelectedExpense] =
    useState<CashOutResponse | null>(null);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(
    initialEventId,
  );
  const [convertOnEventOpen, setConvertOnEventOpen] = useState(false);
  const activeView = initialView;
  const [isRailCollapsed, setIsRailCollapsed] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [debtsReady, setDebtsReady] = useState(false);
  const [transfersReady, setTransfersReady] = useState(false);
  const [expensesPage, setExpensesPage] = useState(1);
  const [eventsPage, setEventsPage] = useState(1);
  const [membersPage, setMembersPage] = useState(1);
  const [pinOpen, setPinOpen] = useState(false);
  const mainRef = useRef<HTMLDivElement>(null);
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
      if (simplifiedRes.status === "fulfilled") {
        setSimplified(simplifiedRes.value);
      }
      setDebtsReady(simplifiedRes.status === "fulfilled");
      if (expenseRes.status === "fulfilled") setExpenses(expenseRes.value);
      if (transferRes.status === "fulfilled") {
        setTransfers(transferRes.value);
      }
      setTransfersReady(transferRes.status === "fulfilled");
      if (eventRes.status === "fulfilled") setEvents(eventRes.value);
      if (memberRes.status === "fulfilled") setMembers(memberRes.value);
      setIsLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshKey]);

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

  const directory = useMemo(
    () =>
      members
        .filter((entry) => !entry.archived_at)
        .sort((a, b) => a.name.localeCompare(b.name)),
    [members],
  );

  const myShare = (expense: CashOutResponse) =>
    expense.line_items.reduce(
      (total, line) =>
        total +
        (line.splits.find((split) => split.member_id === member.id)
          ?.share_amount ?? 0),
      0,
    );

  const myExtraSlots = (expense: CashOutResponse) => {
    const summary = getCashOutMemberSlots(expense).get(member.id);
    return hasExtraSlots(summary) ? summary! : null;
  };

  const expensesView = paginate(myExpenses, expensesPage, 6);
  const eventsView = paginate(events, eventsPage, 6);
  const membersView = paginate(directory, membersPage, 6);

  const expenseTitles = useMemo(
    () =>
      Object.fromEntries(
        expenses.map((expense) => [
          expense.id,
          expense.title || expense.category,
        ]),
      ),
    [expenses],
  );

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
          onCreateExpense={() => open("expense")}
          onLogout={handleLogout}
          notifications={isDesktopNav ? notificationsBell : undefined}
        />

        <div className="duo-canvas relative z-10 flex min-w-0 flex-1 flex-col overflow-visible pt-[calc(4.75rem+env(safe-area-inset-top))] md:overflow-hidden md:pt-0">
          <PortalMobileHeader
            tenantName={tenantName || t("share.tenantFallback")}
            memberName={member.name}
            active={activeView}
            onSelect={selectView}
            onLogout={handleLogout}
            notifications={isDesktopNav ? undefined : notificationsBell}
          />

          <div
            ref={mainRef}
            className="custom-scrollbar relative z-0 flex-1 overflow-visible px-3 pb-[calc(7rem+env(safe-area-inset-bottom))] pt-4 md:h-full md:overflow-y-auto md:px-6 md:pb-6 md:pt-5"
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
              isLoading ? (
                <div className="duo-glass h-32 animate-pulse rounded-[var(--duo-radius)]" />
              ) : (
                <PortalHome
                  memberId={member.id}
                  debtsReady={debtsReady}
                  transfersReady={transfersReady}
                  simplified={simplified}
                  transfers={transfers}
                  expenseTitles={expenseTitles}
                  pendingApprovals={myPendingApprovals.length}
                  onOpenSettle={() => selectView("settle")}
                  onOpenExpenses={() => selectView("expenses")}
                  onOpenExpense={(cashOutId) =>
                    void openExpenseFromEvent(cashOutId)
                  }
                  onRetry={refresh}
                />
              )
            ) : null}

            {activeView === "expenses" ? (
              <>
                <div className="mb-3 flex justify-end">
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-9 rounded-lg"
                    onClick={() => open("expense")}
                  >
                    <Receipt className="mr-2 h-3.5 w-3.5" />
                    {t("share.portal.submitExpense")}
                  </Button>
                </div>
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
                    const extraSlots = myExtraSlots(expense);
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
                          <p
                            className={
                              extraSlots
                                ? "text-[11px] font-medium text-primary"
                                : "text-[11px] text-muted-foreground"
                            }
                          >
                            {extraSlots
                              ? memberShareWithSlots(extraSlots, t)
                              : t("share.portal.yourShare")}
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

            {activeView === "settle" ? (
              <PortalFinance
                tenantId={tenantId}
                member={member}
                debtsReady={debtsReady}
                transfersReady={transfersReady}
                simplified={simplified}
                transfers={transfers}
                refreshKey={refreshKey}
                onChanged={refresh}
                onRetry={refresh}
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

            {activeView === "settings" ? (
              <PortalSettings
                tenantId={tenantId}
                member={member}
                onChangePin={() => setPinOpen(true)}
                onLogout={handleLogout}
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
              mobileFabOffsetClassName="bottom-24"
            />
            <DynamicIslandCopilot tenantId={tenantId} />
          </>
        ) : null}

        <PortalMobileNav active={activeView} onSelect={selectView} />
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
