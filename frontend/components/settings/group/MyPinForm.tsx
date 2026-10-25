"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { PinInput } from "@/components/settings/ui/pin-input";
import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import { memberApi } from "@/components/members/api/member";
import { useLocale } from "@/components/members/context/locale-context";

interface MyPinFormProps {
  tenantId: string;
  /** True when the caller already has a PIN — then the current one is
   *  required to change it. */
  hasPin: boolean;
  /** Called after a successful change so the caller can refresh the
   *  member list (the card's summary follows the new state). */
  onChanged?: () => void | Promise<void>;
}

/** The backend's refusal codes for changing an existing PIN. */
const CURRENT_PIN_REQUIRED = "current_pin_required";
const INVALID_CURRENT_PIN = "invalid_current_pin";

/**
 * The backend's `detail` for a failed request. `ApiError` carries the
 * detail as its message, so the refusal codes above come through here.
 */
function pinErrorDetail(error: unknown): string {
  if (!error || typeof error !== "object" || !("message" in error)) return "";
  const { message } = error;
  return typeof message === "string" ? message.trim() : "";
}

/**
 * The member's own sign-in PIN: the PIN they type at the group's shared
 * link together with their phone number.
 *
 * Setting it for the first time needs nothing but the new PIN. Changing
 * an existing PIN needs the current one — the backend refuses without it
 * (`current_pin_required`) and refuses a wrong one (`invalid_current_pin`).
 */
export function MyPinForm({ tenantId, hasPin, onChanged }: MyPinFormProps) {
  const { t } = useLocale();
  const [pin, setPin] = useState("");
  const [currentPin, setCurrentPin] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  // The current PIN is asked for as soon as we know the member has one.
  // The backend can also tell us so (a stale local state), which flips
  // this on mid-form.
  const [needsCurrentPin, setNeedsCurrentPin] = useState(hasPin);
  useEffect(() => {
    setNeedsCurrentPin((previous) => previous || hasPin);
  }, [hasPin]);

  async function handleSave() {
    // Six digits is the only shape a PIN takes — checked here so the
    // backend never has to answer for it.
    if (!/^\d{6}$/.test(pin)) {
      setError(t("settings.myPin.invalidFormat"));
      return;
    }
    if (needsCurrentPin && !currentPin) {
      setError(t("settings.myPin.currentRequired"));
      return;
    }
    if (needsCurrentPin && !/^\d{6}$/.test(currentPin)) {
      setError(t("settings.myPin.invalidFormat"));
      return;
    }

    setError(null);
    setIsSaving(true);
    try {
      await memberApi.setMyPin(
        tenantId,
        pin,
        needsCurrentPin ? currentPin : undefined,
      );
      setPin("");
      setCurrentPin("");
      toast.success(t("settings.myPin.saved"));
      await onChanged?.();
    } catch (err) {
      const detail = pinErrorDetail(err);
      if (detail.includes(CURRENT_PIN_REQUIRED)) {
        // The member does have a PIN after all — ask for the current one.
        setNeedsCurrentPin(true);
        setError(t("settings.myPin.currentRequired"));
      } else if (detail.includes(INVALID_CURRENT_PIN)) {
        setError(t("settings.myPin.invalidCurrent"));
      } else {
        setError(t("settings.myPin.saveFailed"));
        toast.error(t("settings.myPin.saveFailed"));
      }
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      {needsCurrentPin && (
        <div className="space-y-3">
          <Label htmlFor="myCurrentPin">
            {t("settings.myPin.currentLabel")}
          </Label>
          <PinInput
            id="myCurrentPin"
            value={currentPin}
            onValueChange={setCurrentPin}
            placeholder="••••••"
            autoComplete="off"
            className="h-12 w-full max-w-[260px] font-mono text-center text-xl tracking-[0.45em] sm:flex-1"
          />
        </div>
      )}

      <div className="space-y-3">
        <Label htmlFor="myPin">{t("settings.myPin.newLabel")}</Label>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <PinInput
            id="myPin"
            value={pin}
            onValueChange={setPin}
            placeholder="••••••"
            autoComplete="off"
            className="h-12 w-full max-w-[260px] font-mono text-center text-xl tracking-[0.45em] sm:flex-1"
          />
          <Button
            onClick={handleSave}
            disabled={isSaving}
            className="sm:w-auto"
            data-testid="my-pin-save"
          >
            {isSaving ? t("settings.common.saving") : t("settings.myPin.save")}
          </Button>
        </div>
      </div>

      {error && (
        <p
          role="alert"
          data-testid="my-pin-error"
          className="text-sm font-medium text-destructive"
        >
          {error}
        </p>
      )}
    </div>
  );
}
