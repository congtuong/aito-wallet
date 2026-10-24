"use client";

import { Copy } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  /** The plaintext PIN. Null keeps the dialog closed. */
  pin: string | null;
  /** The member the PIN belongs to — named in the dialog body. */
  memberName: string;
  onClose: () => void;
}

/** Shows a plaintext PIN once, with a copy button.
 *
 *  The backend never stores or returns the plaintext again, so this is
 *  the only chance to hand it over. Used by the member-create flow
 *  (the PIN comes back with the created member) and the reset-PIN flow.
 */
export function PinRevealDialog({ pin, memberName, onClose }: Props) {
  const { t } = useLocale();

  const copyToClipboard = async () => {
    if (!pin) return;
    try {
      await navigator.clipboard.writeText(pin);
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
    <Dialog
      open={pin != null}
      onOpenChange={(open) => !open && onClose()}
    >
      <DialogContent data-testid="pin-reveal-dialog">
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
            {pin ?? ""}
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
            onClick={onClose}
            data-testid="pin-reveal-done"
          >
            {t("members.resetPin.done")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
