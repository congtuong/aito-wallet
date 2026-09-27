"use client";

import { use, useEffect, useRef, useState, useCallback, useMemo } from "react";
import Link from "next/link";
import gsap from "gsap";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Loader2,
  Share2,
  Plus,
  Search,
  Users as UsersIcon,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PaginationControls } from "@/components/ui/pagination-controls";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { TabTransition } from "@/components/motion/TabTransition";
import { SlideOver } from "@/components/motion/SlideOver";
import { MembersListView } from "@/components/members/MembersListView";
import { MembersBalancesView } from "@/components/members/MembersBalancesView";
import { MemberEditForm } from "@/components/members/MemberEditForm";
import { DebtListPanel } from "@/components/members/DebtListPanel";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { memberApi, settlementApi, formatVnd } from "@/lib/api";
import type { MemberResponse, DebtPair } from "@/lib/types";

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
  const { user } = useAuth();

  const [view, setView] = useState<View>("list");
  const [searchQuery, setSearchQuery] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [debtPanelOpen, setDebtPanelOpen] = useState(false);
  const [debtPanelMemberId, setDebtPanelMemberId] = useState<string | null>(
    null,
  );
  const [debtPanelMemberName, setDebtPanelMemberName] = useState<
    string | undefined
  >(undefined);
  const [settleModalOpen, setSettleModalOpen] = useState(false);
  const [targetMemberId, setTargetMemberId] = useState<string | null>(null);
  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [debtPairsLoading, setDebtPairsLoading] = useState(false);
  const [selectedDebtPair, setSelectedDebtPair] = useState<DebtPair | null>(
    null,
  );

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
  }, [searchParams, router]);

  const members = usePaginatedData<MemberResponse>({
    fetcher: useCallback(
      (page, pageSize) => memberApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const currentMember = useMemo(
    () => findCurrentTenantMember(members.items, user?.id),
    [members.items, user?.id],
  );

  const filteredMembers = members.items.filter(
    (m) =>
      m.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.phone?.includes(searchQuery),
  );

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

  const openDebtPanel = (memberId: string, memberName: string) => {
    setDebtPanelMemberId(memberId);
    setDebtPanelMemberName(memberName);
    setDebtPanelOpen(true);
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

  const handleResetPin = async (memberId: string, name: string) => {
    if (!confirm(t("members.pin.resetConfirm", { name }))) return;
    await memberApi.update(tenantId, memberId, { pin: null });
    toast.success(t("members.pin.resetSuccess"));
    members.refresh();
  };

  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);
  useEffect(() => {
    if (members.loading || hasAnimated.current) return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.from(".animate-header", {
        y: -20,
        opacity: 0,
        duration: 0.6,
        ease: "power3.out",
      });
      gsap.from(".animate-section", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.15,
        ease: "power3.out",
        stagger: 0.08,
      });
    }, containerRef);
    return () => ctx.revert();
  }, [members.loading]);

  const direction = view === "balances" ? "forward" : "back";
  const isAdmin =
    currentMember?.role === "admin" || currentMember?.role === "owner";

  return (
    <div ref={containerRef} className="space-y-6 pb-20">
      {/* Header — same compact shape as finance/dashboard: title left, action
          group right. View toggle lives in the same row so switching contexts
          never requires leaving the header. */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-card p-5 md:p-6 rounded-xl border border-border">
        <div className="space-y-0.5 min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-3">
            <UsersIcon className="h-5 w-5 text-primary" />
            {t("members.title")}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t("members.subtitle")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
          <div className="flex gap-1 rounded-lg border border-border bg-muted/30 p-1">
            <button
              type="button"
              onClick={() => setView("list")}
              className={`px-3 h-7 rounded-md text-xs font-medium transition-colors ${
                view === "list"
                  ? "bg-background shadow-sm text-foreground"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {t("members.view.list")}
            </button>
            <button
              type="button"
              onClick={() => setView("balances")}
              className={`px-3 h-7 rounded-md text-xs font-medium transition-colors ${
                view === "balances"
                  ? "bg-background shadow-sm text-foreground"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {t("members.view.balances")}
            </button>
          </div>

          <Button
            variant="outline"
            className="h-9 rounded-lg"
            onClick={() => {
              const url = `${window.location.origin}/t/${tenantId}/share`;
              navigator.clipboard.writeText(url);
              toast.success(t("members.shareCopied"));
            }}
          >
            <Share2 className="mr-2 h-4 w-4" />
            {t("members.shareLink")}
          </Button>

          <Link href={`/t/${tenantId}/members/new`}>
            <Button className="h-9 rounded-lg">
              <Plus className="mr-2 h-4 w-4" />
              {t("members.addMember")}
            </Button>
          </Link>
        </div>
      </div>

      {/* Search — list view only, sits in its own compact row. */}
      {view === "list" && (
        <div className="animate-section relative w-full md:w-80">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder={t("members.searchPlaceholder")}
            className="pl-9 h-9 rounded-lg border-border bg-card"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      )}

      {/* View switcher */}
      <div className="animate-section">
        <TabTransition tabKey={view} direction={direction}>
          {view === "list" ? (
            <MembersListView
              members={filteredMembers}
              loading={members.loading}
              onMemberClick={openDebtPanel}
              onEdit={setEditingId}
              onSettle={openSettleModal}
              onResetPin={handleResetPin}
              onDelete={handleDelete}
            />
          ) : (
            <MembersBalancesView
              members={filteredMembers}
              onSettlePair={(fromId) => openSettleModal(fromId)}
            />
          )}
        </TabTransition>
      </div>

      {view === "list" && (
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

      <DebtListPanel
        tenantId={tenantId}
        memberId={debtPanelMemberId}
        memberName={debtPanelMemberName}
        open={debtPanelOpen}
        onOpenChange={(o) => {
          setDebtPanelOpen(o);
          if (!o) members.refresh();
        }}
      />

      <SlideOver
        open={editingId !== null}
        onClose={() => setEditingId(null)}
        side="right"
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
          />
        )}
      </SlideOver>
    </div>
  );
}
