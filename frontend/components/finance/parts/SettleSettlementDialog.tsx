"use client";

import { Dialog, DialogContent } from "@/components/finance/ui/dialog";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { isStaffRole } from "@/lib/helpers/roles";
import type { DebtPair, SettlementBatchResponse } from "@/components/members/types/settlement";
import type { MemberResponse } from "@/components/members/types/member";
import type { Translate } from "./translate";

interface SettleTargetQrModalProps {
  tenantId: string;
  target: DebtPair;
  currentMember: MemberResponse | null;
  onClose: () => void;
  onSuccess: () => void;
}

function SettleTargetQrModal({
  tenantId,
  target,
  currentMember,
  onClose,
  onSuccess,
}: SettleTargetQrModalProps) {
  return (
    <SettlementQrModal
      tenantId={tenantId}
      toMemberId={target.to_member_id}
      toMemberName={target.to_member_name}
      totalAmount={target.total_amount}
      transferCount={target.transfer_count}
      isCreditor={
        currentMember?.id === target.to_member_id ||
        currentMember?.role === "admin" ||
        currentMember?.role === "owner"
      }
      isDebtor={
        // Only a staff member may confirm on the debtor's behalf (the API
        // rejects a plain debtor with 403); a debtor member gets the QR and
        // asks the receiver to confirm.
        isStaffRole(currentMember?.role) &&
        !!target.from_member_id &&
        currentMember?.id === target.from_member_id
      }
      fromMemberId={target.from_member_id ?? undefined}
      canRequestPayment={
        isStaffRole(currentMember?.role) ||
        currentMember?.id === target.to_member_id
      }
      netPair
      onClose={onClose}
      onSuccess={onSuccess}
    />
  );
}

interface SettleBatchQrModalProps {
  t: Translate;
  tenantId: string;
  batch: SettlementBatchResponse;
  members: MemberResponse[];
  currentMember: MemberResponse | null;
  onClose: () => void;
  onSuccess: () => void;
}

function SettleBatchQrModal({
  t,
  tenantId,
  batch,
  members,
  currentMember,
  onClose,
  onSuccess,
}: SettleBatchQrModalProps) {
  return (
    <SettlementQrModal
      tenantId={tenantId}
      toMemberId={batch.to_member_id}
      toMemberName={
        batch.to_member_name ||
        members.find((m) => m.id === batch.to_member_id)?.name ||
        t("debts.unknown")
      }
      totalAmount={batch.remaining_amount}
      transferCount={batch.transfer_count}
      isCreditor={
        currentMember?.id === batch.to_member_id ||
        currentMember?.role === "admin" ||
        currentMember?.role === "owner"
      }
      isDebtor={
        // Same rule as the target modal: the debtor's confirm is staff-only.
        isStaffRole(currentMember?.role) &&
        currentMember?.id === batch.from_member_id
      }
      batchId={batch.id}
      scope={
        currentMember?.role === "admin" || currentMember?.role === "owner"
          ? "tenant"
          : "participant"
      }
      canRequestPayment={
        isStaffRole(currentMember?.role) ||
        currentMember?.id === batch.to_member_id
      }
      onClose={onClose}
      onSuccess={onSuccess}
    />
  );
}

interface SettleSettlementDialogProps {
  t: Translate;
  open: boolean;
  onOpenChange: (v: boolean) => void;
  tenantId: string;
  target?: DebtPair | null;
  batch?: SettlementBatchResponse | null;
  members?: MemberResponse[];
  currentMember: MemberResponse | null;
  onClose: () => void;
  onSuccess: () => void;
}

export function SettleSettlementDialog({
  t,
  open,
  onOpenChange,
  tenantId,
  target,
  batch,
  members,
  currentMember,
  onClose,
  onSuccess,
}: SettleSettlementDialogProps) {
  const subject = target ?? batch;
  if (!subject) return null;

  const handleClose = () => {
    onOpenChange(false);
    onClose();
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="p-0 overflow-hidden">
        {target && (
          <SettleTargetQrModal
            tenantId={tenantId}
            target={target}
            currentMember={currentMember}
            onClose={handleClose}
            onSuccess={onSuccess}
          />
        )}
        {batch && members && (
          <SettleBatchQrModal
            t={t}
            tenantId={tenantId}
            batch={batch}
            members={members}
            currentMember={currentMember}
            onClose={handleClose}
            onSuccess={onSuccess}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
