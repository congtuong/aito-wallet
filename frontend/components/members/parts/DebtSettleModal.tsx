"use client";

import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import type { DebtPair } from "@/components/members/types/settlement";

interface DebtSettleModalProps {
  tenantId: string;
  settlePair: DebtPair | null;
  memberId: string | null;
  onSuccess: () => void;
  onClose: () => void;
}

export function DebtSettleModal({
  tenantId,
  settlePair,
  memberId,
  onSuccess,
  onClose,
}: DebtSettleModalProps) {
  if (!settlePair) return null;

  return (
    <SettlementQrModal
      tenantId={tenantId}
      toMemberId={settlePair.to_member_id}
      toMemberName={settlePair.to_member_name}
      totalAmount={settlePair.total_amount}
      transferCount={settlePair.transfer_count}
      isCreditor={false}
      fromMemberId={memberId ?? undefined}
      onSuccess={onSuccess}
      onClose={onClose}
    />
  );
}
