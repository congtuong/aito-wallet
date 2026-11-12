"use client";

import { use, useEffect, useRef, useState, useCallback, useMemo } from "react";
import Link from "next/link";
import gsap from "gsap";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2, Plus, Search, Users as UsersIcon } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { PaginationControls } from "@/components/finance/ui/pagination-controls";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { TabTransition } from "@/components/motion/TabTransition";
import { SidePanel } from "@/components/members/ui/side-panel";
import { MembersListView } from "@/components/members/MembersListView";
import { MembersBalancesView } from "@/components/members/MembersBalancesView";
import { MemberEditForm } from "@/components/members/MemberEditForm";
import { CreateMemberForm } from "@/components/members/CreateMemberForm";
import { MergeMemberDialog } from "@/components/members/MergeMemberDialog";
import {
  MemberListToolbar,
  type MemberFilter,
} from "@/components/members/MemberListToolbar";
import { ArchiveSidePanel } from "@/components/members/ArchiveSidePanel";
import { MemberDetailSidePanel } from "@/components/members/MemberDetailSidePanel";
import { MemberPinDialogProvider } from "@/components/members/context/pin-dialog-context";
import { CopyTenantShareLinkButton } from "@/components/members/CopyTenantShareLinkButton";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { usePaginatedData } from "@/components/finance/hooks/use-paginated-data";
import { useLocale } from "@/components/members/context/locale-context";
import { memberApi } from "@/components/members/api/member";
import { settlementApi } from "@/components/members/api/settlement";
import { formatVnd } from "@/lib/api/format";
import type {
  MemberMeResponse,
  MemberResponse,
} from "@/components/members/types/member";
import type { DebtPair } from "@/components/members/types/settlement";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E, STAGGER } from "@/lib/motion/tokens";

type View = "list" | "balances";

