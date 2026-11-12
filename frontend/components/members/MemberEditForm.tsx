"use client";
import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { MemberForm } from "@/components/MemberForm";
import { memberApi } from "@/components/members/api/member";
import type { MemberResponse, MemberUpdate } from "@/components/members/types/member";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  tenantId: string;
  memberId: string;
  onSaved: () => void;
  onClose: () => void;
  /** The caller's role, so the form only offers roles they may grant. */
  actorRole?: string | null;
}

// Slide-over body for editing a member. Loads the member, renders the form,
// saves via API, then notifies parent to refresh + close.
export function MemberEditForm({
  tenantId,
  memberId,
  onSaved,
  onClose,
  actorRole,
}: Props) {
  const { t } = useLocale();
  const [member, setMember] = useState<MemberResponse | null | undefined>(
    undefined,
  );

  useEffect(() => {
    let cancelled = false;
    memberApi
      .getById(tenantId, memberId)
      .then((found) => {
        if (!cancelled) setMember(found);
      })
      .catch(() => {
        if (!cancelled) setMember(null);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId, memberId]);

  if (member === undefined) {
    return (
      <div className="flex items-center justify-center py-10">
        <p className="text-sm text-muted-foreground">{t("common.loading")}</p>
      </div>
    );
  }

  if (member === null) {
    return (
      <div className="space-y-4 text-center py-10">
        <div className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-destructive/5 text-destructive">
          <ShieldCheck className="h-6 w-6" />
        </div>
        <h3 className="text-lg font-semibold">{t("members.edit.notFound")}</h3>
        <p className="text-sm text-muted-foreground">
          {t("members.edit.notFoundDesc")}
        </p>
        <Button variant="outline" onClick={onClose}>
          {t("common.close")}
        </Button>
      </div>
    );
  }

  const handleSubmit = async (data: MemberUpdate) => {
    await memberApi.update(tenantId, memberId, data);
    onSaved();
  };

  return (
    <MemberForm
      initialData={{
        name: member.name,
        phone: member.phone ?? "",
        email: member.email ?? "",
        role: member.role,
      }}
      eyebrow={t("members.title")}
      title={t("members.form.info")}
      subtitle={t("members.edit.subtitle")}
      submitLabel={t("members.form.save")}
      actorRole={actorRole}
      onSubmit={(data) => handleSubmit(data as MemberUpdate)}
      onCancel={onClose}
    />
  );
}
