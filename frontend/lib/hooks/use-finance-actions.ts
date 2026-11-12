"use client";

import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";
import { paymentApi, transferApi } from "@/lib/api";
import type { MemberResponse } from "@/components/members/types/member";
import type { PaymentResponse } from "@/components/transactions/types/payment";
import type { TransferResponse } from "@/components/transactions/types/transfer";

// useFinanceActions owns the per-transfer action handlers (approve / reject /
// request review / delete) plus a shared `isProcessing` flag and confirmation
// helper. Extracted from the finance page to keep page.tsx thin.
export interface FinanceActions {
  /** Whether this row's request is in flight — one flag per row, not one slot. */
  isProcessing: (transferId: string) => boolean;
  approve: (transferId: string) => Promise<void>;
  reject: (transferId: string) => Promise<void>;
  requestReview: (transferId: string) => Promise<void>;
  remove: (transferId: string) => Promise<void>;
}

interface UseFinanceActionsArgs {
  tenantId: string;
  transfers: TransferResponse[];
  payments: PaymentResponse[];
  refresh: () => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

export function useFinanceActions({
  tenantId,
  transfers,
  payments,
  refresh,
  t,
}: UseFinanceActionsArgs): FinanceActions {
  const inFlightRef = useRef<Set<string>>(new Set());
  const [inFlight, setInFlight] = useState<ReadonlySet<string>>(new Set());

  const isProcessing = useCallback((id: string) => inFlight.has(id), [inFlight]);

  const runWithGuard = useCallback(
    async (id: string, fn: () => Promise<void>) => {
      // Approving row A then B used to leave A's button live again once A
      // finished, because a single id slot was shared. Track each row and
      // refuse a second request for a row that is already running.
      if (inFlightRef.current.has(id)) return;
      inFlightRef.current.add(id);
      setInFlight(new Set(inFlightRef.current));
      try {
        await fn();
      } finally {
        inFlightRef.current.delete(id);
        setInFlight(new Set(inFlightRef.current));
      }
    },
    [],
  );

  const approve = useCallback(
    (id: string) =>
      runWithGuard(id, async () => {
        try {
          await paymentApi.approvePayment(tenantId, id);
          toast.success(t("finance.transfer.approved"));
          refresh();
        } catch {
          toast.error(t("finance.transfer.approveFailed"));
        }
      }),
    [tenantId, refresh, runWithGuard, t],
  );

  const reject = useCallback(
    (id: string) =>
      runWithGuard(id, async () => {
        try {
          await paymentApi.rejectPayment(tenantId, id);
          toast.success(t("finance.transfer.rejected"));
          refresh();
        } catch {
          toast.error(t("finance.transfer.rejectFailed"));
        }
      }),
    [tenantId, refresh, runWithGuard, t],
  );

  const requestReview = useCallback(
    (id: string) =>
      runWithGuard(id, async () => {
        try {
          await paymentApi.requestReview(tenantId, id);
          toast.success(t("finance.transfer.reviewSent"));
          refresh();
        } catch {
          toast.error(t("finance.transfer.reviewFailed"));
        }
      }),
    [tenantId, refresh, runWithGuard, t],
  );

  const remove = useCallback(
    (id: string) =>
      runWithGuard(id, async () => {
        const transfer =
          transfers.find((x) => x.id === id) ||
          payments.find((p) => p.id === id);
        const hasCashOut =
          transfer && "cash_out_id" in transfer && transfer.cash_out_id;
        const confirmMsg = hasCashOut
          ? t("transactions.confirmDeleteCashOutTransfer")
          : t("transactions.confirmDelete");
        if (!confirm(confirmMsg)) return;
        try {
          await transferApi.delete(tenantId, id);
          toast.success(t("transactions.toast.transferDeleted"));
          refresh();
        } catch (error) {
          toast.error(
            error instanceof Error
              ? error.message
              : t("transactions.toast.deleteFailed"),
          );
          console.error(error);
        }
      }),
    [tenantId, transfers, payments, refresh, runWithGuard, t],
  );

  return {
    isProcessing,
    approve,
    reject,
    requestReview,
    remove,
  };
}

// Pure helpers — kept here so the page can pass them into tabState without
// redefining per render.
export function getActionBadgeVariant(action: string) {
  if (!action) return "outline" as const;
  switch (action.toLowerCase()) {
    case "create":
      return "default" as const;
    case "update":
    case "modify":
      return "secondary" as const;
    case "delete":
    case "remove":
      return "destructive" as const;
    default:
      return "outline" as const;
  }
}

export function canApproveTransfer(
  transfer: TransferResponse,
  currentMember: MemberResponse | null | undefined,
): boolean {
  if (!currentMember) return false;
  if (transfer.status !== "progressing") return false;
  return (
    transfer.to_member_id === currentMember.id ||
    currentMember.role === "owner" ||
    currentMember.role === "admin"
  );
}
