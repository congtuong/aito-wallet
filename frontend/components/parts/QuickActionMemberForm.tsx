"use client";

import { MemberForm } from "@/components/MemberForm";
import { memberApi } from "@/components/members/api/member";

interface QuickActionMemberFormProps {
  tenantId?: string;
  t: (key: string) => string;
  onSuccess: () => void;
  onCancel: () => void;
  /** The caller's role, so the form only offers roles they may grant. */
  actorRole?: string | null;
}

export function QuickActionMemberForm({
  tenantId,
  t,
  onSuccess,
  onCancel,
  actorRole,
}: QuickActionMemberFormProps) {
  return (
    <div className="py-2 pb-6">
      <MemberForm
        initialData={{ name: "", role: "member" }}
        title={t("quickAction.member.formTitle")}
        submitLabel={t("quickAction.member.submit")}
        actorRole={actorRole}
        onCancel={onCancel}
        onSubmit={async (data) => {
          if (!tenantId) return;
          await memberApi.create(tenantId, data as Parameters<typeof memberApi.create>[1]);
          onSuccess();
        }}
      />
    </div>
  );
}
