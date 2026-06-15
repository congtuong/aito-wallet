"use client";

import { useEffect, useState, use, useRef } from "react";
import gsap from "gsap";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  cashOutApi,
  noteApi,
  memberApi,
  transferApi,
  paymentApi,
  formatVnd,
} from "@/lib/api";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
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
  ArrowLeft,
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

interface CashOutDetailPageProps {
  params: Promise<{ tenantId: string; id: string }>;
}

export default function CashOutDetailPage({ params }: CashOutDetailPageProps) {
  const { tenantId, id } = use(params);
  const router = useRouter();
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

  const containerRef = useRef<HTMLDivElement>(null);
  const currentTenantMember = findCurrentTenantMember(members, user?.id);

  useEffect(() => {
    if (!isLoading && cashOut) {
      const ctx = gsap.context(() => {
        gsap.from(".animate-header", {
          y: -20,
          opacity: 0,
          duration: 0.8,
          ease: "power3.out",
        });
        gsap.from(".animate-stats", {
          y: 20,
          opacity: 0,
          duration: 0.8,
          delay: 0.2,
          ease: "power3.out",
        });
        gsap.from(".animate-content-left", {
          x: -30,
          opacity: 0,
          duration: 0.8,
          delay: 0.4,
          ease: "power3.out",
        });
        gsap.from(".animate-content-right", {
          x: 30,
          opacity: 0,
          duration: 0.8,
          delay: 0.4,
          ease: "power3.out",
        });
      }, containerRef);
      return () => ctx.revert();
    }
  }, [isLoading, cashOut]);

  useEffect(() => {
    Promise.all([
      cashOutApi.get(tenantId, id),
      memberApi.list(tenantId),
      transferApi.list(tenantId),
      noteApi.list(tenantId, id),
    ])
      .then(([cashOutData, membersRes, transfersRes, notesRes]) => {
        setCashOut(cashOutData);
        setMembers(membersRes.items);
        setTransfers(transfersRes.items);
        setNotes(notesRes.items);
      })
      .catch(console.error)
      .finally(() => setIsLoading(false));
  }, [tenantId, id]);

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
        return "bg-green-500/10 text-green-500 border-green-500/20";
      case "cancelled":
        return "bg-gray-500/10 text-gray-500 border-gray-500/20";
      default:
        return "";
    }
  };

  const getTransferStatusColor = (status: string) => {
    switch (status) {
      case "pending":
        return "bg-amber-500/10 text-amber-600 border-amber-500/20";
      case "progressing":
        return "bg-blue-500/10 text-blue-600 border-blue-500/20";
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

  const handleClose = async () => {
    if (!cashOut || cashOut.status !== "open" || !currentTenantMember) return;

    setIsActionLoading(true);
    try {
      const updated = await cashOutApi.close(tenantId, id);
      setCashOut(updated);
      toast.success(t("cashOut.detail.toast.closeSuccess"));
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
      const updated = await cashOutApi.cancel(tenantId, id);
      setCashOut(updated);
      toast.success(t("cashOut.detail.toast.cancelSuccess"));
    } catch (error) {
      toast.error(t("cashOut.detail.toast.cancelFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!cashOut || cashOut.status !== "open" || !currentTenantMember) return;
    if (!confirm(t("cashOut.detail.confirmDelete"))) return;

    setIsActionLoading(true);
    try {
      await cashOutApi.delete(tenantId, id);
      toast.success(t("cashOut.detail.toast.deleteSuccess"));
      router.push(`/t/${tenantId}/cash-outs`);
    } catch (error) {
      toast.error(t("cashOut.detail.toast.deleteFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNoteContent.trim() || !currentTenantMember) return;

    setIsSubmittingNote(true);
    try {
      const newNote = await noteApi.create(
        tenantId,
        id,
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
    if (!currentTenantMember) return;

    try {
      await noteApi.delete(tenantId, id, noteId, currentTenantMember.id);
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
      const updated = await cashOutApi.transferOwnership(tenantId, id, {
        new_paid_by: newOwnerId,
      });
      setCashOut(updated);
      setIsTransferDialogOpen(false);
      setNewOwnerId("");
      toast.success(t("cashOut.detail.transfer.toast.success"));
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
      // Refresh transfers
      const res = await transferApi.list(tenantId);
      setTransfers(res.items);
      toast.success(t("cashOut.detail.toast.approveSuccess"));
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
      // Refresh transfers
      const res = await transferApi.list(tenantId);
      setTransfers(res.items);
      toast.success(t("cashOut.detail.toast.rejectSuccess"));
    } catch (error) {
      toast.error(t("cashOut.detail.toast.rejectFailed"));
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex w-full items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!cashOut) {
    return (
      <div className="w-full py-8 text-center">
        <p className="text-muted-foreground">{t("cashOut.detail.notFound")}</p>
        <Button
          variant="outline"
          className="mt-4"
          onClick={() => router.back()}
        >
          {t("common.goBack")}
        </Button>
      </div>
    );
  }

  const isOpen = cashOut.status === "open";
  const isClosed = cashOut.status === "closed";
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
  const canManageNote = (note: NoteResponse) =>
    !!currentTenantMember &&
    (note.author_member_id === currentTenantMember.id ||
      currentTenantMember.role === "owner" ||
      currentTenantMember.role === "admin");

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

  const canPayThisTransfer = (transfer: TransferResponse) =>
    currentTenantMember?.id === transfer.from_member_id &&
    (transfer.status === "pending" || transfer.status === "partially_paid");

  return (
    <div ref={containerRef} className="w-full space-y-6">
      <div className="animate-header flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => router.back()}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div className="min-w-0">
            <h1 className="truncate text-3xl font-bold tracking-tight text-foreground">
              {cashOut.title}
            </h1>
            <p className="text-muted-foreground">
              {cashOut.category.charAt(0).toUpperCase() +
                cashOut.category.slice(1)}{" "}
              • {t("cashOut.detail.createdOn")}{" "}
              {new Date(cashOut.created_at).toLocaleDateString()}
            </p>
          </div>
        </div>
        <Badge
          className={getStatusColor(cashOut.status)}
          variant={getStatusVariant(cashOut.status)}
        >
          {cashOut.status.charAt(0).toUpperCase() + cashOut.status.slice(1)}
        </Badge>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Main Column - Spans 2 */}
        <div className="lg:col-span-2 space-y-6">
          {/* Summary Stats Card */}
          <Card className="animate-stats bg-card/60 backdrop-blur-md border-primary/10 shadow-lg overflow-hidden">
            <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-transparent to-transparent pointer-events-none" />
            <CardContent className="p-6 relative">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="space-y-1">
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                    {t("cashOut.detail.totalAmount")}
                  </p>
                  <p className="text-2xl font-bold text-primary">
                    {formatVnd(cashOut.total_amount)}
                  </p>
                </div>
                <div className="space-y-1">
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                    {t("cashOut.detail.paidBy")}
                  </p>
                  <p className="text-lg font-semibold text-foreground">
                    {getMemberName(cashOut.paid_by)}
                  </p>
                </div>
                <div className="space-y-1">
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                    {t("cashOut.detail.category")}
                  </p>
                  <Badge
                    variant="outline"
                    className="font-medium capitalize px-2 py-0 h-6"
                  >
                    {cashOut.category}
                  </Badge>
                </div>
                <div className="space-y-1">
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                    {t("cashOut.detail.created")}
                  </p>
                  <p className="text-sm font-medium text-foreground">
                    {new Date(cashOut.created_at).toLocaleDateString()}
                  </p>
                </div>
              </div>
              {cashOut.notes && (
                <div className="mt-4 pt-4 border-t border-primary/5">
                  <p className="text-sm italic text-muted-foreground">
                    {cashOut.notes}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Line Items Card */}
          {cashOut.line_items && cashOut.line_items.length > 0 && (
            <Card className="animate-content-left bg-card/40 backdrop-blur-sm border-primary/5">
              <CardHeader className="pb-3">
                <CardTitle className="text-lg flex items-center gap-2">
                  <LinkIcon className="h-4 w-4 text-primary" />
                  {t("cashOut.detail.invoiceDetails")}
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {cashOut.line_items.map((item: CashOutLineItemResponse) => (
                  <div
                    key={item.id}
                    className="rounded-xl bg-muted/30 p-4 border border-border/50 group transition-all hover:bg-muted/50"
                  >
                    <div className="flex justify-between items-start gap-4">
                      <div className="min-w-0">
                        <p className="font-medium text-sm group-hover:text-primary transition-colors text-foreground">
                          {item.description}
                        </p>
                        <p className="text-xs text-muted-foreground mt-1">
                          {item.quantity} × {formatVnd(item.unit_price)}
                        </p>
                      </div>
                      <p className="font-bold text-sm text-foreground">
                        {formatVnd(item.amount)}
                      </p>
                    </div>
                    <div className="mt-3 pt-3 border-t border-border/30 flex flex-wrap gap-2">
                      <span className="text-[10px] uppercase font-bold text-muted-foreground mr-1">
                        {t("cashOut.detail.splitAmong")}
                      </span>
                      {getLineItemParticipantIds(item).map((pid) => (
                        <Badge
                          key={pid}
                          variant="secondary"
                          className="text-[10px] h-5 px-1.5 font-normal"
                        >
                          {getMemberName(pid)}
                        </Badge>
                      ))}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {/* Participants & Settlements Grid */}
          <div className="animate-content-left grid md:grid-cols-2 gap-6">
            <Card className="bg-card/40 backdrop-blur-sm border-primary/5 h-full">
              <CardHeader className="pb-3">
                <CardTitle className="text-lg flex items-center gap-2">
                  <Users className="h-4 w-4 text-primary" />
                  {t("cashOut.detail.participants")}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-1 max-h-[300px] overflow-y-auto pr-2 custom-scrollbar">
                  {memberShares.map((share) => {
                    const member = members.find(
                      (m) => m.id === share.member_id,
                    );
                    return (
                      <div
                        key={share.member_id}
                        className="flex items-center justify-between p-2 rounded-lg hover:bg-muted transition-colors"
                      >
                        <div className="min-w-0">
                          <p className="font-medium text-sm truncate text-foreground">
                            {member?.name || t("common.unknown")}
                          </p>
                          {member?.phone && (
                            <p className="text-[10px] text-muted-foreground">
                              {member.phone}
                            </p>
                          )}
                        </div>
                        <p className="font-semibold text-sm text-foreground">
                          {formatVnd(share.share_amount)}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </CardContent>
            </Card>

            <Card className="bg-card/40 backdrop-blur-sm border-primary/5 h-full">
              <CardHeader className="pb-3">
                <CardTitle className="text-lg flex items-center gap-2">
                  <Send className="h-4 w-4 text-primary" />
                  {t("cashOut.detail.settlements")}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3 max-h-[300px] overflow-y-auto pr-2 custom-scrollbar">
                  {settlementTransfers.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-8 text-center space-y-2">
                      <Loader2 className="h-8 w-8 text-muted-foreground/20" />
                      <p className="text-xs text-muted-foreground italic">
                        {t("cashOut.detail.pendingClosure")}
                      </p>
                    </div>
                  ) : (
                    settlementTransfers.map((transfer) => (
                      <div
                        key={transfer.id}
                        className="relative rounded-xl border border-primary/5 bg-primary/5 p-3 hover:bg-primary/10 transition-colors"
                      >
                        <div className="flex items-start justify-between mb-2">
                          <div className="text-xs">
                            <span className="font-bold text-primary">
                              {getMemberName(transfer.from_member_id)}
                            </span>
                            <span className="mx-1 text-muted-foreground">
                              →
                            </span>
                            <span className="font-bold text-foreground">
                              {getMemberName(transfer.to_member_id)}
                            </span>
                          </div>
                          <Badge
                            variant="outline"
                            className={`text-[10px] h-4 py-0 uppercase font-black ${getTransferStatusColor(transfer.status)}`}
                          >
                            {transfer.status}
                          </Badge>
                        </div>
                        <div className="mt-3 flex items-center justify-between gap-4">
                          <div>
                            <span className="font-semibold text-foreground">
                              {formatVnd(transfer.remaining_amount)}
                            </span>
                            {transfer.paid_amount > 0 && (
                              <p className="mt-1 text-xs text-muted-foreground">
                                {t("settlement.qr.alreadyPaid", {
                                  amount: formatVnd(transfer.paid_amount),
                                })}
                              </p>
                            )}
                            {!transfer.paid_amount && (
                              <p className="mt-1 text-xs text-muted-foreground">
                                {transfer.completed_at
                                  ? `${t("cashOut.detail.completed")} ${new Date(transfer.completed_at).toLocaleString()}`
                                  : t("cashOut.detail.awaitingSettlement")}
                              </p>
                            )}
                          </div>
                          {canPayThisTransfer(transfer) ? (
                            <Button
                              size="sm"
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
                            <div className="flex gap-2">
                              <Button
                                size="sm"
                                onClick={() =>
                                  handleApproveTransfer(transfer.id)
                                }
                                disabled={isActionLoading}
                              >
                                {isActionLoading ? (
                                  <Loader2 className="h-4 w-4 animate-spin mr-1" />
                                ) : null}
                                {t("cashOut.detail.confirm")}
                              </Button>
                              <Button
                                size="sm"
                                variant="destructive"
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
                              className="text-primary border-primary/20"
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
        </div>

        {/* Sidebar Column - Spans 1 */}
        <div className="animate-content-right space-y-6">
          {/* Quick Actions Card */}
          <Card className="bg-primary/5 border-primary/10 shadow-sm overflow-hidden">
            <CardHeader className="pb-3">
              <CardTitle className="text-lg text-foreground">
                {t("cashOut.detail.management")}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {canTransferOwnership && (
                <Button
                  onClick={() => setIsTransferDialogOpen(true)}
                  variant="outline"
                  className="w-full justify-start hover:bg-primary/10 hover:text-primary transition-all bg-card"
                >
                  <Users className="mr-2 h-4 w-4" />
                  {t("cashOut.detail.transferOwnership")}
                </Button>
              )}
              {isOpen ? (
                <>
                  {canEdit && (
                    <Button
                      onClick={() =>
                        router.push(`/t/${tenantId}/cash-outs/${id}/edit`)
                      }
                      variant="outline"
                      className="w-full justify-start hover:bg-primary/10 hover:text-primary transition-all bg-card"
                    >
                      <Pencil className="mr-2 h-4 w-4" />
                      {t("cashOut.detail.editDetails")}
                    </Button>
                  )}
                  {canEdit && (
                    <Button
                      onClick={handleClose}
                      disabled={isActionLoading}
                      className="w-full shadow-md shadow-primary/20"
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
                      className="w-full opacity-80 hover:opacity-100 transition-opacity"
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
                      className="w-full"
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
                <div className="p-3 rounded-lg bg-muted text-center italic text-xs text-muted-foreground">
                  {t("cashOut.detail.statusInfo", { status: cashOut.status })}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Notes Card */}
          <Card className="bg-card/40 backdrop-blur-sm border-primary/5 flex flex-col max-h-[600px]">
            <CardHeader className="pb-3">
              <CardTitle className="text-lg flex items-center justify-between text-foreground">
                {t("cashOut.detail.notes")}
                <Badge variant="secondary" className="text-[10px] font-bold">
                  {notes.length}
                </Badge>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 flex-1 overflow-hidden flex flex-col">
              <form onSubmit={handleAddNote} className="space-y-2">
                <Input
                  placeholder={t("cashOut.detail.notePlaceholder")}
                  value={newNoteContent}
                  onChange={(e) => setNewNoteContent(e.target.value)}
                  disabled={isSubmittingNote || !currentTenantMember}
                  className="bg-muted/50 border-transparent focus:bg-background transition-all"
                />
                <div className="flex gap-2">
                  <Input
                    placeholder={t("cashOut.detail.attachmentPlaceholder")}
                    value={newNoteAttachmentUrl}
                    onChange={(e) => setNewNoteAttachmentUrl(e.target.value)}
                    disabled={isSubmittingNote || !currentTenantMember}
                    className="bg-muted/50 border-transparent focus:bg-background transition-all text-xs"
                  />
                  <Button
                    type="submit"
                    size="icon"
                    disabled={
                      isSubmittingNote ||
                      !newNoteContent.trim() ||
                      !currentTenantMember
                    }
                    className="shrink-0"
                  >
                    <Send className="h-4 w-4" />
                  </Button>
                </div>
              </form>

              <div className="space-y-4 overflow-y-auto pr-2 custom-scrollbar flex-1">
                {notes.length === 0 ? (
                  <p className="text-center py-8 text-muted-foreground/50 text-xs italic">
                    {t("cashOut.detail.noDiscussion")}
                  </p>
                ) : (
                  notes.map((note) => (
                    <div
                      key={note.id}
                      className="group relative flex flex-col gap-1 rounded-xl bg-muted/30 p-3 hover:bg-muted/50 transition-all border border-transparent hover:border-primary/10"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-primary">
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
                          className="mt-1 flex items-center gap-1.5 text-[10px] font-bold text-primary/80 hover:text-primary transition-colors"
                        >
                          <LinkIcon className="h-3 w-3" />
                          ATTACHMENT
                        </a>
                      )}
                      {canManageNote(note) && (
                        <Button
                          variant="ghost"
                          size="icon"
                          className="absolute -top-1 -right-1 h-6 w-6 opacity-0 group-hover:opacity-100 transition-opacity bg-background shadow-sm rounded-full"
                          onClick={() => handleDeleteNote(note.id)}
                        >
                          <X className="h-3 w-3 text-destructive" />
                        </Button>
                      )}
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      <Dialog
        open={isTransferDialogOpen}
        onOpenChange={setIsTransferDialogOpen}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Transfer Ownership</DialogTitle>
            <DialogDescription>
              Select a new owner for this cash out. The current owner is{" "}
              {getMemberName(cashOut.paid_by)}.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <label htmlFor="new-owner" className="text-sm font-medium">
                New Owner
              </label>
              <Select value={newOwnerId} onValueChange={setNewOwnerId}>
                <SelectTrigger id="new-owner">
                  <SelectValue placeholder="Select a member" />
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
              onClick={() => {
                setIsTransferDialogOpen(false);
                setNewOwnerId("");
              }}
            >
              Cancel
            </Button>
            <Button
              onClick={handleTransferOwnership}
              disabled={!newOwnerId || isTransferring}
            >
              {isTransferring && (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              )}
              Transfer
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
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
                )?.name || "Receiver"
              }
              onSuccess={() => {
                transferApi
                  .list(tenantId)
                  .then((res) => setTransfers(res.items));
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
