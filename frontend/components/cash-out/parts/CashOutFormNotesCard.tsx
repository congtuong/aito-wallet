import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Label } from "@/components/settings/ui/label";
import { Textarea } from "@/components/events/ui/textarea";
import type { FormTranslator } from "@/components/forms/parts/form-translator";

interface CashOutFormNotesCardProps {
  notes: string;
  onNotesChange: (value: string) => void;
  t: FormTranslator;
}

/** Notes card of the cash-out form — the free-text note. */
export function CashOutFormNotesCard({
  notes,
  onNotesChange,
  t,
}: CashOutFormNotesCardProps) {
  return (
    <Card className="bg-card">
      <CardHeader>
        <CardTitle className="text-foreground">{t("cashOut.form.notes")}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-2">
          <Label htmlFor="notes" className="text-foreground">{t("cashOut.form.notesLabel")}</Label>
          <Textarea
            id="notes"
            placeholder={t("cashOut.form.notesPlaceholder")}
            value={notes}
            onChange={(e) => onNotesChange(e.target.value)}
            rows={3}
            className="bg-background"
          />
        </div>
      </CardContent>
    </Card>
  );
}
