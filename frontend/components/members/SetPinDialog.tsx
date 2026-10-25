"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

import { memberApi } from "@/components/members/api/member";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";
import { PinInput } from "@/components/settings/ui/pin-input";
import { Label } from "@/components/settings/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";

interface Props {
  tenantId: string;
  memberId: string;
  memberName: string;
  /** Called when the dialog closes — for any reason. */
  onClose: () => void;
  /** Called after the PIN was set, so the list can show the new state. */
  onChanged?: () => void;
}

/** True when the request was refused with 403 — the caller is not an
 *  admin, so the action is not theirs to take. */
function isForbidden(error: unknown): boolean {
  if (!error || typeof error !== "object" || !("status" in error)) return false;
  return error.status === 403;
}

/**
 * Admin-only: set a *chosen* six-digit PIN for a member — for the member
 * who asks for a specific code. ``ResetPinDialog`` is the other half: it
 * issues a random one and shows it.
 *
 * The admin types the digits, so there is nothing to reveal afterwards —
 * a success toast is the whole ending.
 *
 * The backend handles role enforcement (403 if the caller isn't admin),
 * so this can be opened for any member — the server is the source of
 * truth for authorization.
 *
 * It lives above the member list, not inside a row: a row disappears
 * when the search filters it out, and a dialog inside it would vanish
 * with the row — mid-edit, in the user's face.
 */
export function SetPinDialog({
  tenantId,
  memberId,
  memberName,
  onClose,
  onChanged,
}: Props) {
  const { t } = useLocale();
  const [open, setOpen] = useState(true);
  const [pin, setPin] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // A new member means a new PIN: never carry the previous digits over.
  useEffect(() => {
    setPin("");
    setOpen(true);
  }, [memberId]);

  const close = () => {
    setOpen(false);
    onClose();
  };

  const handleSetPin = async () => {
    if (!/^\d{6}$/.test(pin)) {
      toast.error(t("members.setPin.invalid"));
      return;
    }

    setSubmitting(true);
    try {
      await memberApi.setMemberPin(tenantId, memberId, pin);
      toast.success(t("members.setPin.success", { name: memberName }));
      setPin("");
      close();
      onChanged?.();
    } catch (error) {
      toast.error(
        isForbidden(error)
          ? t("members.setPin.forbidden")
          : t("members.setPin.error"),
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(next) => !next && close()}>
      <DialogContent data-testid="set-pin-dialog">
        <DialogHeader>
          <DialogTitle>{t("members.setPin.title")}</DialogTitle>
          <DialogDescription>
            {t("members.setPin.body", { name: memberName })}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-2 my-4">
          <Label htmlFor={`set-pin-input-${memberId}`}>
            {t("members.setPin.label")}
          </Label>
          <PinInput
            id={`set-pin-input-${memberId}`}
            value={pin}
            onValueChange={setPin}
            placeholder="••••••"
            autoComplete="off"
            className="h-12 w-full max-w-[260px] font-mono text-center text-xl tracking-[0.45em]"
          />
        </div>

        <DialogFooter>
          <Button
            variant="ghost"
            onClick={close}
            disabled={submitting}
            data-testid="set-pin-cancel"
          >
            {t("members.setPin.cancel")}
          </Button>
          <Button
            onClick={handleSetPin}
            disabled={submitting || pin.length !== 6}
            data-testid="set-pin-confirm"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              t("members.setPin.confirm")
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
