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
  ArrowRight,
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
    <div ref={containerRef} className="space-y-8 pb-20">
      {/* Premium Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="space-y-1">
          <h1 className="text-4xl font-heading font-black tracking-tight text-foreground flex items-center gap-3">
            <UsersIcon className="h-8 w-8 text-primary" />
            {t("members.title")}
          </h1>
          <p className="text-muted-foreground font-medium">
            {t("members.subtitle")}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          <Button
            variant="outline"
            className="h-14 px-6 rounded-2xl border-primary/10 font-bold bg-card hover:bg-muted text-indigo-600"
            onClick={() => {
              const url = `${window.location.origin}/t/${tenantId}/share`;
              navigator.clipboard.writeText(url);
              toast.success(t("members.shareCopied"));
            }}
          >
            <Share2 className="mr-2 h-5 w-5" />
            {t("members.shareLink")}
          </Button>

          <Link
            href={`/t/${tenantId}/members/new`}
            className="flex-1 md:flex-none"
          >
            <Button className="h-14 px-6 rounded-2xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/20 hover:scale-105 transition-transform w-full">
              <Plus className="mr-2 h-5 w-5" />
              {t("members.addMember")}
            </Button>
          </Link>
        </div>
      </div>

      {/* Search and Filters */}
      <div className="animate-table flex flex-col md:flex-row gap-4 items-center justify-between">
        <div className="relative w-full md:w-96">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder={t("members.searchPlaceholder")}
            className="pl-12 h-12 rounded-xl border-primary/5 bg-card shadow-sm"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-2 text-xs font-black uppercase tracking-widest text-muted-foreground">
          <span className="bg-primary/10 text-primary px-3 py-1 rounded-full">
            {t("members.total", { count: members.items.length })}
          </span>
          <span className="bg-emerald-500/10 text-emerald-600 px-3 py-1 rounded-full">
            {t("members.positive", {
              count: members.items.filter((m) => m.balance >= 0).length,
            })}
          </span>
          <span className="bg-destructive/10 text-destructive px-3 py-1 rounded-full">
            {t("members.inDebt", {
              count: members.items.filter((m) => m.remaining_debt > 0).length,
            })}
          </span>
        </div>
      </div>

      {/* Members List Section */}
      <Card className="animate-table rounded-[2.5rem] border-primary/5 shadow-sm overflow-hidden bg-card">
        <CardContent className="p-0">
          {/* Desktop Table View */}
          <div className="hidden md:block max-h-[60vh] overflow-y-auto custom-scrollbar">
            <div key={members.page} className="overflow-x-auto animate-page-in">
              <Table>
                <TableHeader className="bg-muted sticky top-0 z-10 shadow-sm">
                  <TableRow className="border-none">
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground">
                      {t("members.table.name")}
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground">
                      {t("members.table.phone")}
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground">
                      {t("members.table.role")}
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground text-right">
                      {t("members.table.balance")}
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground text-right">
                      {t("members.table.actions")}
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredMembers.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="h-64 text-center">
                        <div className="flex flex-col items-center gap-4">
                          <UsersIcon className="h-12 w-12 text-muted-foreground/20" />
                          <p className="text-muted-foreground font-medium italic">
                            {t("members.empty.search")}
                          </p>
                        </div>
                      </TableCell>
                    </TableRow>
                  ) : (
                    filteredMembers.map((member) => (
                      <TableRow
                        key={member.id}
                        className="group hover:bg-muted/50 transition-colors border-border/40"
                      >
                        <TableCell className="px-8 py-4 font-bold text-base">
                          {member.name}
                        </TableCell>
                        <TableCell className="px-8 py-4 font-medium text-muted-foreground">
                          {member.phone || "-"}
                        </TableCell>
                        <TableCell className="px-8 py-4">
                          <Badge
                            variant="outline"
                            className="capitalize rounded-lg px-3 py-1 border-primary/10 bg-primary/5 text-primary font-bold"
                          >
                            {member.role}
                          </Badge>
                        </TableCell>
                        <TableCell className="px-8 py-4 text-right">
                          <BalanceBadge
                            balance={member.balance}
                            remainingDebt={member.remaining_debt}
                            credit={member.credit}
                          />
                        </TableCell>
                        <TableCell className="px-8 py-4 text-right">
                          <div className="flex justify-end gap-1">
                            {member.remaining_debt > 0 && (
                              <Button
                                variant="ghost"
                                size="icon"
                                className="rounded-xl hover:bg-emerald-500/10 hover:text-emerald-600 transition-colors"
                                title={t("members.settleDebts")}
                                onClick={() => openSettleModal(member.id)}
                              >
                                <QrCode className="h-4 w-4" />
                              </Button>
                            )}
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-xl hover:bg-amber-500/10 hover:text-amber-600 transition-colors"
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
                              className="rounded-xl hover:bg-primary/10 hover:text-primary transition-colors"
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
                              className="rounded-xl hover:bg-destructive/10 hover:text-destructive transition-colors"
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
          <div className="md:hidden divide-y divide-border/40 max-h-[60vh] overflow-y-auto custom-scrollbar p-4 space-y-4">
            {filteredMembers.length === 0 ? (
              <div className="flex flex-col items-center gap-4 py-12">
                <UsersIcon className="h-12 w-12 text-muted-foreground/20" />
                <p className="text-muted-foreground font-medium italic text-center">
                  {t("members.empty.search")}
                </p>
              </div>
            ) : (
              filteredMembers.map((member) => (
                <div
                  key={member.id}
                  className="bg-muted/30 rounded-2xl p-5 space-y-4 animate-page-in border border-primary/5 shadow-sm"
                >
                  <div className="flex justify-between items-start">
                    <div className="min-w-0">
                      <h3 className="font-black text-lg truncate">
                        {member.name}
                      </h3>
                      <p className="text-xs font-medium text-muted-foreground">
                        {member.phone || t("members.noPhone")}
                      </p>
                    </div>
                    <BalanceBadge
                      balance={member.balance}
                      remainingDebt={member.remaining_debt}
                      credit={member.credit}
                    />
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-border/40">
                    <Badge
                      variant="outline"
                      className="capitalize rounded-lg px-3 py-1 border-primary/10 bg-primary/5 text-primary font-bold text-[10px]"
                    >
                      {member.role}
                    </Badge>

                    <div className="flex gap-1">
                      {member.remaining_debt > 0 && (
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-9 w-9 rounded-xl hover:bg-emerald-500/10 hover:text-emerald-600 transition-colors"
                          onClick={() => openSettleModal(member.id)}
                        >
                          <QrCode className="h-4 w-4" />
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-9 w-9 rounded-xl hover:bg-amber-500/10 hover:text-amber-600 transition-colors"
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
                        className="h-9 w-9 rounded-xl hover:bg-primary/10 hover:text-primary transition-colors"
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
                        className="h-9 w-9 rounded-xl hover:bg-destructive/10 hover:text-destructive transition-colors"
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
        <DialogContent className="sm:max-w-lg rounded-[2.5rem] p-0 overflow-hidden border-primary/5">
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
            <div className="p-8 space-y-6">
              <DialogHeader>
                <DialogTitle className="text-2xl font-black tracking-tight flex items-center gap-3">
                  <QrCode className="h-7 w-7 text-emerald-600" />
                  {t("members.settleDebts")}
                </DialogTitle>
              </DialogHeader>

              {debtPairsLoading ? (
                <div className="flex flex-col items-center justify-center py-12 space-y-4">
                  <Loader2 className="h-10 w-10 animate-spin text-primary opacity-20" />
                  <p className="text-sm font-medium text-muted-foreground animate-pulse">
                    Loading...
                  </p>
                </div>
              ) : debtPairs.length === 0 ? (
                <div className="text-center py-8">
                  <p className="text-muted-foreground font-medium">
                    {t("members.noDebts") || "No pending debts to settle."}
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {debtPairs.map((pair) => (
                    <div
                      key={pair.to_member_id}
                      className="flex items-center justify-between p-4 rounded-2xl bg-muted/50 border border-primary/5 hover:bg-muted transition-colors"
                    >
                      <div className="space-y-1">
                        <p className="font-bold text-foreground">
                          {pair.to_member_name}
                        </p>
                        <p className="text-xs text-muted-foreground font-medium">
                          {pair.transfer_count}{" "}
                          {pair.transfer_count === 1
                            ? t("settlement.tab.from") || "transfer"
                            : t("debts.settleAll.transfers") || "transfers"}
                        </p>
                      </div>
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <p className="text-lg font-black text-destructive">
                            {formatVnd(pair.remaining_amount)}
                          </p>
                          {pair.paid_amount > 0 && (
                            <p className="text-[10px] text-muted-foreground font-medium">
                              {t("settlement.qr.alreadyPaid", {
                                amount: formatVnd(pair.paid_amount),
                              })}
                            </p>
                          )}
                        </div>
                        <Button
                          className="h-10 px-4 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/20 hover:scale-105 transition-transform"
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
    </div>
  );
}
