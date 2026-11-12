"use client";

import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { CashOutForm } from "@/components/CashOutForm";
import { cashOutApi } from "@/lib/api/cash-out";
import type { MemberIdentity, MemberResponse } from "@/components/members/types/member";

interface QuickActionExpenseFormProps {
  tenantId?: string;
  members: MemberResponse[];
  currentMember: MemberIdentity | null;
  isMembersLoading: boolean;
  t: (key: string) => string;
  onSuccess: () => void;
  onCancel: () => void;
}

export function QuickActionExpenseForm({
  tenantId,
  members,
  currentMember,
  isMembersLoading,
  t,
  onSuccess,
  onCancel
}: QuickActionExpenseFormProps) {
  return (
    <div className="pb-4">
      {isMembersLoading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-4">
          <Loader2 className="h-8 w-8 animate-spin text-primary opacity-50" />
          <p className="text-xs font-bold text-muted-foreground animate-pulse">Loading members...</p>
        </div>
      ) : (
        <CashOutForm
          tenantId={tenantId || ""}
          members={members}
          onCancel={onCancel}
          onSubmit={async (data) => {
            if (!tenantId) return;
            if (!currentMember) {
              toast.error(t("quickAction.toast.notMember"));
              return;
            }
            await cashOutApi.create(tenantId, data as Parameters<typeof cashOutApi.create>[1]);
            onSuccess();
          }}
          submitLabel={t("quickAction.expense.submit")}
        />
      )}
    </div>
  );
}
