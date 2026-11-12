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
  /** The caller's role, so the form only offers roles they may grant. */
  actorRole?: string | null;
}

// Slide-over body for creating a member. Thin wrapper over `MemberForm`
// that owns the create call. Mirrors `MemberEditForm` so the create/edit
// UX stays symmetric (same panel chrome, same submit/cancel contract).
export function CreateMemberForm({
  tenantId,
  onCreated,
  onClose,
  actorRole,
}: Props) {
  const { t } = useLocale();
  // A member created without an account authenticates with a PIN. The
  // backend returns it exactly once, so the form has to show it before
  // the list refreshes — otherwise the admin loses the only credential.
  const [revealedPin, setRevealedPin] = useState<string | null>(null);
  // The member's phone comes back with the created member too. It is the
  // identifier the member types on the PIN page, so the admin needs it
  // in the same breath as the PIN.
  const [revealedPhone, setRevealedPhone] = useState<string | null>(null);
  const [revealedEmail, setRevealedEmail] = useState<string | null>(null);
  const [createdName, setCreatedName] = useState("");

  const handleSubmit = async (data: MemberCreate) => {
    const created = await memberApi.create(tenantId, data);
    // The PIN is the only secret handed over once — the dialog exists to
    // show it before the list refreshes.
    if (created?.pin) {
      setRevealedPin(created.pin ?? null);
      setRevealedPhone(created.phone ?? null);
      setRevealedEmail(created.email ?? null);
      setCreatedName(created.name);
      return;
    }
    onCreated();
  };

  return (
    <>
      <MemberForm
        initialData={{ name: "", phone: "", email: "", role: "member" }}
        eyebrow={t("members.title")}
        title={t("members.new.title")}
        subtitle={t("members.new.subtitle")}
        submitLabel={t("members.form.create")}
        actorRole={actorRole}
        onSubmit={(data) => handleSubmit(data as MemberCreate)}
        onCancel={onClose}
      />
      <PinRevealDialog
        pin={revealedPin}
        memberPhone={revealedPhone}
        memberEmail={revealedEmail}
        memberName={createdName}
        onClose={() => {
          setRevealedPin(null);
          setRevealedPhone(null);
          setRevealedEmail(null);
          onCreated();
        }}
      />
    </>
  );
}
