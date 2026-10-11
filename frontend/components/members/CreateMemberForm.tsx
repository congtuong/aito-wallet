"use client";

import { MemberForm } from "@/components/MemberForm";
import { memberApi } from "@/lib/api";
import type { MemberCreate } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";

interface Props {
  tenantId: string;
  onCreated: () => void;
  onClose: () => void;
}

// Slide-over body for creating a member. Thin wrapper over `MemberForm`
// that owns the create call. Mirrors `MemberEditForm` so the create/edit
// UX stays symmetric (same panel chrome, same submit/cancel contract).
export function CreateMemberForm({ tenantId, onCreated, onClose }: Props) {
  const { t } = useLocale();

  const handleSubmit = async (data: MemberCreate) => {
    await memberApi.create(tenantId, data);
    onCreated();
  };

  return (
    <MemberForm
      initialData={{ name: "", phone: "", role: "member" }}
      title={t("members.new.title")}
      submitLabel={t("members.form.create")}
      onSubmit={(data) => handleSubmit(data as MemberCreate)}
      onCancel={onClose}
    />
  );
}