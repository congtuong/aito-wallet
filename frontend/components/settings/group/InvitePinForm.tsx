"use client";

import { useState } from "react";
import { toast } from "sonner";
import { PinInput } from "@/components/settings/ui/pin-input";
import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import { tenantApi } from "@/components/settings/api/tenant";
import { useLocale } from "@/components/members/context/locale-context";
import type { TenantResponse } from "@/components/settings/types/tenant";

interface InvitePinFormProps {
  tenant: TenantResponse;
  tenantId: string;
  onPinUpdate: (updatedTenant: TenantResponse) => void;
}

export function InvitePinForm({
  tenant,
  tenantId,
  onPinUpdate,
}: InvitePinFormProps) {
  const { t } = useLocale();
  const [invitePin, setInvitePin] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  async function handleSetPin() {
    if (
      !invitePin.trim() ||
      invitePin.length !== 6 ||
      !/^\d+$/.test(invitePin)
    ) {
      toast.error(t("home.pinHelp"));
      return;
    }

    try {
      setIsSaving(true);
      const updated = await tenantApi.setPin(tenantId, invitePin);
      onPinUpdate(updated);
      setInvitePin("");
      toast.success(t("settings.toast.pinSaved"));
    } catch (error) {
      console.error("Failed to set invite PIN:", error);
      toast.error(t("settings.toast.pinSaveFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleRemovePin() {
    try {
      setIsSaving(true);
      const updated = await tenantApi.removePin(tenantId);
      onPinUpdate(updated);
      toast.success(t("settings.toast.pinRemoved"));
    } catch (error) {
      console.error("Failed to remove invite PIN:", error);
      toast.error(t("settings.toast.pinRemoveFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleResetPin() {
    const randomPin = Math.floor(100000 + Math.random() * 900000).toString();
    try {
      setIsSaving(true);
      const updated = await tenantApi.setPin(tenantId, randomPin);
      onPinUpdate(updated);
      toast.success(
        t("settings.toast.pinResetSuccess", { pin: randomPin }) ||
          `Invite PIN reset successfully to: ${randomPin}`
      );
    } catch (error) {
      console.error("Failed to reset invite PIN:", error);
      toast.error(
        t("settings.toast.pinResetFailed") || "Failed to reset invite PIN"
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-4 rounded-xl bg-muted/40 border border-muted/50">
        <div className="space-y-1">
          <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            {t("settings.pin.status")}
          </span>
          <div className="text-sm font-medium">
            {tenant.has_pin ? (
              <span className="text-accent font-semibold flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                {t("settings.pin.enabled")}
              </span>
            ) : (
              <span className="text-accent font-semibold flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-amber-500" />
                {t("settings.pin.disabled")}
              </span>
            )}
          </div>
        </div>
        {tenant.has_pin && (
          <div className="flex gap-2 shrink-0">
            <Button onClick={handleResetPin} variant="outline" disabled={isSaving}>
              {t("settings.pin.reset")}
            </Button>
            <Button onClick={handleRemovePin} variant="destructive" disabled={isSaving}>
              {t("settings.pin.remove")}
            </Button>
          </div>
        )}
      </div>

      <div className="space-y-3">
        <Label htmlFor="invitePin">{t("settings.pin.label")}</Label>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <PinInput
            id="invitePin"
            value={invitePin}
            onValueChange={setInvitePin}
            placeholder="••••••"
            className="h-12 w-full max-w-[260px] font-mono text-center text-xl tracking-[0.45em] sm:flex-1"
          />
          <Button
            onClick={handleSetPin}
            disabled={isSaving || invitePin.length !== 6}
            className="sm:w-auto"
          >
            {isSaving ? t("settings.common.saving") : t("settings.pin.save")}
          </Button>
        </div>
      </div>
    </div>
  );
}
