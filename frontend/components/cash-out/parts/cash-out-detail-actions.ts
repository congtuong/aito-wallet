import { toast } from "sonner";
import { cashOutApi, noteApi, transferApi, paymentApi } from "@/lib/api";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { NoteResponse } from "@/components/cash-out/types/note";
import type { TransferResponse } from "@/components/transactions/types/transfer";

export type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

/**
 * Everything the cash-out detail actions need from the owning component.
 * Kept as one object so every action stays a small, single-purpose function.
 */
export interface CashOutDetailActionDeps {
  tenantId: string;
  cashOut: CashOutResponse | null;
  currentTenantMember: MemberResponse | null;
  transfers: TransferResponse[];
  notes: NoteResponse[];
  newOwnerId: string;
  newNoteContent: string;
  newNoteAttachmentUrl: string;
  t: Translate;
  onChanged?: () => void;
  onClose: () => void;
  /**
   * True when the sheet has moved on to another cash-out since this action
   * began. Every publication that happens after an `await` checks it: without
   * that, a slow action on A lands on screen after the user opened B.
   */
  isStale: (cashOutId: string) => boolean;
  setCashOut: (value: CashOutResponse) => void;
  setTransfers: (value: TransferResponse[]) => void;
  setNotes: React.Dispatch<React.SetStateAction<NoteResponse[]>>;
  setIsActionLoading: (value: boolean) => void;
  setIsSubmittingNote: (value: boolean) => void;
  setIsTransferring: (value: boolean) => void;
  setIsTransferDialogOpen: (value: boolean) => void;
  setNewOwnerId: (value: string) => void;
  setNewNoteContent: (value: string) => void;
  setNewNoteAttachmentUrl: (value: string) => void;
}

/** Re-fetches the cash-out detail, its transfers and its notes. */
export function reloadCashOutDetail(
  deps: Pick<
    CashOutDetailActionDeps,
    "tenantId" | "isStale" | "setCashOut" | "setTransfers" | "setNotes"
  >,
  cashOutId: string | null,
) {
  if (!cashOutId) return;
  Promise.all([
    cashOutApi.get(deps.tenantId, cashOutId),
    transferApi.list(deps.tenantId),
    noteApi.list(deps.tenantId, cashOutId),
  ])
    .then(([cashOutData, transfersRes, notesRes]) => {
      if (deps.isStale(cashOutId)) return;
      deps.setCashOut(cashOutData);
      deps.setTransfers(transfersRes.items);
      deps.setNotes(notesRes.items);
    })
    .catch((error: unknown) => {
      // A silent failure leaves the pre-payment snapshot on screen: the sheet
      // still offers "pay" for a debt the server just recorded as settled.
      console.error(error);
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not refresh — reload before paying again.",
      );
    });
}

/** Refreshes the detail view and notifies the parent that data changed. */
export function refreshCashOutDetail(
  deps: Pick<
    CashOutDetailActionDeps,
    | "tenantId"
    | "isStale"
    | "setCashOut"
    | "setTransfers"
    | "setNotes"
    | "onChanged"
  >,
  cashOutId: string | null,
) {
  if (!cashOutId) return;
  reloadCashOutDetail(deps, cashOutId);
  deps.onChanged?.();
}

