"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import gsap from "gsap";
import { toast } from "sonner";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
} from "@/components/ui/sheet";
import {
  cashOutApi,
  noteApi,
  memberApi,
  transferApi,
  paymentApi,
  formatVnd,
} from "@/lib/api";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { CashOutForm } from "@/components/CashOutForm";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { E } from "@/lib/motion/tokens";
import {
  getCashOutMemberShares,
  getLineItemParticipantIds,
} from "@/lib/cash-out-helpers";
import type {
  CashOutLineItemResponse,
  CashOutResponse,
  MemberResponse,
  NoteResponse,
  TransferResponse,
} from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useLocale } from "@/lib/locale-context";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Loader2,
  Send,
  Link as LinkIcon,
  X,
  CheckCircle,
  XCircle,
  Pencil,
  Trash2,
  Users,
} from "lucide-react";

interface CashOutDetailPanelProps {
  tenantId: string;
  cashOutId: string | null;
  onClose: () => void;
  onChanged?: () => void;
}

export function CashOutDetailPanel({
  tenantId,
  cashOutId,
  onClose,
  onChanged,
}: CashOutDetailPanelProps) {
  const { user } = useAuth();
  const { t } = useLocale();
  const [cashOut, setCashOut] = useState<CashOutResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [notes, setNotes] = useState<NoteResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isActionLoading, setIsActionLoading] = useState(false);
  const [newNoteContent, setNewNoteContent] = useState("");
  const [newNoteAttachmentUrl, setNewNoteAttachmentUrl] = useState("");
  const [isSubmittingNote, setIsSubmittingNote] = useState(false);
  const [isTransferDialogOpen, setIsTransferDialogOpen] = useState(false);
  const [newOwnerId, setNewOwnerId] = useState("");
  const [isTransferring, setIsTransferring] = useState(false);
  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);
  const [isEditing, setIsEditing] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const currentTenantMember = findCurrentTenantMember(members, user?.id);
  const open = cashOutId != null;

  useEffect(() => {
    if (!open || !cashOutId) {
      return;
    }
    setIsLoading(true);
    Promise.all([
      cashOutApi.get(tenantId, cashOutId),
      memberApi.list(tenantId),
      transferApi.list(tenantId),
      noteApi.list(tenantId, cashOutId),
    ])
      .then(([cashOutData, membersRes, transfersRes, notesRes]) => {
        setCashOut(cashOutData);
        setMembers(membersRes.items);
        setTransfers(transfersRes.items);
        setNotes(notesRes.items);
      })
      .catch(console.error)
      .finally(() => setIsLoading(false));
  }, [tenantId, cashOutId, open]);

  useEffect(() => {
    if (!isLoading && cashOut && containerRef.current) {
      const ctx = gsap.context(() => {
        gsap.from(".animate-header", {
          y: -20,
          opacity: 0,
          duration: 0.6,
          ease: E.expo,
        });
        gsap.from(".animate-stats", {
          y: 20,
          opacity: 0,
          duration: 0.6,
          delay: 0.15,
          ease: E.expo,
        });
        gsap.from(".animate-content-left", {
          y: 20,
          opacity: 0,
          duration: 0.6,
          delay: 0.3,
          ease: E.expo,
        });
        gsap.from(".animate-content-right", {
          y: 20,
          opacity: 0,
          duration: 0.6,
          delay: 0.3,
          ease: E.expo,
        });
      }, containerRef);
      return () => ctx.revert();
    }
  }, [isLoading, cashOut, open]);

  const getMemberName = (memberId: string) => {
    const member = members.find((m) => m.id === memberId);
    return member?.name || t("cashOut.detail.unknown");
  };

  const getStatusVariant = (status: string) => {
    switch (status) {
      case "open":
        return "default";
      case "closed":
        return "secondary";
      case "cancelled":
        return "outline";
      default:
        return "outline";
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "open":
        return "bg-blue-500/10 text-blue-500 border-blue-500/20";
      case "closed":
        return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
      case "cancelled":
        return "bg-muted text-muted-foreground border-border";
      default:
        return "";
    }
  };

  const getTransferStatusColor = (status: string) => {
    switch (status) {
      case "pending":
        return "bg-amber-500/10 text-amber-600 border-amber-500/20";
      case "progressing":
        return "bg-blue-500/10 text-blue-600 border-blue-600/20";
      case "partially_paid":
        return "bg-purple-500/10 text-purple-600 border-purple-500/20";
      case "completed":
        return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
      case "rejected":
        return "bg-destructive/10 text-destructive border-destructive/20";
      default:
        return "bg-slate-500/10 text-slate-500 border-slate-500/20";
    }
  };

  const refreshAll = () => {
    if (!cashOutId) return;
    Promise.all([
      cashOutApi.get(tenantId, cashOutId),
      transferApi.list(tenantId),
      noteApi.list(tenantId, cashOutId),
    ])
      .then(([cashOutData, transfersRes, notesRes]) => {
        setCashOut(cashOutData);
        setTransfers(transfersRes.items);
        setNotes(notesRes.items);
      })
      .catch(console.error);
    onChanged?.();
  };

  const handleClose = async () => {
    if (!cashOut || cashOut.status !== "open" || !currentTenantMember) return;

    setIsActionLoading(true);
    try {
      const updated = await cashOutApi.close(tenantId, cashOut.id);
      setCashOut(updated);
      toast.success(t("cashOut.detail.toast.closeSuccess"));
      onChanged?.();
    } catch (error) {
      toast.error(t("cashOut.detail.toast.closeFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleCancel = async () => {
    if (!cashOut || cashOut.status !== "closed" || !currentTenantMember) return;

    setIsActionLoading(true);
    try {
      const updated = await cashOutApi.cancel(tenantId, cashOut.id);
      setCashOut(updated);
      toast.success(t("cashOut.detail.toast.cancelSuccess"));
      onChanged?.();
    } catch (error) {
      toast.error(t("cashOut.detail.toast.cancelFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!cashOut || cashOut.status !== "open" || !currentTenantMember) return;

    const pendingCount = transfers.filter(
      (tr) => tr.status === "pending" || tr.status === "progressing",
    ).length;
    const confirmMsg =
      pendingCount > 0
        ? t("cashOut.detail.confirmDeleteWithTransfers", {
            count: pendingCount,
          })
        : t("cashOut.detail.confirmDelete");
    if (!confirm(confirmMsg)) return;

    setIsActionLoading(true);
    try {
      await cashOutApi.delete(tenantId, cashOut.id);
      toast.success(t("cashOut.detail.toast.deleteSuccess"));
      onChanged?.();
      onClose();
    } catch (error) {
      const message =
        error instanceof Error && error.message
          ? error.message
          : t("cashOut.detail.toast.deleteFailed");
      toast.error(message);
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleEditSubmit = useCallback(async () => {
    setIsEditing(false);
    onChanged?.();
    // Re-fetch detail data
    if (!cashOutId) return;
    try {
      const [cashOutData, transfersRes, notesRes] = await Promise.all([
        cashOutApi.get(tenantId, cashOutId),
        transferApi.list(tenantId),
        noteApi.list(tenantId, cashOutId),
      ]);
      setCashOut(cashOutData);
      setTransfers(transfersRes.items);
      setNotes(notesRes.items);
    } catch (err) {
      console.error(err);
    }
  }, [tenantId, cashOutId, onChanged]);

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNoteContent.trim() || !currentTenantMember || !cashOut) return;

    setIsSubmittingNote(true);
    try {
      const newNote = await noteApi.create(
        tenantId,
        cashOut.id,
        currentTenantMember.id,
        {
          content: newNoteContent,
          attachment_url: newNoteAttachmentUrl.trim() || undefined,
        },
      );
      setNotes([newNote, ...notes]);
      setNewNoteContent("");
      setNewNoteAttachmentUrl("");
      toast.success(t("cashOut.detail.toast.noteAdded"));
    } catch (error) {
      toast.error(t("cashOut.detail.toast.noteFailed"));
      console.error(error);
    } finally {
      setIsSubmittingNote(false);
    }
  };

  const handleDeleteNote = async (noteId: string) => {
    if (!currentTenantMember || !cashOut) return;

    try {
      await noteApi.delete(tenantId, cashOut.id, noteId, currentTenantMember.id);
      setNotes(notes.filter((n) => n.id !== noteId));
      toast.success(t("cashOut.detail.toast.noteDeleted"));
    } catch (error) {
      toast.error(t("cashOut.detail.toast.noteDeleteFailed"));
      console.error(error);
    }
  };

  const handleTransferOwnership = async () => {
    if (!currentTenantMember || !cashOut || !newOwnerId) return;

    setIsTransferring(true);
    try {
      const updated = await cashOutApi.transferOwnership(tenantId, cashOut.id, {
        new_paid_by: newOwnerId,
      });
      setCashOut(updated);
      setIsTransferDialogOpen(false);
      setNewOwnerId("");
      toast.success(t("cashOut.detail.transfer.toast.success"));
      onChanged?.();
    } catch (error) {
      toast.error(t("cashOut.detail.transfer.toast.failed"));
      console.error(error);
    } finally {
      setIsTransferring(false);
    }
  };

  const handleApproveTransfer = async (transferId: string) => {
    if (!currentTenantMember) return;
    setIsActionLoading(true);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      const res = await transferApi.list(tenantId);
      setTransfers(res.items);
      toast.success(t("cashOut.detail.toast.approveSuccess"));
      onChanged?.();
    } catch (error) {
      toast.error(t("cashOut.detail.toast.approveFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleRejectTransfer = async (transferId: string) => {
    if (!currentTenantMember) return;
    setIsActionLoading(true);
    try {
      await paymentApi.rejectPayment(tenantId, transferId);
      const res = await transferApi.list(tenantId);
      setTransfers(res.items);
      toast.success(t("cashOut.detail.toast.rejectSuccess"));
      onChanged?.();
    } catch (error) {
      toast.error(t("cashOut.detail.toast.rejectFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleSheetOpenChange = (next: boolean) => {
    if (!next) {
      onClose();
    }
  };

  return (
    <Sheet open={open} onOpenChange={handleSheetOpenChange}>
      <SheetContent
        side="right"
        showCloseButton={false}
        className="data-[side=right]:w-full data-[side=right]:sm:max-w-2xl data-[side=right]:md:max-w-3xl data-[side=right]:xl:max-w-[90rem] gap-0 p-0 overflow-y-auto"
      >
        {isLoading || !cashOut ? (
          <div className="flex h-full items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div ref={containerRef} className="w-full space-y-6 p-6">
            <SheetHeader className="p-0">
              <div className="animate-header flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="min-w-0">
                  <SheetTitle className="truncate text-2xl font-semibold tracking-tight text-foreground">
                    {cashOut.title}
                  </SheetTitle>
                  <SheetDescription>
                    {cashOut.category.charAt(0).toUpperCase() +
                      cashOut.category.slice(1)}{" "}
                    • {t("cashOut.detail.createdOn")}{" "}
                    {new Date(cashOut.created_at).toLocaleDateString()}
                  </SheetDescription>
                </div>
                <Badge
                  className={`rounded-md ${getStatusColor(cashOut.status)}`}
                  variant={getStatusVariant(cashOut.status)}
                >
                  {cashOut.status.charAt(0).toUpperCase() +
                    cashOut.status.slice(1)}
                </Badge>
              </div>
            </SheetHeader>

            <div className="space-y-6">
              {/* Summary Stats Card */}
              <Card className="animate-stats border border-border bg-card">
                <CardContent className="p-5">
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div className="space-y-1">
                      <p className="text-xs font-medium text-muted-foreground">
                        {t("cashOut.detail.totalAmount")}
                      </p>
                      <p className="text-xl font-semibold text-primary">
                        {formatVnd(cashOut.total_amount)}
                      </p>
                    </div>
                    <div className="space-y-1">
                      <p className="text-xs font-medium text-muted-foreground">
                        {t("cashOut.detail.paidBy")}
                      </p>
                      <p className="text-sm font-medium text-foreground">
                        {getMemberName(cashOut.paid_by)}
                      </p>
                    </div>
                    <div className="space-y-1">
                      <p className="text-xs font-medium text-muted-foreground">
                        {t("cashOut.detail.category")}
                      </p>
                      <Badge
                        variant="outline"
                        className="font-medium capitalize px-2 py-0 h-5 rounded-md"
                      >
                        {cashOut.category}
                      </Badge>
                    </div>
                    <div className="space-y-1">
                      <p className="text-xs font-medium text-muted-foreground">
                        {t("cashOut.detail.created")}
                      </p>
                      <p className="text-sm font-medium text-foreground">
                        {new Date(cashOut.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  {cashOut.notes && (
                    <div className="mt-4 pt-3 border-t border-border">
                      <p className="text-sm italic text-muted-foreground">
                        {cashOut.notes}
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Line Items */}
              {cashOut.line_items && cashOut.line_items.length > 0 && (
                <Card className="animate-content-left border border-border">
                  <CardHeader className="pb-3">
                    <CardTitle className="text-base font-medium flex items-center gap-2">
                      <LinkIcon className="h-4 w-4 text-primary" />
                      {t("cashOut.detail.invoiceDetails")}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {cashOut.line_items.map(
                      (item: CashOutLineItemResponse) => (
                        <div
                          key={item.id}
                          className="rounded-lg bg-muted/30 p-3 border border-border transition-colors hover:bg-muted/50"
                        >
                          <div className="flex justify-between items-start gap-3">
                            <div className="min-w-0">
                              <p className="font-medium text-sm text-foreground">
                                {item.description}
                              </p>
                              <p className="text-xs text-muted-foreground mt-0.5">
                                {item.quantity} × {formatVnd(item.unit_price)}
                              </p>
                            </div>
                            <p className="font-semibold text-sm text-foreground shrink-0">
                              {formatVnd(item.amount)}
                            </p>
                          </div>
                          <div className="mt-2 pt-2 border-t border-border flex flex-wrap gap-1">
                            <span className="text-xs text-muted-foreground mr-1">
                              {t("cashOut.detail.splitAmong")}
                            </span>
                            {getLineItemParticipantIds(item).map((pid) => (
                              <Badge
                                key={pid}
                                variant="secondary"
                                className="text-[10px] h-4 px-1.5 rounded-sm font-normal"
                              >
                                {getMemberName(pid)}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      ),
                    )}
                  </CardContent>
                </Card>
              )}

              {/* Participants & Settlements */}
              {(() => {
                const memberShares = getCashOutMemberShares(cashOut);
                const settlementTransfers = transfers
                  .filter(
                    (transfer) =>
                      transfer.cash_out_id === cashOut.id &&
                      transfer.status !== "cancelled" &&
                      transfer.status !== "rejected",
                  )
                  .sort((left, right) => {
                    if (left.status === right.status) {
                      return (
                        new Date(left.created_at).getTime() -
                        new Date(right.created_at).getTime()
                      );
                    }
                    return left.status === "pending" ? -1 : 1;
                  });
                const canPayThisTransfer = (transfer: TransferResponse) =>
                  currentTenantMember?.id === transfer.from_member_id &&
                  (transfer.status === "pending" ||
                    transfer.status === "partially_paid");
                return (
                  <div className="animate-content-left grid md:grid-cols-2 gap-4">
                    <Card className="border border-border h-full">
                      <CardHeader className="pb-3">
                        <CardTitle className="text-base font-medium flex items-center gap-2">
                          <Users className="h-4 w-4 text-primary" />
                          {t("cashOut.detail.participants")}
                        </CardTitle>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-1 max-h-[280px] overflow-y-auto pr-1 custom-scrollbar">
                          {memberShares.map((share) => {
                            const member = members.find(
                              (m) => m.id === share.member_id,
                            );
                            return (
                              <div
                                key={share.member_id}
                                className="flex items-center justify-between p-2 rounded-md hover:bg-muted transition-colors"
                              >
                                <div className="min-w-0">
                                  <p className="font-medium text-sm truncate text-foreground">
                                    {member?.name || t("common.unknown")}
                                  </p>
                                  {member?.phone && (
                                    <p className="text-xs text-muted-foreground">
                                      {member.phone}
                                    </p>
                                  )}
                                </div>
                                <p className="font-semibold text-sm text-foreground shrink-0">
                                  {formatVnd(share.share_amount)}
                                </p>
                              </div>
                            );
                          })}
                        </div>
                      </CardContent>
                    </Card>

                    <Card className="border border-border h-full">
                      <CardHeader className="pb-3">
                        <CardTitle className="text-base font-medium flex items-center gap-2">
                          <Send className="h-4 w-4 text-primary" />
                          {t("cashOut.detail.settlements")}
                        </CardTitle>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-2 max-h-[280px] overflow-y-auto pr-1 custom-scrollbar">
                          {settlementTransfers.length === 0 ? (
                            <div className="flex flex-col items-center justify-center py-8 text-center space-y-2">
                              <Loader2 className="h-6 w-6 text-muted-foreground" />
                              <p className="text-xs text-muted-foreground">
                                {t("cashOut.detail.pendingClosure")}
                              </p>
                            </div>
                          ) : (
                            settlementTransfers.map((transfer) => (
                              <div
                                key={transfer.id}
                                className="rounded-lg border border-border bg-card p-3 hover:bg-muted/30 transition-colors"
                              >
                                <div className="flex items-start justify-between mb-2">
                                  <div className="text-xs">
                                    <span className="font-medium text-primary">
                                      {getMemberName(transfer.from_member_id)}
                                    </span>
                                    <span className="mx-1 text-muted-foreground">
                                      →
                                    </span>
                                    <span className="font-medium text-foreground">
                                      {getMemberName(transfer.to_member_id)}
                                    </span>
                                  </div>
                                  <Badge
                                    variant="outline"
                                    className={`text-[10px] h-4 py-0 rounded-sm ${getTransferStatusColor(transfer.status)}`}
                                  >
                                    {transfer.status}
                                  </Badge>
                                </div>
                                <div className="mt-2 flex items-center justify-between gap-3">
                                  <div>
                                    <span className="font-semibold text-foreground">
                                      {formatVnd(transfer.remaining_amount)}
                                    </span>
                                    {transfer.paid_amount > 0 && (
                                      <p className="mt-0.5 text-xs text-muted-foreground">
                                        {t("settlement.qr.alreadyPaid", {
                                          amount: formatVnd(
                                            transfer.paid_amount,
                                          ),
                                        })}
                                      </p>
                                    )}
                                    {!transfer.paid_amount && (
                                      <p className="mt-0.5 text-xs text-muted-foreground">
                                        {transfer.completed_at
                                          ? `${t("cashOut.detail.completed")} ${new Date(transfer.completed_at).toLocaleString()}`
                                          : t(
                                              "cashOut.detail.awaitingSettlement",
                                            )}
                                      </p>
                                    )}
                                  </div>
                                  {canPayThisTransfer(transfer) ? (
                                    <Button
                                      size="sm"
                                      className="h-8 rounded-md"
                                      onClick={() => {
                                        setSelectedTransferId(transfer.id);
                                        setIsQrModalOpen(true);
                                      }}
                                    >
                                      {t("cashOut.detail.qrCode")}
                                    </Button>
                                  ) : transfer.status === "progressing" &&
                                    currentTenantMember?.id ===
                                      transfer.to_member_id ? (
                                    <div className="flex gap-1">
                                      <Button
                                        size="sm"
                                        className="h-8 rounded-md"
                                        onClick={() =>
                                          handleApproveTransfer(transfer.id)
                                        }
                                        disabled={isActionLoading}
                                      >
                                        {isActionLoading ? (
                                          <Loader2 className="h-3 w-3 animate-spin mr-1" />
                                        ) : null}
                                        {t("cashOut.detail.confirm")}
                                      </Button>
                                      <Button
                                        size="sm"
                                        variant="destructive"
                                        className="h-8 rounded-md"
                                        onClick={() =>
                                          handleRejectTransfer(transfer.id)
                                        }
                                        disabled={isActionLoading}
                                      >
                                        {t("cashOut.detail.reject")}
                                      </Button>
                                    </div>
                                  ) : transfer.status === "progressing" ? (
                                    <Badge
                                      variant="outline"
                                      className="text-primary border-primary/20 rounded-md"
                                    >
                                      {t("cashOut.detail.waitingConfirmation")}
                                    </Badge>
                                  ) : null}
                                </div>
                              </div>
                            ))
                          )}
                        </div>
                      </CardContent>
                    </Card>
                  </div>
                );
              })()}

              {/* Management */}
              {(() => {
                const isOpen = cashOut.status === "open";
                const isClosed = cashOut.status === "closed";
                const canEdit =
                  currentTenantMember &&
                  (cashOut.paid_by === currentTenantMember.id ||
                    currentTenantMember.role === "owner" ||
                    currentTenantMember.role === "admin");
                const canTransferOwnership =
                  currentTenantMember &&
                  (cashOut.paid_by === currentTenantMember.id ||
                    currentTenantMember.role === "owner" ||
                    currentTenantMember.role === "admin");
                return (
                  <Card className="animate-content-right border border-border">
                    <CardHeader className="pb-3">
                      <CardTitle className="text-base font-medium">
                        {t("cashOut.detail.management")}
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-2">
                      {canTransferOwnership && (
                        <Button
                          onClick={() => setIsTransferDialogOpen(true)}
                          variant="outline"
                          className="w-full justify-start rounded-lg h-9"
                        >
                          <Users className="mr-2 h-4 w-4" />
                          {t("cashOut.detail.transferOwnership")}
                        </Button>
                      )}
                      {isOpen ? (
                        <>
                          {canEdit && (
                            <Button
                              onClick={() => setIsEditing(true)}
                              variant="outline"
                              className="w-full justify-start rounded-lg h-9"
                            >
                              <Pencil className="mr-2 h-4 w-4" />
                              {t("cashOut.detail.editDetails")}
                            </Button>
                          )}
                          {canEdit && (
                            <Button
                              onClick={handleClose}
                              disabled={isActionLoading}
                              className="w-full h-9 rounded-lg"
                            >
                              {isActionLoading ? (
                                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              ) : (
                                <CheckCircle className="mr-2 h-4 w-4" />
                              )}
                              {t("cashOut.detail.closeAction")}
                            </Button>
                          )}
                          {canEdit && (
                            <Button
                              onClick={handleDelete}
                              disabled={isActionLoading}
                              variant="destructive"
                              className="w-full h-9 rounded-lg"
                            >
                              {isActionLoading ? (
                                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              ) : (
                                <Trash2 className="mr-2 h-4 w-4" />
                              )}
                              {t("cashOut.detail.deleteAction")}
                            </Button>
                          )}
                        </>
                      ) : isClosed ? (
                        <>
                          {canEdit && (
                            <Button
                              onClick={handleCancel}
                              disabled={isActionLoading}
                              variant="destructive"
                              className="w-full h-9 rounded-lg"
                            >
                              {isActionLoading ? (
                                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              ) : (
                                <XCircle className="mr-2 h-4 w-4" />
                              )}
                              {t("cashOut.detail.cancelAction")}
                            </Button>
                          )}
                        </>
                      ) : (
                        <div className="p-3 rounded-md bg-muted text-center italic text-xs text-muted-foreground">
                          {t("cashOut.detail.statusInfo", {
                            status: cashOut.status,
                          })}
                        </div>
                      )}
                    </CardContent>
                  </Card>
                );
              })()}

              {/* Notes */}
              <Card className="animate-content-right border border-border flex flex-col max-h-[600px]">
                <CardHeader className="pb-3">
                  <CardTitle className="text-base font-medium flex items-center justify-between">
                    {t("cashOut.detail.notes")}
                    <Badge variant="secondary" className="text-[10px] rounded-md">
                      {notes.length}
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 flex-1 overflow-hidden flex flex-col">
                  <form onSubmit={handleAddNote} className="space-y-2">
                    <Input
                      placeholder={t("cashOut.detail.notePlaceholder")}
                      value={newNoteContent}
                      onChange={(e) => setNewNoteContent(e.target.value)}
                      disabled={isSubmittingNote || !currentTenantMember}
                      className="rounded-lg h-9"
                    />
                    <div className="flex gap-2">
                      <Input
                        placeholder={t("cashOut.detail.attachmentPlaceholder")}
                        value={newNoteAttachmentUrl}
                        onChange={(e) =>
                          setNewNoteAttachmentUrl(e.target.value)
                        }
                        disabled={isSubmittingNote || !currentTenantMember}
                        className="rounded-lg h-9 text-xs"
                      />
                      <Button
                        type="submit"
                        size="icon"
                        disabled={
                          isSubmittingNote ||
                          !newNoteContent.trim() ||
                          !currentTenantMember
                        }
                        className="shrink-0 h-9 w-9 rounded-lg"
                      >
                        <Send className="h-4 w-4" />
                      </Button>
                    </div>
                  </form>

                  <div className="space-y-3 overflow-y-auto pr-1 custom-scrollbar flex-1">
                    {notes.length === 0 ? (
                      <p className="text-center py-6 text-xs text-muted-foreground italic">
                        {t("cashOut.detail.noDiscussion")}
                      </p>
                    ) : (
                      notes.map((note) => {
                        const canManageNote =
                          !!currentTenantMember &&
                          (note.author_member_id === currentTenantMember.id ||
                            currentTenantMember.role === "owner" ||
                            currentTenantMember.role === "admin");
                        return (
                          <div
                            key={note.id}
                            className="group relative flex flex-col gap-1 rounded-md bg-muted/30 p-3 hover:bg-muted/50 transition-colors border border-transparent hover:border-border"
                          >
                            <div className="flex items-center justify-between">
                              <span className="text-xs font-medium text-primary">
                                {getMemberName(note.author_member_id)}
                              </span>
                              <span className="text-[10px] text-muted-foreground">
                                {new Date(note.created_at).toLocaleDateString()}
                              </span>
                            </div>
                            <p className="text-sm leading-relaxed text-foreground">
                              {note.content}
                            </p>
                            {note.attachment_url && (
                              <a
                                href={note.attachment_url}
                                target="_blank"
                                rel="noreferrer"
                                className="mt-1 flex items-center gap-1.5 text-xs text-primary hover:underline"
                              >
                                <LinkIcon className="h-3 w-3" />
                                {t("cashOut.detail.attachment") || "Attachment"}
                              </a>
                            )}
                            {canManageNote && (
                              <Button
                                variant="ghost"
                                size="icon"
                                className="absolute -top-1 -right-1 h-6 w-6 rounded-md opacity-0 group-hover:opacity-100 transition-opacity hover:text-destructive"
                                onClick={() => handleDeleteNote(note.id)}
                              >
                                <X className="h-3 w-3" />
                              </Button>
                            )}
                          </div>
                        );
                      })
                    )}
                  </div>
                </CardContent>
              </Card>
            </div>

            <Dialog
              open={isTransferDialogOpen}
              onOpenChange={setIsTransferDialogOpen}
            >
              <DialogContent className="rounded-xl">
                <DialogHeader>
                  <DialogTitle>
                    {t("cashOut.detail.transfer.title") || "Transfer Ownership"}
                  </DialogTitle>
                  <DialogDescription>
                    {t("cashOut.detail.transfer.desc", {
                      name: getMemberName(cashOut.paid_by),
                    }) ||
                      `Select a new owner for this cash out. The current owner is ${getMemberName(cashOut.paid_by)}.`}
                  </DialogDescription>
                </DialogHeader>
                <div className="space-y-3 py-3">
                  <div className="space-y-1.5">
                    <label
                      htmlFor="new-owner"
                      className="text-sm font-medium"
                    >
                      {t("cashOut.detail.transfer.newOwner") || "New Owner"}
                    </label>
                    <Select value={newOwnerId} onValueChange={setNewOwnerId}>
                      <SelectTrigger id="new-owner" className="rounded-lg h-9">
                        <SelectValue
                          placeholder={
                            t("cashOut.detail.transfer.selectMember") ||
                            "Select a member"
                          }
                        />
                      </SelectTrigger>
                      <SelectContent className="z-[502]">
                        {members
                          .filter((m) => m.id !== cashOut.paid_by)
                          .map((member) => (
                            <SelectItem key={member.id} value={member.id}>
                              {member.name}
                            </SelectItem>
                          ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <DialogFooter>
                  <Button
                    variant="outline"
                    className="rounded-lg h-9"
                    onClick={() => {
                      setIsTransferDialogOpen(false);
                      setNewOwnerId("");
                    }}
                  >
                    {t("common.cancel") || "Cancel"}
                  </Button>
                  <Button
                    onClick={handleTransferOwnership}
                    disabled={!newOwnerId || isTransferring}
                    className="rounded-lg h-9"
                  >
                    {isTransferring && (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    )}
                    {t("cashOut.detail.transfer.confirm") || "Transfer"}
                  </Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>

            <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
              <DialogContent className="max-w-md p-0 overflow-hidden">
                {selectedTransferId && (
                  <SimpleTransferQrModal
                    tenantId={tenantId}
                    transferId={selectedTransferId}
                    amount={
                      transfers.find((t) => t.id === selectedTransferId)
                        ?.remaining_amount || 0
                    }
                    receiverName={
                      members.find(
                        (m) =>
                          m.id ===
                          transfers.find((t) => t.id === selectedTransferId)
                            ?.to_member_id,
                      )?.name || t("finance.receiver") || "Receiver"
                    }
                    onSuccess={() => refreshAll()}
                  />
                )}
              </DialogContent>
            </Dialog>
          </div>
        )}
      </SheetContent>

      <Dialog open={isEditing} onOpenChange={setIsEditing}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto rounded-xl p-0">
          <DialogHeader className="p-6 pb-0">
            <DialogTitle>{t("cashOut.detail.editDialogTitle")}</DialogTitle>
            <DialogDescription>
              {t("cashOut.detail.editDialogSubtitle")}
            </DialogDescription>
          </DialogHeader>
          <div className="p-6">
            {cashOut && (
              <CashOutForm
                tenantId={tenantId}
                initialData={cashOut}
                members={members}
                submitLabel={t("cashOut.form.submitUpdate")}
                onSubmit={async (data) => {
                  await cashOutApi.update(tenantId, cashOut.id, data);
                  toast.success(t("cashOut.detail.toast.updateSuccess"));
                  await handleEditSubmit();
                }}
                onCancel={() => setIsEditing(false)}
              />
            )}
          </div>
        </DialogContent>
      </Dialog>
    </Sheet>
  );
}
