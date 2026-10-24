"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Copy } from "lucide-react";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";
import { Separator } from "@/components/settings/ui/separator";
import { tenantApi } from "@/components/settings/api/tenant";
import { useLocale } from "@/components/members/context/locale-context";
import type { TenantResponse } from "@/components/settings/types/tenant";

import { QrCard } from "./QrCard";

interface GroupInfoFormProps {
  tenant: TenantResponse;
  tenantId: string;
  onNameUpdate: (newName: string) => void;
}

export function GroupInfoForm({
  tenant,
  tenantId,
  onNameUpdate,
}: GroupInfoFormProps) {
  const { t } = useLocale();
  const [name, setName] = useState(tenant.name);
  const [isSaving, setIsSaving] = useState(false);

  async function handleUpdateName() {
    if (!name.trim()) {
      toast.error(t("settings.toast.nameEmpty"));
      return;
    }

    try {
      setIsSaving(true);
      await tenantApi.update(tenantId, { name });
      onNameUpdate(name);
      toast.success(t("settings.toast.nameUpdated"));
    } catch (error) {
      console.error("Failed to update tenant name:", error);
      toast.error(t("settings.toast.nameUpdateFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleCopyInviteCode() {
    if (!tenant.invite_code) return;

    try {
      await navigator.clipboard.writeText(tenant.invite_code);
      toast.success(t("settings.toast.inviteCopied"));
    } catch (error) {
      console.error("Failed to copy invite code:", error);
      toast.error(t("settings.toast.inviteCopyFailed"));
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="name">{t("settings.group.name")}</Label>
        <div className="flex gap-2">
          <Input
            id="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("settings.group.namePlaceholder")}
          />
          <Button onClick={handleUpdateName} disabled={isSaving}>
            {isSaving ? t("settings.common.saving") : t("settings.common.save")}
          </Button>
        </div>
      </div>

      <Separator />

      <div className="space-y-2">
        <Label htmlFor="inviteCode">{t("settings.group.inviteCode")}</Label>
        <div className="flex gap-2">
          <Input id="inviteCode" value={tenant.invite_code || ""} readOnly className="font-mono" />
          <Button
            onClick={handleCopyInviteCode}
            variant="outline"
            aria-label="Copy invite code"
            title="Copy invite code"
          >
            <Copy className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">
          {t("settings.group.inviteHelp")}
        </p>
      </div>

      <Separator />

      <QrCard tenantId={tenantId} tenantName={tenant.name} />
    </div>
  );
}
