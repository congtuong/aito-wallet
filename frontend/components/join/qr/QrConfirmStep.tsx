"use client";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useLocale } from "@/lib/locale-context";
import type { JoinGhostMatch } from "@/lib/types";

interface QrConfirmStepProps {
  match: JoinGhostMatch;
  onConfirm: () => void;
  onCancel: () => void;
}

export function QrConfirmStep({
  match,
  onConfirm,
  onCancel,
}: QrConfirmStepProps) {
  const { t } = useLocale();
  return (
    <div className="space-y-4">
      <p className="text-sm text-center text-muted-foreground">
        {t("join.qr.confirmTitle")}
      </p>
      <Card>
        <CardContent className="p-4 space-y-1 text-center">
          <p className="font-heading font-bold text-lg">{match.name}</p>
          <p className="text-sm text-muted-foreground">{match.tenant_name}</p>
        </CardContent>
      </Card>
      <div className="flex gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={onCancel}
          className="flex-1"
        >
          {t("join.qr.confirmNo")}
        </Button>
        <Button type="button" onClick={onConfirm} className="flex-1">
          {t("join.qr.confirmYes")}
        </Button>
      </div>
    </div>
  );
}