export async function resendCashOutNotificationsAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t } = deps;
  if (
    !cashOut ||
    cashOut.status !== "closed" ||
    !currentTenantMember ||
    (cashOut.paid_by !== currentTenantMember.id &&
      cashOut.created_by !== currentTenantMember.id)
  )
    return;
  if (!window.confirm(t("cashOut.detail.resendNotificationsConfirm"))) return;

  deps.setIsActionLoading(true);
  try {
    await cashOutApi.resendNotifications(tenantId, cashOut.id);
    toast.success(t("cashOut.detail.toast.resendNotificationsSuccess"));
  } catch (error) {
    toast.error(t("cashOut.detail.toast.resendNotificationsFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}

export async function approveCashOutAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (
    !cashOut ||
    cashOut.status !== "pending_approval" ||
    !currentTenantMember
  )
    return;

  deps.setIsActionLoading(true);
  try {
    const updated = await cashOutApi.approve(tenantId, cashOut.id);
    if (!deps.isStale(cashOut.id)) deps.setCashOut(updated);
    toast.success(t("cashOut.detail.toast.voteApproveSuccess"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.toast.voteApproveFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}

export async function rejectCashOutAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (
    !cashOut ||
    cashOut.status !== "pending_approval" ||
    !currentTenantMember
  )
    return;

  deps.setIsActionLoading(true);
  try {
    const updated = await cashOutApi.reject(tenantId, cashOut.id);
    if (!deps.isStale(cashOut.id)) deps.setCashOut(updated);
    toast.success(t("cashOut.detail.toast.voteRejectSuccess"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.toast.voteRejectFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}

export async function closeCashOutAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (
    !cashOut ||
    !["pending_approval", "open"].includes(cashOut.status) ||
    !currentTenantMember
  )
    return;

  deps.setIsActionLoading(true);
  try {
    const updated = await cashOutApi.close(tenantId, cashOut.id);
    if (!deps.isStale(cashOut.id)) deps.setCashOut(updated);
    toast.success(t("cashOut.detail.toast.closeSuccess"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.toast.closeFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}

export async function cancelCashOutAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (
    !cashOut ||
    !["pending_approval", "open", "closed"].includes(cashOut.status) ||
    !currentTenantMember
  )
    return;

  deps.setIsActionLoading(true);
  try {
    const updated = await cashOutApi.cancel(tenantId, cashOut.id);
    if (!deps.isStale(cashOut.id)) deps.setCashOut(updated);
    toast.success(t("cashOut.detail.toast.cancelSuccess"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.toast.cancelFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}

export async function deleteCashOutAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged, onClose } =
    deps;
  if (
    !cashOut ||
    !["pending_approval", "open"].includes(cashOut.status) ||
    !currentTenantMember
  )
    return;

  const pendingCount = deps.transfers.filter(
    (tr) => tr.status === "pending" || tr.status === "progressing",
  ).length;
  const confirmMsg =
    pendingCount > 0
      ? t("cashOut.detail.confirmDeleteWithTransfers", {
          count: pendingCount,
        })
      : t("cashOut.detail.confirmDelete");
  if (!confirm(confirmMsg)) return;

  deps.setIsActionLoading(true);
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
    deps.setIsActionLoading(false);
  }
}

export async function addCashOutNoteAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t } = deps;
  if (!deps.newNoteContent.trim() || !currentTenantMember || !cashOut) return;

  deps.setIsSubmittingNote(true);
  try {
    const newNote = await noteApi.create(
      tenantId,
      cashOut.id,
      currentTenantMember.id,
      {
        content: deps.newNoteContent,
        attachment_url: deps.newNoteAttachmentUrl.trim() || undefined,
      },
    );
    // Functional update: a concurrent delete must not be resurrected by a
    // list captured at render time. Writes also stop when the sheet moved on.
    if (!deps.isStale(cashOut.id)) {
      deps.setNotes((current) => [newNote, ...current]);
    }
    deps.setNewNoteContent("");
    deps.setNewNoteAttachmentUrl("");
    toast.success(t("cashOut.detail.toast.noteAdded"));
  } catch (error) {
    toast.error(t("cashOut.detail.toast.noteFailed"));
    console.error(error);
  } finally {
    deps.setIsSubmittingNote(false);
  }
}

export async function deleteCashOutNoteAction(
  deps: CashOutDetailActionDeps,
  noteId: string,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t } = deps;
  if (!currentTenantMember || !cashOut) return;

  try {
    await noteApi.delete(tenantId, cashOut.id, noteId, currentTenantMember.id);
    if (!deps.isStale(cashOut.id)) {
      deps.setNotes((current) => current.filter((n) => n.id !== noteId));
    }
    toast.success(t("cashOut.detail.toast.noteDeleted"));
  } catch (error) {
    toast.error(t("cashOut.detail.toast.noteDeleteFailed"));
    console.error(error);
  }
}

export async function transferCashOutOwnershipAction(
  deps: CashOutDetailActionDeps,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (!currentTenantMember || !cashOut || !deps.newOwnerId) return;

  deps.setIsTransferring(true);
  try {
    const updated = await cashOutApi.transferOwnership(tenantId, cashOut.id, {
      new_paid_by: deps.newOwnerId,
    });
    if (!deps.isStale(cashOut.id)) deps.setCashOut(updated);
    deps.setIsTransferDialogOpen(false);
    deps.setNewOwnerId("");
    toast.success(t("cashOut.detail.transfer.toast.success"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.transfer.toast.failed"));
    console.error(error);
  } finally {
    deps.setIsTransferring(false);
  }
}

export async function approveCashOutTransferAction(
  deps: CashOutDetailActionDeps,
  transferId: string,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (!currentTenantMember) return;
  deps.setIsActionLoading(true);
  try {
    await paymentApi.approvePayment(tenantId, transferId);
    const res = await transferApi.list(tenantId);
    if (!deps.isStale(cashOut?.id ?? "")) deps.setTransfers(res.items);
    toast.success(t("cashOut.detail.toast.approveSuccess"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.toast.approveFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}

export async function rejectCashOutTransferAction(
  deps: CashOutDetailActionDeps,
  transferId: string,
): Promise<void> {
  const { cashOut, currentTenantMember, tenantId, t, onChanged } = deps;
  if (!currentTenantMember) return;
  deps.setIsActionLoading(true);
  try {
    await paymentApi.rejectPayment(tenantId, transferId);
    const res = await transferApi.list(tenantId);
    if (!deps.isStale(cashOut?.id ?? "")) deps.setTransfers(res.items);
    toast.success(t("cashOut.detail.toast.rejectSuccess"));
    onChanged?.();
  } catch (error) {
    toast.error(t("cashOut.detail.toast.rejectFailed"));
    console.error(error);
  } finally {
    deps.setIsActionLoading(false);
  }
}
