"use client";

import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";
import type { JoinGhostMatch } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";

interface QrTenantPickerStepProps {
  matches: JoinGhostMatch[];
  onPick: (match: JoinGhostMatch) => void;
  onBack: () => void;
}

export function QrTenantPickerStep({
  matches,
  onPick,
  onBack,
}: QrTenantPickerStepProps) {
  const { t } = useLocale();
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        {t("join.qr.tenantHelp")}
      </p>
      <ul className="space-y-2">
        {matches.map((m) => (
          <li key={m.member_id}>
            <button
              type="button"
              onClick={() => onPick(m)}
              className="w-full text-left rounded-xl border p-3 hover:bg-muted/40 transition-colors"
            >
              <p className="font-medium">{m.name}</p>
              <p className="text-xs text-muted-foreground">
                {m.tenant_name} ·{" "}
                {m.has_pin
                  ? t("join.qr.tenantPinProtected")
                  : t("join.qr.tenantNoPin")}
              </p>
            </button>
          </li>
        ))}
      </ul>
      <Button
        type="button"
        variant="outline"
        className="w-full"
        onClick={onBack}
      >
        <ArrowLeft className="mr-2 h-4 w-4" />
        {t("join.qr.back")}
      </Button>
    </div>
  );
}