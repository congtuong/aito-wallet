"use client";

import { Loader2, type LucideIcon } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";

interface MemberActionDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  confirmLabel: string;
  cancelLabel?: string;
  onConfirm: () => void | Promise<void>;
  isPending?: boolean;
  /**
   * Disables the confirm button when prerequisites aren't met (e.g. a
   * selection gate). Combined with `isPending` for the final disable state.
   */
  confirmDisabled?: boolean;
  tone?: "default" | "destructive";
  icon?: LucideIcon;
  children?: React.ReactNode;
}

/**
 * Shared shell for member-action confirmation dialogs (restore, merge, etc.).
 * Wraps the Base UI Dialog primitives with a title/description header
 * (optional icon), a children slot for body content (preview rows, form
 * fields, warnings), and a footer with cancel + confirm buttons. The
 * confirm button adopts destructive styling when `tone="destructive"`.
 */
export function MemberActionDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel,
  cancelLabel,
  onConfirm,
  isPending = false,
  confirmDisabled = false,
  tone = "default",
  icon: Icon,
  children,
}: MemberActionDialogProps) {
  const { t } = useLocale();
  const resolvedCancelLabel = cancelLabel ?? t("common.cancel");
  const confirmIsDisabled = isPending || confirmDisabled;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="rounded-xl border-border">
        <DialogHeader>
          <DialogTitle className="text-base font-semibold flex items-center gap-2">
            {Icon ? <Icon className="h-4 w-4 text-primary" /> : null}
            {title}
          </DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>

        {children}

        <DialogFooter className="gap-2">
          <Button
            variant="outline"
            className="h-9 rounded-md"
            onClick={() => onOpenChange(false)}
            disabled={isPending}
          >
            {resolvedCancelLabel}
          </Button>
          <Button
            variant={tone === "destructive" ? "destructive" : "default"}
            className="h-9 rounded-md"
            onClick={() => {
              void onConfirm();
            }}
            disabled={confirmIsDisabled}
          >
            {isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : null}
            {confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
