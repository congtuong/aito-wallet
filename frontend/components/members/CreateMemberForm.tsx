"use client";

import { useState } from "react";

import { MemberForm } from "@/components/MemberForm";
import { PinRevealDialog } from "@/components/members/PinRevealDialog";
import { memberApi } from "@/lib/api";
import type { MemberCreate } from "@/components/members/types/member";
import { useLocale } from "@/components/members/context/locale-context";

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
  // A member created without an account authenticates with a PIN. The
  // backend returns it exactly once, so the form has to show it before
  // the list refreshes — otherwise the admin loses the only credential.
  const [revealedPin, setRevealedPin] = useState<string | null>(null);
  const [createdName, setCreatedName] = useState("");

  const handleSubmit = async (data: MemberCreate) => {
    const created = await memberApi.create(tenantId, data);
    if (created?.pin) {
      setRevealedPin(created.pin);
      setCreatedName(created.name);
      return;
    }
    onCreated();
  };

  return (
    <>
      <MemberForm
        initialData={{ name: "", phone: "", role: "member" }}
        title={t("members.new.title")}
        submitLabel={t("members.form.create")}
        onSubmit={(data) => handleSubmit(data as MemberCreate)}
        onCancel={onClose}
      />
      <PinRevealDialog
        pin={revealedPin}
        memberName={createdName}
        onClose={() => {
          setRevealedPin(null);
          onCreated();
        }}
      />
    </>
  );
}
