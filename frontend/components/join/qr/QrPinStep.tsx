"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ArrowLeft } from "lucide-react";
import { joinApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

interface QrPinStepProps {
  shareToken: string;
  tenantId: string;
  memberId: string;
  onVerified: () => void;
  onError: (msg: string) => void;
  onBack: () => void;
}

export function QrPinStep({
  shareToken,
  tenantId,
  memberId,
  onVerified,
  onError,
  onBack,
}: QrPinStepProps) {
  const { t } = useLocale();
  const [pin, setPin] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  function handlePinChange(value: string) {
    setPin(value.replace(/\D/g, "").slice(0, 6));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (pin.length !== 6) {
      onError(t("join.qr.pinInvalid"));
      return;
    }
    setIsLoading(true);
    try {
      await joinApi.verifyPin({ member_id: memberId, pin }, tenantId, shareToken);
      onVerified();
    } catch (err: unknown) {
      const e = err as { status?: number; message?: string };
      if (e.status === 401) {
        onError(t("join.qr.pinWrong"));
      } else if (e.status === 429) {
        onError(t("join.qr.error.rateLimit"));
      } else {
        onError(e.message || t("join.qr.error.generic"));
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="qr-pin" className="flex justify-between">
          <span>{t("join.qr.pinTitle")}</span>
          <span className="text-xs text-muted-foreground font-mono">
            {pin.length}/6
          </span>
        </Label>
        <Input
          id="qr-pin"
          type="password"
          inputMode="numeric"
          maxLength={6}
          autoFocus
          value={pin}
          onChange={(e) => handlePinChange(e.target.value)}
          className="font-mono text-center text-2xl tracking-[1em] h-12"
          disabled={isLoading}
        />
        <p className="text-xs text-muted-foreground">
          {t("join.qr.pinHelp")}
        </p>
      </div>
      <div className="flex gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={onBack}
          className="flex-1"
          disabled={isLoading}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          {t("join.qr.back")}
        </Button>
        <Button
          type="submit"
          className="flex-1"
          disabled={isLoading || pin.length !== 6}
        >
          {isLoading ? t("join.qr.checking") : t("join.qr.continue")}
        </Button>
      </div>
    </form>
  );
}
