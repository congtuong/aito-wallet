"use client";

import type { RefObject } from "react";
import type { ActionType } from "@/components/parts/context/quick-action-context";
import type { MemberResponse } from "@/components/members/types/member";
import { QuickActionExpenseForm } from "@/components/parts/QuickActionExpenseForm";
import { QuickActionTopupForm } from "@/components/parts/QuickActionTopupForm";
import { QuickActionTransferForm } from "@/components/parts/QuickActionTransferForm";
import { QuickActionMemberForm } from "@/components/parts/QuickActionMemberForm";

interface QuickActionFormPanelProps {
  activeAction: ActionType;
  tenantId?: string;
  members: MemberResponse[];
  currentMember: MemberResponse | null;
  isMembersLoading: boolean;
  t: (key: string) => string;
  formsRef: RefObject<HTMLDivElement | null>;
  onSuccess: () => void;
  onCancel: () => void;
}

export function QuickActionFormPanel({
  activeAction,
  tenantId,
  members,
  currentMember,
  isMembersLoading,
  t,
  formsRef,
  onSuccess,
  onCancel
}: QuickActionFormPanelProps) {
  return (
    <div
      ref={formsRef}
      className="max-h-[70vh] overflow-y-auto px-1 opacity-0 translate-y-4"
    >
      {activeAction === "expense" && (
        <QuickActionExpenseForm
          tenantId={tenantId}
          members={members}
          currentMember={currentMember}
          isMembersLoading={isMembersLoading}
          t={t}
          onSuccess={onSuccess}
          onCancel={onCancel}
        />
      )}

      {activeAction === "topup" && (
        <QuickActionTopupForm
          tenantId={tenantId}
          members={members}
          currentMember={currentMember}
          isMembersLoading={isMembersLoading}
          onSuccess={onSuccess}
        />
      )}

      {activeAction === "transfer" && (
        <QuickActionTransferForm
          tenantId={tenantId}
          members={members}
          currentMember={currentMember}
          isMembersLoading={isMembersLoading}
          onSuccess={onSuccess}
        />
      )}

      {activeAction === "member" && (
        <QuickActionMemberForm
          tenantId={tenantId}
          t={t}
          onSuccess={onSuccess}
          onCancel={onCancel}
        />
      )}
    </div>
  );
}