export default function MembersPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { tenantId } = use(params);
  const { t } = useLocale();

  const [view, setView] = useState<View>("list");
  const [searchQuery, setSearchQuery] = useState("");
  // Phase 08 server-side search: a debounced mirror of ``searchQuery`` that
  // is what we actually send to the API. Keeps typing snappy and avoids one
  // request per keystroke. 300ms is the spec target.
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [filter, setFilter] = useState<MemberFilter>("all");
  const [editingId, setEditingId] = useState<string | null>(null);
  // Deep-link `?new=1` opens the create slide-over. Mirrors the edit
  // pattern so the empty-state CTA / share-link path can land directly
  // on the new-member flow without a dedicated full-page form.
  const [creating, setCreating] = useState(false);
  const [settleModalOpen, setSettleModalOpen] = useState(false);
  const [targetMemberId, setTargetMemberId] = useState<string | null>(null);
  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [debtPairsLoading, setDebtPairsLoading] = useState(false);
  const [selectedDebtPair, setSelectedDebtPair] = useState<DebtPair | null>(
    null,
  );
  const [archiveOpen, setArchiveOpen] = useState(false);
  // Admin merge: the row that will be absorbed + the survivor candidates.
  const [mergeSourceId, setMergeSourceId] = useState<string | null>(null);
  const [mergeCandidates, setMergeCandidates] = useState<MemberResponse[]>([]);
  // Row click → open side panel (no navigation). MemberDetailSidePanel owns
  // the data fetch so the list state stays clean.
  const [detailMemberId, setDetailMemberId] = useState<string | null>(null);

  // Deep-link: /members?edit={id} opens slide-over on mount.
  useEffect(() => {
    const editParam = searchParams?.get("edit");
    if (editParam) {
      setEditingId(editParam);
      const next = new URLSearchParams(searchParams.toString());
      next.delete("edit");
      const qs = next.toString();
      router.replace(qs ? `?${qs}` : window.location.pathname, {
        scroll: false,
      });
    }
    const newParam = searchParams?.get("new");
    if (newParam === "1") {
      setCreating(true);
      const next = new URLSearchParams(searchParams.toString());
      next.delete("new");
      const qs = next.toString();
      router.replace(qs ? `?${qs}` : window.location.pathname, {
        scroll: false,
      });
    }
    const filterParam = searchParams?.get("filter");
    if (
      filterParam === "all" ||
      filterParam === "members" ||
      filterParam === "archived"
    ) {
      setFilter(filterParam);
    }
  }, [searchParams, router]);

  // Phase 08: debounce the search input. 300ms matches the plan; the spec
  // requires <300ms server latency on 5k members so we only need to debounce
  // the *client* side from typing rapid keystrokes.
  useEffect(() => {
    const handle = setTimeout(() => setDebouncedQuery(searchQuery.trim()), 300);
    return () => clearTimeout(handle);
  }, [searchQuery]);

  const members = usePaginatedData<MemberResponse>({
    fetcher: useCallback(
      (page, pageSize) =>
        memberApi.list(tenantId, page, pageSize, {
          q: debouncedQuery || undefined,
          archived: filter === "archived" ? true : undefined,
        }),
      [tenantId, debouncedQuery, filter],
    ),
    deps: [tenantId, debouncedQuery, filter],
  });

  const [currentMember, setCurrentMember] = useState<MemberMeResponse | null>(
    null,
  );

  // Resolve the caller through `members/me`, not the filtered page in view:
  // searching for someone else must not hide admin-only actions.
  useEffect(() => {
    let cancelled = false;
    memberApi
      .me(tenantId)
      .then((me) => {
        if (!cancelled) setCurrentMember(me);
      })
      .catch(() => {
        if (!cancelled) setCurrentMember(null);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId]);

  const filteredMembers = members.items.filter((m) => {
    // `members` filter: every member has a linked user_id, so this is a
    // no-op defensive check kept for filter stability.
    if (filter === "members") return m.user_id != null;
    return true;
  });

  // Empty-state resolution for the list view. Three surfaces:
  //   * `no-members` — tenant is brand new, no filter active
  //   * `all-archived` — filter=archived and nothing left to show
  //   * `no-matches` — search/filter zeroed the visible list
  const hasActiveFilter = filter !== "all" || debouncedQuery.trim().length > 0;
  const isEmpty = !members.loading && filteredMembers.length === 0;
  const emptyVariant: "no-members" | "all-archived" | "no-matches" = !isEmpty
    ? "no-matches"
    : members.totalPages === 0 && !hasActiveFilter
      ? "no-members"
      : filter === "archived"
        ? "all-archived"
        : "no-matches";

  const fetchDebtPairs = useCallback(
    async (memberId: string) => {
      setDebtPairsLoading(true);
      try {
        const pairs = await settlementApi.debtPairs(tenantId, memberId);
        setDebtPairs(pairs);
        // Auto-pick the only pair for single-counterparty debtors so the QR
        // modal opens immediately. Multi-counterparty cases force the picker.
        if (pairs.length === 1) setSelectedDebtPair(pairs[0]);
      } catch (error) {
        console.error(error);
        toast.error(t("members.settleFetchFailed") || "Failed to fetch debts");
      } finally {
        setDebtPairsLoading(false);
      }
    },
    [tenantId, t],
  );

  const openSettleModal = (memberId: string) => {
    setTargetMemberId(memberId);
    setSelectedDebtPair(null);
    setDebtPairs([]);
    setSettleModalOpen(true);
    fetchDebtPairs(memberId);
  };

  // Row click opens the detail side panel inline; no navigation. Users can
  // still reach the dedicated detail page via the URL (?member= deep link).
  const handleMemberClick = (memberId: string) => {
    setDetailMemberId(memberId);
  };

  const handleDelete = async (memberId: string) => {
    if (!confirm(t("members.deleteConfirm"))) return;
    try {
      await memberApi.delete(tenantId, memberId);
      members.refresh();
      toast.success(t("members.deleteSuccess"));
    } catch (error) {
      console.error("Failed to delete member:", error);
      toast.error(t("members.deleteFailed"));
    }
  };

  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);
  useEffect(() => {
    if (members.loading || hasAnimated.current) return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        gsap.from(".animate-header", {
          y: -20,
          opacity: 0,
          duration: D.entrance,
          ease: E.expo,
        });
        gsap.from(".animate-section", {
          y: 20,
          opacity: 0,
          duration: D.entrance,
          delay: 0.15,
          ease: E.expo,
          stagger: STAGGER,
        });
      }, containerRef);
      return () => ctx.revert();
    });
  }, [members.loading]);

  const direction = view === "balances" ? "forward" : "back";
  const isAdmin =
    currentMember?.role === "admin" || currentMember?.role === "owner";

  const openMerge = async (memberId: string) => {
    setMergeSourceId(memberId);
    try {
      const candidates = await memberApi.listAll(tenantId);
      setMergeCandidates(candidates);
    } catch {
      setMergeCandidates(members.items);
    }
  };

  const mergeSource = useMemo(
    () =>
      mergeCandidates.find((m) => m.id === mergeSourceId) ??
      members.items.find((m) => m.id === mergeSourceId) ??
      null,
    [mergeCandidates, members.items, mergeSourceId],
  );

  return (
    // One owner for the member PIN dialogs: both the list rows and the
    // detail panel's action bar trigger them, and a dialog must survive the
    // row that opened it disappearing from a search.
    <MemberPinDialogProvider
      tenantId={tenantId}
      onChanged={() => members.refresh()}
    >
      <div ref={containerRef} className="space-y-6 pb-20">
        {/* Header — same compact shape as finance/dashboard: title left, action
            group right. View toggle lives in the same row so switching contexts
            never requires leaving the header. */}
        <div className="animate-header flex flex-col gap-4 rounded-2xl border border-border/70 bg-card p-5 md:flex-row md:items-center md:justify-between md:p-6">
          <div className="min-w-0 space-y-0.5">
            <h1 className="flex items-center gap-3 text-2xl font-semibold tracking-tight">
              <UsersIcon className="h-5 w-5 text-primary" />
              {t("members.title")}
            </h1>
            <p className="text-sm text-muted-foreground">
              {t("members.subtitle")}
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2 md:flex-nowrap">
            <div className="flex gap-1 rounded-lg border border-border/60 bg-muted/30 p-1">
              <button
                type="button"
                onClick={() => setView("list")}
                className={`h-7 rounded-md px-2.5 text-xs font-medium transition-colors ${
                  view === "list"
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {t("members.view.list")}
              </button>
              <button
                type="button"
                onClick={() => setView("balances")}
                className={`h-7 rounded-md px-2.5 text-xs font-medium transition-colors ${
                  view === "balances"
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {t("members.view.balances")}
              </button>
            </div>

            <CopyTenantShareLinkButton
              tenantId={tenantId}
              className="h-9 rounded-lg px-3 text-xs"
            />

            <Link href={`/t/${tenantId}/members/new`}>
              <Button className="h-9 rounded-lg px-3 text-xs">
                <Plus className="mr-1.5 h-3.5 w-3.5" />
                {t("members.addMember")}
              </Button>
            </Link>
          </div>
        </div>

        {/* Search — list view only, sits in its own compact row. */}
        {view === "list" && (
          <div className="animate-section flex flex-wrap items-center justify-between gap-3">
            <div className="relative w-full md:w-80">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder={t("members.searchPlaceholder")}
                className="pl-9 h-9 rounded-lg border-border bg-card"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <MemberListToolbar value={filter} onChange={setFilter} />
          </div>
        )}

        {/* View switcher */}
        <div className="animate-section">
          <TabTransition tabKey={view} direction={direction}>
            {view === "list" ? (
              <MembersListView
                members={filteredMembers}
                loading={members.loading}
                tenantId={tenantId}
                emptyVariant={emptyVariant}
                hasActiveFilter={hasActiveFilter}
                onClearFilter={() => {
                  setFilter("all");
                  setSearchQuery("");
                }}
                onMemberClick={handleMemberClick}
                onEdit={setEditingId}
                onSettle={openSettleModal}
                onDelete={handleDelete}
                onViewArchived={() => setArchiveOpen(true)}
                isAdmin={isAdmin}
                onMerge={(id) => {
                  void openMerge(id);
                }}
              />
            ) : (
              <MembersBalancesView
                members={filteredMembers}
                onSettlePair={(fromId) => openSettleModal(fromId)}
              />
            )}
          </TabTransition>
        </div>

        {view === "list" && members.totalPages > 1 && (
          <div className="animate-section">
            <PaginationControls
              currentPage={members.page}
              totalPages={members.totalPages}
              onPageChange={members.setPage}
              pageSize={members.pageSize}
              onPageSizeChange={members.setPageSize}
            />
          </div>
        )}

        {/* Settlement Dialog — picker when multiple counterparties, full QR
            modal otherwise. The QR modal renders BOTH a confirm-full and
            partial-paid action because isCreditor / isDebtor are wired here. */}
        <Dialog open={settleModalOpen} onOpenChange={setSettleModalOpen}>
          <DialogContent className="sm:max-w-lg rounded-xl p-0 overflow-hidden border-border">
            {selectedDebtPair ? (
              <SettlementQrModal
                tenantId={tenantId}
                toMemberId={selectedDebtPair.to_member_id}
                toMemberName={selectedDebtPair.to_member_name}
                totalAmount={selectedDebtPair.total_amount}
                transferCount={selectedDebtPair.transfer_count}
                // Debtor view when opening from a member row — current user is
                // paying. Admin/owner get both flags so they can confirm on
                // behalf of anyone.
                isCreditor={isAdmin}
                isDebtor={
                  currentMember?.id === targetMemberId ||
                  currentMember?.id === selectedDebtPair.from_member_id ||
                  isAdmin
                }
                fromMemberId={
                  selectedDebtPair.from_member_id ?? targetMemberId ?? undefined
                }
                onClose={() => {
                  setSelectedDebtPair(null);
                  setSettleModalOpen(false);
                }}
                onSuccess={() => {
                  members.refresh();
                  setSelectedDebtPair(null);
                  setSettleModalOpen(false);
                }}
              />
            ) : (
              <div className="p-6 space-y-4">
                <DialogHeader>
                  <DialogTitle className="text-lg font-semibold">
                    {t("members.settle.choosePair")}
                  </DialogTitle>
                </DialogHeader>

                {debtPairsLoading ? (
                  <div className="flex flex-col items-center justify-center py-10 space-y-3">
                    <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                    <p className="text-sm text-muted-foreground">
                      {t("common.loading")}
                    </p>
                  </div>
                ) : debtPairs.length === 0 ? (
                  <div className="text-center py-6">
                    <p className="text-sm text-muted-foreground">
                      {t("members.noDebts") || "No pending debts to settle."}
                    </p>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {debtPairs.map((pair) => (
                      <div
                        key={pair.to_member_id}
                        className="flex items-center justify-between p-3 rounded-lg border border-border hover:bg-muted/40 transition-colors"
                      >
                        <div className="space-y-0.5 min-w-0">
                          <p className="font-medium truncate">
                            {pair.to_member_name}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {pair.transfer_count}{" "}
                            {pair.transfer_count === 1
                              ? t("settlement.tab.from") || "transfer"
                              : t("debts.settleAll.transfers") || "transfers"}
                          </p>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <div className="text-right">
                            <p className="font-semibold text-destructive tabular-nums">
                              {formatVnd(pair.remaining_amount)}
                            </p>
                            {pair.paid_amount > 0 && (
                              <p className="text-xs text-muted-foreground">
                                {t("settlement.qr.alreadyPaid", {
                                  amount: formatVnd(pair.paid_amount),
                                })}
                              </p>
                            )}
                          </div>
                          <Button
                            className="h-9 rounded-lg"
                            onClick={() => setSelectedDebtPair(pair)}
                          >
                            {t("debts.settleAll.settleBtn") || "Settle"}
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </DialogContent>
        </Dialog>

        {/* Phase 08: DebtListPanel removed. The detail page Settle tab now owns
            the per-counterparty debt breakdown so we no longer pop a side-panel
            from the list. */}

        <ArchiveSidePanel
          tenantId={tenantId}
          open={archiveOpen}
          onOpenChange={setArchiveOpen}
          onRestored={() => members.refresh()}
        />

        <MemberDetailSidePanel
          tenantId={tenantId}
          memberId={detailMemberId}
          open={detailMemberId !== null}
          onClose={() => setDetailMemberId(null)}
          onEdit={(id) => {
            setEditingId(id);
            setDetailMemberId(null);
          }}
          onDelete={handleDelete}
        />

        <SidePanel
          open={editingId !== null}
          onClose={() => setEditingId(null)}
          ariaLabel={t("members.edit.title")}
          className="overflow-hidden"
        >
          {editingId && (
            <MemberEditForm
              tenantId={tenantId}
              memberId={editingId}
              onSaved={() => {
                members.refresh();
                setEditingId(null);
              }}
              onClose={() => setEditingId(null)}
              actorRole={currentMember?.role ?? null}
            />
          )}
        </SidePanel>

        <SidePanel
          open={creating}
          onClose={() => setCreating(false)}
          ariaLabel={t("members.new.title")}
          className="overflow-hidden"
        >
          <CreateMemberForm
            tenantId={tenantId}
            onCreated={() => {
              members.refresh();
              setCreating(false);
            }}
            onClose={() => setCreating(false)}
            actorRole={currentMember?.role ?? null}
          />
        </SidePanel>

        <MergeMemberDialog
          tenantId={tenantId}
          source={mergeSource}
          members={mergeCandidates.length ? mergeCandidates : members.items}
          open={mergeSourceId !== null}
          onOpenChange={(open) => {
            if (!open) setMergeSourceId(null);
          }}
          onMerged={() => {
            members.refresh();
            setMergeCandidates([]);
          }}
        />
      </div>
    </MemberPinDialogProvider>
  );
}
