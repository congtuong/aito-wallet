"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { RecurringCashOutForm } from "@/components/RecurringCashOutForm";
import type {
  RecurringCashOutCreate,
  RecurringCashOutUpdate,
} from "@/components/finance/types/recurring";
import type { Translate } from "./translate";

interface RecurringCreateDialogProps {
  t: Translate;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tenantId: string;
  onSubmit: (
    data: RecurringCashOutCreate | RecurringCashOutUpdate,
  ) => Promise<void>;
  onCancel: () => void;
}

export function RecurringCreateDialog({
  t,
  open,
  onOpenChange,
  tenantId,
  onSubmit,
  onCancel,
}: RecurringCreateDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-xl">
        <DialogHeader>
          <DialogTitle>{t("recurring.dialog.createTitle")}</DialogTitle>
          <DialogDescription>{t("recurring.dialog.createSubtitle")}</DialogDescription>
        </DialogHeader>
        <RecurringCashOutForm
          tenantId={tenantId}
          onSubmit={onSubmit}
          onCancel={onCancel}
        />
      </DialogContent>
    </Dialog>
  );
}
