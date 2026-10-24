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
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
} from "@/components/finance/types/recurring";
import type { Translate } from "./translate";

interface RecurringEditDialogProps {
  t: Translate;
  open: boolean;
  onClose: () => void;
  tenantId: string;
  editing: RecurringCashOutResponse | null;
  onSubmit: (
    data: RecurringCashOutCreate | RecurringCashOutUpdate,
  ) => Promise<void>;
}

export function RecurringEditDialog({
  t,
  open,
  onClose,
  tenantId,
  editing,
  onSubmit,
}: RecurringEditDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) onClose();
      }}
    >
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-xl">
        <DialogHeader>
          <DialogTitle>{t("recurring.edit.title")}</DialogTitle>
          <DialogDescription>{t("recurring.edit.subtitle")}</DialogDescription>
        </DialogHeader>
        {editing && (
          <RecurringCashOutForm
            tenantId={tenantId}
            initialData={editing}
            onSubmit={onSubmit}
            onCancel={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
