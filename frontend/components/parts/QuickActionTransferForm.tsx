"use client";

import { Loader2 } from "lucide-react";
import { TransactionForm } from "@/components/transactions/TransactionForm";
import type { MemberResponse } from "@/components/members/types/member";

interface QuickActionTransferFormProps {
  tenantId?: string;
  members: MemberResponse[];
  currentMember: MemberResponse | null;
  isMembersLoading: boolean;
  onSuccess: () => void;
}

export function QuickActionTransferForm({
  tenantId,
  members,
  currentMember,
  isMembersLoading,
  onSuccess
}: QuickActionTransferFormProps) {
  return (
    <div className="py-2 pb-6">
      {isMembersLoading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-4">
          <Loader2 className="h-8 w-8 animate-spin text-accent opacity-50" />
          <p className="text-xs font-bold text-muted-foreground animate-pulse">Fetching members...</p>
        </div>
      ) : (
        <TransactionForm
          tenantId={tenantId || ""}
          mode="transfer"
          onSuccess={onSuccess}
          members={members}
          currentMember={currentMember}
        />
      )}
    </div>
  );
}
