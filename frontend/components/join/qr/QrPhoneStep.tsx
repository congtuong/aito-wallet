"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { joinApi } from "@/lib/api";
import type { JoinGhostMatch } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";

interface QrPhoneStepProps {
  shareToken: string;
  tenantId: string;
  onMatches: (matches: JoinGhostMatch[]) => void;
  onError: (msg: string) => void;
}

export function QrPhoneStep({
  shareToken,
  tenantId,
  onMatches,
  onError,
}: QrPhoneStepProps) {
  const { t } = useLocale();
  const [phone, setPhone] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!phone.trim()) {
      onError(t("join.qr.phoneRequired"));
      return;
    }
    setIsLoading(true);
    try {
      const res = await joinApi.checkPhone(
        { phone: phone.trim() },
        tenantId,
        shareToken,
      );
      onMatches(res.matches);
    } catch (err: unknown) {
      const e = err as { status?: number; message?: string };
      if (e.status === 429) {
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
        <Label htmlFor="qr-phone">{t("join.qr.phoneTitle")}</Label>
        <Input
          id="qr-phone"
          inputMode="tel"
          autoFocus
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="0912345678"
          className="h-11"
          disabled={isLoading}
        />
        <p className="text-xs text-muted-foreground">
          {t("join.qr.phoneHelp")}
        </p>
      </div>
      <Button type="submit" className="w-full h-11" disabled={isLoading}>
        {isLoading ? t("join.qr.checking") : t("join.qr.continue")}
      </Button>
    </form>
  );
}