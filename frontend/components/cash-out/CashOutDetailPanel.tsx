"use client";

import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import { useEffect, useLayoutEffect, useState, useRef, useCallback } from "react";
import gsap from "gsap";
import { toast } from "sonner";
import { Sheet, SheetContent } from "@/components/cash-out/ui/sheet";
import {
  cashOutApi,
  memberApi,
  transferApi,
  noteApi,
} from "@/lib/api";
import { CashOutForm } from "@/components/CashOutForm";
import { E } from "@/lib/motion/tokens";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { NoteResponse } from "@/components/cash-out/types/note";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { useLocale } from "@/components/members/context/locale-context";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Loader2 } from "lucide-react";
import { CashOutDetailHeader } from "./parts/CashOutDetailHeader";
import { CashOutSummaryStats } from "./parts/CashOutSummaryStats";
import { CashOutLineItemsCard } from "./parts/CashOutLineItemsCard";
import { CashOutParticipantsCard } from "./parts/CashOutParticipantsCard";
import { CashOutSettlementsCard } from "./parts/CashOutSettlementsCard";
import { CashOutManagementCard } from "./parts/CashOutManagementCard";
import { CashOutApprovalCard } from "./parts/CashOutApprovalCard";
import { CashOutNotesCard } from "./parts/CashOutNotesCard";
import { CashOutTransferOwnershipDialog } from "./parts/CashOutTransferOwnershipDialog";
import { CashOutTransferQrDialog } from "./parts/CashOutTransferQrDialog";
import { findCashOutMemberName } from "./parts/cash-out-detail-helpers";
import {
  addCashOutNoteAction,
  approveCashOutAction,
  approveCashOutTransferAction,
  cancelCashOutAction,
  closeCashOutAction,
  deleteCashOutAction,
  deleteCashOutNoteAction,
  refreshCashOutDetail,
  rejectCashOutAction,
  rejectCashOutTransferAction,
  resendCashOutNotificationsAction,
  transferCashOutOwnershipAction,
  type CashOutDetailActionDeps,
} from "./parts/cash-out-detail-actions";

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
  const noteDeleteRef = useRef(false);
  // The id the sheet is showing *now*. Actions capture the cash-out they
  // started on and consult this after every await, so a slow response for A
  // can never publish over B.
  const activeCashOutIdRef = useRef<string | null>(null);
  const open = cashOutId != null;
  // Only resolve the caller when the sheet is open; a closed panel on the
  // finance page must not add another me + member fetch to every visit.
  const currentTenantMember = useCurrentTenantMember(open ? tenantId : null);

  useEffect(() => {
    if (!open || !cashOutId) {
      return;
    }
    // Switching rows reuses this sheet. Without cancelling the previous load,
    // its response can land last and every money action (approve/close/delete)
    // then runs against the expense the user is *no longer* looking at.
    let cancelled = false;
    const requestedId = cashOutId;
    activeCashOutIdRef.current = requestedId;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setCashOut(null);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setIsLoading(true);
    Promise.all([
      cashOutApi.get(tenantId, requestedId),
      memberApi.listAll(tenantId),
      transferApi.list(tenantId),
      noteApi.list(tenantId, requestedId),
    ])
      .then(([cashOutData, membersRes, transfersRes, notesRes]) => {
        if (cancelled) return;
        setCashOut(cashOutData);
        setMembers(membersRes);
        setTransfers(transfersRes.items);
        setNotes(notesRes.items);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        console.error(error);
        toast.error(t("cashOut.detail.loadFailed"));
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId, cashOutId, open, t]);

  useLayoutEffect(() => whenMotionAllowed(() => {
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
  }), [isLoading, cashOut, open]);

  const getMemberName = (memberId: string) =>
    findCashOutMemberName(members, memberId, t("cashOut.detail.unknown"));

  const isStale = useCallback(
    (memberId: string) => activeCashOutIdRef.current !== memberId,
    [],
  );

  const actionDeps: CashOutDetailActionDeps = {
    tenantId,
    cashOut,
    currentTenantMember,
    transfers,
    notes,
    isStale,
    newOwnerId,
    newNoteContent,
    newNoteAttachmentUrl,
    t,
    onChanged,
    onClose,
    setCashOut,
    setTransfers,
    setNotes,
    setIsActionLoading,
    setIsSubmittingNote,
    setIsTransferring,
    setIsTransferDialogOpen,
    setNewOwnerId,
    setNewNoteContent,
    setNewNoteAttachmentUrl,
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
      // The edit may have been submitted for a cash-out the user has since
      // navigated away from; publishing it would repaint B with A's data.
      if (isStale(cashOutId)) return;
      setCashOut(cashOutData);
      setTransfers(transfersRes.items);
      setNotes(notesRes.items);
    } catch (err) {
      console.error(err);
    }
  }, [tenantId, cashOutId, onChanged, isStale]);

  const handleSheetOpenChange = (next: boolean) => {
    if (!next) {
      onClose();
    }
  };

  const handleShowQr = (transferId: string) => {
    setSelectedTransferId(transferId);
    setIsQrModalOpen(true);
  };

  const handleTransferDialogCancel = () => {
    setIsTransferDialogOpen(false);
    setNewOwnerId("");
  };

  return (
    <Sheet open={open} onOpenChange={handleSheetOpenChange}>
      <SheetContent
        side="right"
        className="data-[side=right]:w-full gap-0 p-0 overflow-hidden"
      >
        {/* The sheet fills a phone screen, so the header's close button must
            sit outside this scroll area to stay reachable. */}
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
          {isLoading || !cashOut ? (
            <div className="flex h-full min-h-[50vh] items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            <div ref={containerRef} className="w-full space-y-6 p-6">
            <CashOutDetailHeader
              cashOut={cashOut}
              createdByName={getMemberName(cashOut.created_by)}
              t={t}
            />

            <div className="space-y-6">
              {/* Summary Stats Card */}
              <CashOutSummaryStats
                cashOut={cashOut}
                getMemberName={getMemberName}
                t={t}
              />

              {/* Participant approvals (pending cash-outs only) */}
              {cashOut.status === "pending_approval" && (
                <CashOutApprovalCard
                  cashOut={cashOut}
                  currentTenantMember={currentTenantMember}
                  isActionLoading={isActionLoading}
                  getMemberName={getMemberName}
                  onApprove={() => approveCashOutAction(actionDeps)}
                  onReject={() => rejectCashOutAction(actionDeps)}
                  t={t}
                />
              )}

              {/* Line Items */}
              {cashOut.line_items && cashOut.line_items.length > 0 && (
                <CashOutLineItemsCard
                  lineItems={cashOut.line_items}
                  getMemberName={getMemberName}
                  t={t}
                />
              )}

              {/* Participants & Settlements */}
              <div className="animate-content-left grid md:grid-cols-2 gap-4">
                <CashOutParticipantsCard
                  cashOut={cashOut}
                  members={members}
                  t={t}
                />
                <CashOutSettlementsCard
                  cashOut={cashOut}
                  transfers={transfers}
                  currentTenantMemberId={currentTenantMember?.id}
                  isActionLoading={isActionLoading}
                  getMemberName={getMemberName}
                  onShowQr={handleShowQr}
                  onApprove={(transferId) =>
                    approveCashOutTransferAction(actionDeps, transferId)
                  }
                  onReject={(transferId) =>
                    rejectCashOutTransferAction(actionDeps, transferId)
                  }
                  t={t}
                />
              </div>

              {/* Management */}
              <CashOutManagementCard
                cashOut={cashOut}
                currentTenantMember={currentTenantMember}
                isActionLoading={isActionLoading}
                onTransferOwnership={() => setIsTransferDialogOpen(true)}
                onEdit={() => setIsEditing(true)}
                onResendNotifications={() =>
                  resendCashOutNotificationsAction(actionDeps)
                }
                onCloseCashOut={() => closeCashOutAction(actionDeps)}
                onCancelCashOut={() => cancelCashOutAction(actionDeps)}
                onDelete={() => deleteCashOutAction(actionDeps)}
                t={t}
              />

              {/* Notes */}
              <CashOutNotesCard
                notes={notes}
                currentTenantMember={currentTenantMember}
                newNoteContent={newNoteContent}
                newNoteAttachmentUrl={newNoteAttachmentUrl}
                isSubmittingNote={isSubmittingNote}
                getMemberName={getMemberName}
                onNewNoteContentChange={setNewNoteContent}
                onNewNoteAttachmentUrlChange={setNewNoteAttachmentUrl}
                onAddNote={(e) => {
                  e.preventDefault();
                  addCashOutNoteAction(actionDeps);
                }}
                onDeleteNote={(noteId) => {
                  // Two clicks used to fire two DELETEs; the second 404'd and
                  // toasted a failure right after the success toast.
                  if (noteDeleteRef.current) return;
                  noteDeleteRef.current = true;
                  void deleteCashOutNoteAction(actionDeps, noteId).finally(
                    () => {
                      noteDeleteRef.current = false;
                    },
                  );
                }}
                t={t}
              />
            </div>

            <CashOutTransferOwnershipDialog
              open={isTransferDialogOpen}
              cashOut={cashOut}
              members={members}
              newOwnerId={newOwnerId}
              isTransferring={isTransferring}
              getMemberName={getMemberName}
              onOpenChange={setIsTransferDialogOpen}
              onNewOwnerIdChange={setNewOwnerId}
              onCancel={handleTransferDialogCancel}
              onConfirm={() => transferCashOutOwnershipAction(actionDeps)}
              t={t}
            />

            <CashOutTransferQrDialog
              open={isQrModalOpen}
              tenantId={tenantId}
              selectedTransferId={selectedTransferId}
              transfers={transfers}
              members={members}
              onOpenChange={setIsQrModalOpen}
              onSuccess={() =>
                refreshCashOutDetail(actionDeps, cashOutId)
              }
              t={t}
            />
            </div>
          )}
        </div>
      </SheetContent>

      <Dialog open={isEditing} onOpenChange={setIsEditing}>
        <DialogContent className="max-h-[90vh] overflow-y-auto rounded-xl p-0">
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
