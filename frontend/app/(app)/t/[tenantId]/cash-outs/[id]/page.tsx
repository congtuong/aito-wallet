"use client";

import { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  cashOutApi,
  noteApi,
  memberApi,
  transferApi,
  formatVnd,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import {
  getCashOutMemberShares,
  getLineItemParticipantIds,
} from "@/lib/cash-out-helpers";
import type {
  CashOutResponse,
  MemberResponse,
  NoteResponse,
  TransferResponse,
} from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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

  const currentTenantMember = findCurrentTenantMember(members, user?.id);

  useEffect(() => {
    Promise.all([
      cashOutApi.get(id),
      memberApi.list(tenantId),
      transferApi.list(tenantId),
      noteApi.list(tenantId, id),
    ])
      .then(([cashOutData, membersData, transfersData, notesData]) => {
        setCashOut(cashOutData);
        setMembers(membersData);
        setTransfers(transfersData);
        setNotes(notesData);
      })
      .catch(console.error)
      .finally(() => setIsLoading(false));
  }, [tenantId, id]);

  const getMemberName = (memberId: string) => {
    const member = members.find((m) => m.id === memberId);
    return member?.name || "Unknown";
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

  const handleClose = async () => {
    if (!cashOut || cashOut.status !== "open" || !currentTenantMember) return;

    setIsActionLoading(true);
    try {
      const updated = await cashOutApi.close(id, currentTenantMember.id);
      setCashOut(updated);
      toast.success("Cash out closed successfully");
    } catch (error) {
      toast.error("Failed to close cash out");
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleCancel = async () => {
    if (!cashOut || cashOut.status !== "closed" || !currentTenantMember) return;

    setIsActionLoading(true);
    try {
      const updated = await cashOutApi.cancel(id, currentTenantMember.id);
      setCashOut(updated);
      toast.success("Cash out cancelled successfully");
    } catch (error) {
      toast.error("Failed to cancel cash out");
      console.error(error);
    } finally {
      setIsActionLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!cashOut || cashOut.status !== "open" || !currentTenantMember) return;
    if (!confirm("Delete this cash out?")) return;

    setIsActionLoading(true);
    try {
      await cashOutApi.delete(id, currentTenantMember.id);
      toast.success("Cash out deleted successfully");
      router.push(`/t/${tenantId}/cash-outs`);
    } catch (error) {
      toast.error("Failed to delete cash out");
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
      toast.success("Note added");
    } catch (error) {
      toast.error("Failed to add note");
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
      toast.success("Note deleted");
    } catch (error) {
      toast.error("Failed to delete note");
      console.error(error);
    }
  };

  const handleTransferOwnership = async () => {
    if (!currentTenantMember || !cashOut || !newOwnerId) return;

    setIsTransferring(true);
    try {
      const updated = await cashOutApi.transferOwnership(
        tenantId,
        id,
        currentTenantMember.id,
        { new_paid_by: newOwnerId },
      );
      setCashOut(updated);
      setIsTransferDialogOpen(false);
      setNewOwnerId("");
      toast.success("Ownership transferred successfully");
    } catch (error) {
      toast.error("Failed to transfer ownership");
      console.error(error);
    } finally {
      setIsTransferring(false);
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
        <p className="text-muted-foreground">Cash out not found</p>
        <Button
          variant="outline"
          className="mt-4"
          onClick={() => router.back()}
        >
          Go Back
        </Button>
      </div>
    );
  }

  const isOpen = cashOut.status === "open";
  const isClosed = cashOut.status === "closed";
  const memberShares = getCashOutMemberShares(cashOut);
  const settlementTransfers = transfers
    .filter((transfer) => transfer.cash_out_id === cashOut.id)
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

  return (
    <div className="w-full space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => router.back()}>
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div className="min-w-0">
            <h1 className="truncate text-3xl font-bold tracking-tight">
              {cashOut.title}
            </h1>
            <p className="text-muted-foreground">
              {cashOut.category.charAt(0).toUpperCase() +
                cashOut.category.slice(1)}{" "}
              • Created on {new Date(cashOut.created_at).toLocaleDateString()}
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

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.2fr)_340px] xl:items-start">
        <Card>
          <CardHeader>
            <CardTitle>Cash Out Details</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Total Amount</span>
              <span className="font-semibold text-lg">
                {formatVnd(cashOut.total_amount)}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Paid By</span>
              <span className="font-medium">
                {getMemberName(cashOut.paid_by)}
              </span>
            </div>
            {cashOut.closed_at && (
              <div className="flex justify-between">
                <span className="text-muted-foreground">Closed At</span>
                <span className="font-medium">
                  {new Date(cashOut.closed_at).toLocaleDateString()}
                </span>
              </div>
            )}
            {cashOut.notes && (
              <div className="pt-4 border-t">
                <p className="text-sm text-muted-foreground">{cashOut.notes}</p>
              </div>
            )}
            {cashOut.line_items && cashOut.line_items.length > 0 && (
              <div className="pt-4 border-t">
                <h4 className="font-medium mb-3">Chi tiết hóa đơn</h4>
                <div className="space-y-2">
                  {cashOut.line_items.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-lg border p-3 text-sm"
                    >
                      <div className="flex justify-between gap-4">
                        <span>
                          {item.description} ({item.quantity} x{" "}
                          {formatVnd(item.unit_price)})
                        </span>
                        <span className="font-medium">
                          {formatVnd(item.amount)}
                        </span>
                      </div>
                      <div className="mt-2 text-xs text-muted-foreground">
                        Chia cho:{" "}
                        {getLineItemParticipantIds(item)
                          .map(getMemberName)
                          .join(", ")}
                      </div>
                      <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                        {item.splits.map((split) => (
                          <div
                            key={split.id}
                            className="flex justify-between gap-4"
                          >
                            <span>{getMemberName(split.member_id)}</span>
                            <span>{formatVnd(split.share_amount)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Actions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {canTransferOwnership && (
              <Button
                onClick={() => setIsTransferDialogOpen(true)}
                variant="outline"
                className="w-full"
              >
                <Users className="mr-2 h-4 w-4" />
                Transfer Ownership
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
                    className="w-full"
                  >
                    <Pencil className="mr-2 h-4 w-4" />
                    Edit Details
                  </Button>
                )}
                {canEdit && (
                  <Button
                    onClick={handleClose}
                    disabled={isActionLoading}
                    className="w-full"
                  >
                    {isActionLoading ? (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    ) : (
                      <CheckCircle className="mr-2 h-4 w-4" />
                    )}
                    Close Cash Out
                  </Button>
                )}
                {canEdit && (
                  <Button
                    onClick={handleDelete}
                    disabled={isActionLoading}
                    variant="destructive"
                    className="w-full"
                  >
                    {isActionLoading ? (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    ) : (
                      <Trash2 className="mr-2 h-4 w-4" />
                    )}
                    Delete Cash Out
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
                    Cancel Cash Out
                  </Button>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                This cash out has been {cashOut.status}.
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] xl:items-start">
        <Card>
          <CardHeader>
            <CardTitle>Participant Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {memberShares.map((share) => {
                const member = members.find(
                  (currentMember) => currentMember.id === share.member_id,
                );

                return (
                  <div
                    key={share.member_id}
                    className="flex items-center justify-between border-b py-2 last:border-0"
                  >
                    <div>
                      <span className="font-medium">
                        {member?.name || "Unknown"}
                      </span>
                      {member?.phone && (
                        <span className="ml-2 text-sm text-muted-foreground">
                          {member.phone}
                        </span>
                      )}
                    </div>
                    <span className="font-semibold">
                      {formatVnd(share.share_amount)}
                    </span>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Settlement Transfers</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {settlementTransfers.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  Settlement transfers will appear here after the cash out is
                  closed.
                </p>
              ) : (
                settlementTransfers.map((transfer) => {
                  const canPayThisTransfer =
                    currentTenantMember?.id === transfer.from_member_id &&
                    transfer.status === "pending";

                  return (
                    <div
                      key={transfer.id}
                      className="rounded-lg border p-4 text-sm"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="font-medium">
                            {getMemberName(transfer.from_member_id)} pays{" "}
                            {getMemberName(transfer.to_member_id)}
                          </p>
                          <p className="mt-1 text-muted-foreground">
                            {transfer.description || "Settlement transfer"}
                          </p>
                        </div>
                        <Badge
                          variant={
                            transfer.status === "completed"
                              ? "secondary"
                              : "outline"
                          }
                        >
                          {transfer.status}
                        </Badge>
                      </div>

                      <div className="mt-3 flex items-center justify-between gap-4">
                        <div>
                          <span className="font-semibold">
                            {formatVnd(transfer.amount)}
                          </span>
                          <p className="mt-1 text-xs text-muted-foreground">
                            {transfer.completed_at
                              ? `Completed ${new Date(transfer.completed_at).toLocaleString()}`
                              : "Awaiting settlement"}
                          </p>
                        </div>
                        {canPayThisTransfer ? (
                          <Button
                            size="sm"
                            onClick={() =>
                              router.push(
                                `/t/${tenantId}/payments?transferId=${transfer.id}`,
                              )
                            }
                          >
                            Generate QR
                          </Button>
                        ) : null}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Notes</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleAddNote} className="space-y-2">
              <div className="flex gap-2">
                <Input
                  placeholder="Add a note..."
                  value={newNoteContent}
                  onChange={(e) => setNewNoteContent(e.target.value)}
                  disabled={isSubmittingNote || !currentTenantMember}
                />
                <Button
                  type="submit"
                  disabled={
                    isSubmittingNote ||
                    !newNoteContent.trim() ||
                    !currentTenantMember
                  }
                >
                  {isSubmittingNote ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                </Button>
              </div>
              <Input
                placeholder="Attachment URL (optional)"
                value={newNoteAttachmentUrl}
                onChange={(e) => setNewNoteAttachmentUrl(e.target.value)}
                disabled={isSubmittingNote || !currentTenantMember}
              />
              {!currentTenantMember && (
                <p className="text-xs text-muted-foreground">
                  Link your account to a tenant member before adding notes.
                </p>
              )}
            </form>

            <div className="space-y-3">
              {notes.length === 0 ? (
                <p className="text-sm text-muted-foreground">No notes yet</p>
              ) : (
                notes.map((note) => (
                  <div
                    key={note.id}
                    className="flex gap-3 rounded-lg bg-muted/50 p-3"
                  >
                    <div className="flex-1">
                      <div className="mb-1 flex items-center gap-2">
                        <span className="font-medium">
                          {getMemberName(note.author_member_id)}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {new Date(note.created_at).toLocaleString()}
                        </span>
                      </div>
                      <p className="text-sm">{note.content}</p>
                      {note.attachment_url && (
                        <a
                          href={note.attachment_url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-2 inline-flex items-center gap-1 text-xs text-primary hover:underline"
                        >
                          <LinkIcon className="h-3 w-3" />
                          Open attachment
                        </a>
                      )}
                    </div>
                    {canManageNote(note) && (
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => handleDeleteNote(note.id)}
                      >
                        <X className="h-3 w-3" />
                      </Button>
                    )}
                  </div>
                ))
              )}
            </div>
          </CardContent>
        </Card>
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
                <SelectContent>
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
    </div>
  );
}
