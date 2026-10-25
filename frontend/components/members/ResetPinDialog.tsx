"use client";

import { useEffect, useState } from "react";
import { Copy, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { ApiError, memberApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";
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
  /** Called after a new PIN was issued, so the list can show the new state. */
  onChanged?: () => void;
}

type Phase = "confirm" | "show";

/** Admin-only: generate a fresh PIN for a member row. Two-step flow:
 *  confirm → POST → success modal with the plaintext PIN + copy btn.
 *
 *  The backend handles role enforcement (403 if caller isn't admin),
 *  so this can be opened for any member — the server is the source of
 *  truth for authorization.
 *
 *  It lives above the member list, not inside a row: a row disappears
 *  when the search filters it out, and a dialog inside it would vanish
 *  with the row — mid-confirmation, in the user's face.
 */
export function ResetPinDialog({
  tenantId,
  memberId,
  memberName,
  onClose,
  onChanged,
}: Props) {
  const { t } = useLocale();
  const [phase, setPhase] = useState<Phase>("confirm");
  const [submitting, setSubmitting] = useState(false);
  const [newPin, setNewPin] = useState<string | null>(null);

  // A new member means a new confirmation: never carry the old PIN over.
  useEffect(() => {
    setPhase("confirm");
    setNewPin(null);
  }, [memberId]);

  const close = () => {
    onClose();
  };

  const handleReset = async () => {
    setSubmitting(true);
    try {
      const result = await memberApi.resetPin(tenantId, memberId);
      setNewPin(result.pin);
      setPhase("show");
      onChanged?.();
    } catch (error) {
      // The backend discriminates by status; surface the message we
      // already extracted in ``getApiErrorMessage``.
      const message =
        error instanceof ApiError
          ? error.message
          : t("members.resetPin.error");
      toast.error(message);
    } finally {
      setSubmitting(false);
    }
  };

  const copyToClipboard = async () => {
    if (!newPin) return;
    try {
      await navigator.clipboard.writeText(newPin);
      toast.success(t("members.resetPin.copied"));
    } catch {
      // Some browsers block clipboard access without a user gesture.
      // Fall back to selecting the code so the admin can copy manually.
      const el = document.querySelector<HTMLElement>(
        "[data-testid=\"new-pin\"]",
      );
      if (el) {
        const range = document.createRange();
        range.selectNodeContents(el);
        const sel = window.getSelection();
        sel?.removeAllRanges();
        sel?.addRange(range);
      }
    }
  };

  return (
    <>
      <Dialog
        open={phase === "confirm"}
        onOpenChange={(open) => !open && close()}
      >
        <DialogContent data-testid="reset-pin-confirm-dialog">
          <DialogHeader>
            <DialogTitle>{t("members.resetPin.confirmTitle")}</DialogTitle>
            <DialogDescription>
              {t("members.resetPin.confirmBody", { name: memberName })}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="ghost"
              onClick={close}
              disabled={submitting}
              data-testid="reset-pin-cancel"
            >
              {t("members.resetPin.cancel")}
            </Button>
            <Button
              onClick={handleReset}
              disabled={submitting}
              data-testid="reset-pin-confirm"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                t("members.resetPin.confirmAction")
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={phase === "show"} onOpenChange={(open) => !open && close()}>
        <DialogContent data-testid="reset-pin-success-dialog">
          <DialogHeader>
            <DialogTitle>{t("members.resetPin.successTitle")}</DialogTitle>
            <DialogDescription>
              {t("members.resetPin.successBody", { name: memberName })}
            </DialogDescription>
          </DialogHeader>
          <div className="flex items-center gap-3 my-4">
            <code
              data-testid="new-pin"
              className="font-mono text-3xl font-bold tracking-[0.4em] px-4 py-3 rounded-xl bg-primary/5 border border-primary/10"
            >
              {newPin ?? ""}
            </code>
            <Button
              variant="outline"
              size="icon"
              onClick={copyToClipboard}
              data-testid="copy-new-pin"
              title={t("members.resetPin.copy")}
              aria-label={t("members.resetPin.copy")}
            >
              <Copy className="h-4 w-4" />
            </Button>
          </div>
          <DialogFooter>
            <Button
              variant="ghost"
              onClick={close}
              data-testid="reset-pin-done"
            >
              {t("members.resetPin.done")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
