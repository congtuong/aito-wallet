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
  /** The member's phone number — their identifier at the group portal.
   *  Shown next to the PIN so the admin can hand both over without
   *  leaving the dialog. */
  memberPhone?: string | null;
  /** The member's email — the alternate identifier when it has no phone. */
  memberEmail?: string | null;
  /** The member the PIN belongs to — named in the dialog body. */
  memberName: string;
  onClose: () => void;
}

/** Shows a plaintext PIN once, with a copy button.
 *
 *  The backend never stores or returns the plaintext again, so this is
 *  the only chance to hand it over. Used by the member-create flow
 *  (the PIN comes back with the created member) and the reset-PIN flow.
 *
 *  The member's phone number rides along in the same dialog: the admin
 *  needs both to let someone into the portal — the phone identifies
 *  them, the PIN proves it is them — and showing them together saves a
 *  round trip to the members list.
 */
export function PinRevealDialog({
  pin,
  memberPhone,
  memberEmail,
  memberName,
  onClose,
}: Props) {
  const { t } = useLocale();

  const copyToClipboard = async (value: string, testId: string) => {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      toast.success(t("members.resetPin.copied"));
    } catch {
      // Some browsers block clipboard access without a user gesture.
      // Fall back to selecting the code so the admin can copy manually.
      const el = document.querySelector<HTMLElement>(
        `[data-testid="${testId}"]`,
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

  const hasPin = pin != null && pin !== "";
  const hasPhone = memberPhone != null && memberPhone !== "";
  const hasEmail = memberEmail != null && memberEmail !== "";

  return (
    <Dialog
      open={hasPin || hasPhone || hasEmail}
      onOpenChange={(open) => !open && onClose()}
    >
      <DialogContent data-testid="pin-reveal-dialog">
        <DialogHeader>
          <DialogTitle>
            {hasPin
              ? t("members.resetPin.successTitle")
              : hasPhone
                ? t("members.memberPhone.title")
                : t("members.memberEmail.title")}
          </DialogTitle>
          <DialogDescription>
            {hasPin
              ? t("members.resetPin.successBody", { name: memberName })
              : hasPhone
                ? t("members.memberPhone.body", { name: memberName })
                : t("members.memberEmail.body", { name: memberName })}
          </DialogDescription>
        </DialogHeader>
        {hasPin ? (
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
              onClick={() => copyToClipboard(pin ?? "", "new-pin")}
              data-testid="copy-new-pin"
              title={t("members.resetPin.copy")}
              aria-label={t("members.resetPin.copy")}
            >
              <Copy className="h-4 w-4" />
            </Button>
          </div>
        ) : null}
        {hasPhone ? (
          <div className="space-y-2 my-4">
            <p className="text-xs font-medium text-muted-foreground">
              {t("members.memberPhone.title")}
            </p>
            <div className="flex items-center gap-3">
              <code
                data-testid="new-member-phone"
                className="font-mono text-2xl font-semibold px-4 py-3 rounded-xl bg-primary/5 border border-primary/10"
              >
                {memberPhone}
              </code>
              <Button
                variant="outline"
                size="icon"
                onClick={() => copyToClipboard(memberPhone, "new-member-phone")}
                data-testid="copy-member-phone"
                title={t("members.memberPhone.copy")}
                aria-label={t("members.memberPhone.copy")}
              >
                <Copy className="h-4 w-4" />
              </Button>
            </div>
          </div>
        ) : null}
        {hasEmail ? (
          <div className="space-y-2 my-4">
            <p className="text-xs font-medium text-muted-foreground">
              {t("members.memberEmail.title")}
            </p>
            <div className="flex items-center gap-3">
              <code
                data-testid="new-member-email"
                className="font-mono text-lg font-semibold px-4 py-3 rounded-xl bg-primary/5 border border-primary/10 break-all"
              >
                {memberEmail}
              </code>
              <Button
                variant="outline"
                size="icon"
                onClick={() => copyToClipboard(memberEmail ?? "", "new-member-email")}
                data-testid="copy-member-email"
                title={t("members.memberEmail.copy")}
                aria-label={t("members.memberEmail.copy")}
              >
                <Copy className="h-4 w-4" />
              </Button>
            </div>
          </div>
        ) : null}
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
