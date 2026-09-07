"use client";

import { use, useEffect, useRef, useState, useCallback } from "react";
import gsap from "gsap";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { memberApi, settlementApi, formatVnd } from "@/lib/api";
import type { MemberResponse, DebtPair } from "@/lib/types";
import { BalanceBadge } from "@/components/BalanceBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import {
  Plus,
  Pencil,
  Trash2,
  Loader2,
  Lock as LockIcon,
  Share2,
  Users as UsersIcon,
  Search,
  QrCode,
} from "lucide-react";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { DebtListPanel } from "@/components/members/DebtListPanel";

export default function MembersPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const router = useRouter();
  const { tenantId } = use(params);
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  const [searchQuery, setSearchQuery] = useState("");

  const members = usePaginatedData<MemberResponse>({
    fetcher: useCallback(
      (page, pageSize) => memberApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const filteredMembers = members.items.filter(
    (m) =>
      m.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.phone?.includes(searchQuery),
  );

  // Settlement modal state
  const [settleModalOpen, setSettleModalOpen] = useState(false);
  const [targetMemberId, setTargetMemberId] = useState<string | null>(null);
  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [debtPairsLoading, setDebtPairsLoading] = useState(false);
  const [selectedDebtPair, setSelectedDebtPair] = useState<DebtPair | null>(
    null,
  );

  // Per-user debt panel state (clicking a row opens a side drawer)
  const [debtPanelOpen, setDebtPanelOpen] = useState(false);
  const [debtPanelMemberId, setDebtPanelMemberId] = useState<string | null>(
    null,
  );
  const [debtPanelMemberName, setDebtPanelMemberName] = useState<
    string | undefined
  >(undefined);

  const openDebtPanel = (memberId: string, memberName: string) => {
    setDebtPanelMemberId(memberId);
    setDebtPanelMemberName(memberName);
    setDebtPanelOpen(true);
  };

  const fetchDebtPairs = async (memberId: string) => {
    setDebtPairsLoading(true);
    try {
      const pairs = await settlementApi.debtPairs(tenantId, memberId);
      setDebtPairs(pairs);
      if (pairs.length === 1) {
        setSelectedDebtPair(pairs[0]);
      }
    } catch (error) {
      console.error(error);
      toast.error(t("members.settleFetchFailed") || "Failed to fetch debts");
    } finally {
      setDebtPairsLoading(false);
    }
  };

  const openSettleModal = (memberId: string) => {
    setTargetMemberId(memberId);
    setSelectedDebtPair(null);
    setDebtPairs([]);
    setSettleModalOpen(true);
    fetchDebtPairs(memberId);
  };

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
      gsap.from(".animate-table", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.2,
        ease: "power3.out",
      });
    }, containerRef);
    return () => ctx.revert();
  }, [members.loading]);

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

  if (members.loading && members.items.length === 0) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div ref={containerRef} className="space-y-6 pb-20">
      {/* Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-card p-5 md:p-6 rounded-xl border border-border">
        <div className="space-y-0.5">
          <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-3">
            <UsersIcon className="h-5 w-5 text-primary" />
            {t("members.title")}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t("members.subtitle")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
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

      {/* Search and Filters */}
      <div className="animate-table flex flex-col md:flex-row gap-3 items-center justify-between">
        <div className="relative w-full md:w-80">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder={t("members.searchPlaceholder")}
            className="pl-9 h-9 rounded-lg border-border bg-card"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </div>

      {/* Members List Section */}
      <Card className="animate-table rounded-xl border border-border overflow-hidden bg-card">
        <CardContent className="p-0">
          {/* Desktop Table View */}
          <div className="hidden md:block max-h-[60vh] overflow-y-auto custom-scrollbar">
            <div key={members.page} className="overflow-x-auto animate-page-in">
              <Table>
                <TableHeader className="bg-muted sticky top-0 z-10">
                  <TableRow className="border-none">
                    <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                      {t("members.table.name")}
                    </TableHead>
                    <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                      {t("members.table.phone")}
                    </TableHead>
                    <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                      {t("members.table.role")}
                    </TableHead>
                    <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground text-right">
                      {t("members.table.balance")}
                    </TableHead>
                    <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground text-right">
                      {t("members.table.actions")}
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredMembers.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="h-48 text-center">
                        <div className="flex flex-col items-center gap-3">
                          <UsersIcon className="h-8 w-8 text-muted-foreground/40" />
                          <p className="text-sm text-muted-foreground">
                            {t("members.empty.search")}
                          </p>
                        </div>
                      </TableCell>
                    </TableRow>
                  ) : (
                    filteredMembers.map((member) => (
                      <TableRow
                        key={member.id}
                        className="hover:bg-muted/40 transition-colors border-border/40 cursor-pointer"
                        onClick={(e) => {
                          if ((e.target as HTMLElement).closest("button"))
                            return;
                          openDebtPanel(member.id, member.name);
                        }}
                      >
                        <TableCell className="px-6 py-3 font-medium">
                          {member.name}
                        </TableCell>
                        <TableCell className="px-6 py-3 text-muted-foreground">
                          {member.phone || "-"}
                        </TableCell>
                        <TableCell className="px-6 py-3">
                          <Badge
                            variant="outline"
                            className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground"
                          >
                            {member.role}
                          </Badge>
                        </TableCell>
                        <TableCell className="px-6 py-3 text-right">
                          <BalanceBadge
                            balance={member.balance}
                            remainingDebt={member.remaining_debt}
                            credit={member.credit}
                          />
                        </TableCell>
                        <TableCell className="px-6 py-3 text-right">
                          <div className="flex justify-end gap-1">
                            {member.remaining_debt > 0 && (
                              <Button
                                variant="ghost"
                                size="icon"
                                className="rounded-md hover:bg-muted h-8 w-8"
                                title={t("members.settleDebts")}
                                onClick={() => openSettleModal(member.id)}
                              >
                                <QrCode className="h-4 w-4" />
                              </Button>
                            )}
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-md hover:bg-muted h-8 w-8"
                              title={t("members.pin.resetTitle")}
                              onClick={async () => {
                                if (
                                  confirm(
                                    t("members.pin.resetConfirm", {
                                      name: member.name,
                                    }),
                                  )
                                ) {
                                  await memberApi.update(tenantId, member.id, {
                                    pin: null,
                                  });
                                  toast.success(t("members.pin.resetSuccess"));
                                  members.refresh();
                                }
                              }}
                            >
                              <LockIcon className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-md hover:bg-muted h-8 w-8"
                              onClick={() =>
                                router.push(
                                  `/t/${tenantId}/members/${member.id}/edit`,
                                )
                              }
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-md hover:bg-muted h-8 w-8 hover:text-destructive"
                              onClick={() => handleDelete(member.id)}
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </div>
          </div>

          {/* Mobile Card View */}
          <div className="md:hidden divide-y divide-border max-h-[60vh] overflow-y-auto custom-scrollbar p-3 space-y-3">
            {filteredMembers.length === 0 ? (
              <div className="flex flex-col items-center gap-3 py-10">
                <UsersIcon className="h-8 w-8 text-muted-foreground/40" />
                <p className="text-sm text-muted-foreground text-center">
                  {t("members.empty.search")}
                </p>
              </div>
            ) : (
              filteredMembers.map((member) => (
                <div
                  key={member.id}
                  className="bg-card rounded-lg p-3 space-y-3 animate-page-in border border-border cursor-pointer hover:border-primary/40 transition-colors"
                  onClick={(e) => {
                    if ((e.target as HTMLElement).closest("button")) return;
                    openDebtPanel(member.id, member.name);
                  }}
                >
                  <div className="flex justify-between items-start">
                    <div className="min-w-0">
                      <h3 className="font-medium truncate">{member.name}</h3>
                      <p className="text-xs text-muted-foreground">
                        {member.phone || t("members.noPhone")}
                      </p>
                    </div>
                    <BalanceBadge
                      balance={member.balance}
                      remainingDebt={member.remaining_debt}
                      credit={member.credit}
                    />
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-border">
                    <Badge
                      variant="outline"
                      className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground text-xs"
                    >
                      {member.role}
                    </Badge>

                    <div className="flex gap-1">
                      {member.remaining_debt > 0 && (
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8 rounded-md hover:bg-muted"
                          onClick={() => openSettleModal(member.id)}
                        >
                          <QrCode className="h-4 w-4" />
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 rounded-md hover:bg-muted"
                        onClick={async () => {
                          if (
                            confirm(
                              t("members.pin.resetConfirm", {
                                name: member.name,
                              }),
                            )
                          ) {
                            await memberApi.update(tenantId, member.id, {
                              pin: null,
                            });
                            toast.success(t("members.pin.resetSuccess"));
                            members.refresh();
                          }
                        }}
                      >
                        <LockIcon className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 rounded-md hover:bg-muted"
                        onClick={() =>
                          router.push(
                            `/t/${tenantId}/members/${member.id}/edit`,
                          )
                        }
                      >
                        <Pencil className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 rounded-md hover:bg-muted hover:text-destructive"
                        onClick={() => handleDelete(member.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </CardContent>
      </Card>

      <PaginationControls
        currentPage={members.page}
        totalPages={members.totalPages}
        onPageChange={members.setPage}
        pageSize={members.pageSize}
        onPageSizeChange={members.setPageSize}
      />

      {/* Settlement Dialog */}
      <Dialog open={settleModalOpen} onOpenChange={setSettleModalOpen}>
        <DialogContent className="sm:max-w-lg rounded-xl p-0 overflow-hidden border-border">
          {selectedDebtPair ? (
            <SettlementQrModal
              tenantId={tenantId}
              toMemberId={selectedDebtPair.to_member_id}
              toMemberName={selectedDebtPair.to_member_name}
              totalAmount={selectedDebtPair.total_amount}
              transferCount={selectedDebtPair.transfer_count}
              isCreditor={false}
              fromMemberId={targetMemberId ?? undefined}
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
                <DialogTitle className="text-xl font-semibold flex items-center gap-2">
                  <QrCode className="h-5 w-5 text-emerald-600" />
                  {t("members.settleDebts")}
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
                      <div className="space-y-0.5">
                        <p className="font-medium">{pair.to_member_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {pair.transfer_count}{" "}
                          {pair.transfer_count === 1
                            ? t("settlement.tab.from") || "transfer"
                            : t("debts.settleAll.transfers") || "transfers"}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <p className="font-semibold text-destructive">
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
                          <QrCode className="mr-2 h-4 w-4" />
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
          if (!o) {
            members.refresh();
          }
        }}
      />
    </div>
  );
}
