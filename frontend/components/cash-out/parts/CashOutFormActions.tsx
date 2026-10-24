import { Button } from "@/components/members/ui/button";
import { Loader2 } from "lucide-react";
import type { FormTranslator } from "@/components/forms/parts/form-translator";

interface CashOutFormActionsProps {
  isSubmitting: boolean;
  submitLabel: string;
  onCancel: () => void;
  t: FormTranslator;
}

/** Form footer — the submit and cancel buttons. */
export function CashOutFormActions({
  isSubmitting,
  submitLabel,
  onCancel,
  t,
}: CashOutFormActionsProps) {
  return (
    <div className="flex gap-4">
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
        {isSubmitting ? t("cashOut.form.saving") : submitLabel}
      </Button>
      <Button
        type="button"
        variant="outline"
        onClick={onCancel}
        disabled={isSubmitting}
      >
        {t("cashOut.form.cancel")}
      </Button>
    </div>
  );
}
