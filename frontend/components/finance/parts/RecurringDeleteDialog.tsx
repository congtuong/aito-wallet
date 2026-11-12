"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Button } from "@/components/members/ui/button";
import type { Translate } from "./translate";

interface RecurringDeleteDialogProps {
  t: Translate;
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  busy?: boolean;
}

export function RecurringDeleteDialog({
  t,
  open,
  onClose,
  onConfirm,
  busy = false,
}: RecurringDeleteDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) onClose();
      }}
    >
      <DialogContent className="rounded-xl">
        <DialogHeader>
          <DialogTitle>{t("recurring.confirm.deleteTitle")}</DialogTitle>
          <DialogDescription>{t("recurring.confirm.delete")}</DialogDescription>
        </DialogHeader>
        <DialogFooter className="gap-2">
          <Button variant="outline" className="rounded-md" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button
            variant="destructive"
            className="rounded-md"
            disabled={busy}
            onClick={onConfirm}
          >
            {t("recurring.action.delete")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
