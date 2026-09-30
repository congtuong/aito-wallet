"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ArrowLeft } from "lucide-react";
import { joinApi } from "@/lib/api";
import type { AuthResponse } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";

interface QrEmailStepProps {
  shareToken: string;
  tenantId: string;
  memberId: string;
  requiresPin: boolean;
  pinVerified: boolean;
  onSuccess: (resp: AuthResponse) => void | Promise<void>;
  onError: (msg: string) => void;
  onBack: () => void;
}

export function QrEmailStep({
  shareToken,
  tenantId,
  memberId,
  requiresPin,
  pinVerified,
  onSuccess,
  onError,
  onBack,
}: QrEmailStepProps) {
  const { t } = useLocale();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [pin, setPin] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  // If backend requires PIN but the user skipped the PIN step, force them
  // to provide one here (defense in depth — verify-pin should have run
  // first, but the claim endpoint re-checks).
  const pinNeeded = requiresPin || pinVerified;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!email || !password || !name) {
      onError(t("join.qr.required"));
      return;
    }
    if (password.length < 8) {
      onError(t("join.qr.passwordMin"));
      return;
    }
    if (pinNeeded && pin.length !== 6) {
      onError(t("join.qr.pinInvalid"));
      return;
    }
    setIsLoading(true);
    try {
      const resp = await joinApi.claim(
        {
          member_id: memberId,
          email,
          password,
          name,
          pin: pinNeeded ? pin : undefined,
        },
        tenantId,
        shareToken,
      );
      await onSuccess(resp);
    } catch (err: unknown) {
      const e = err as { status?: number; message?: string };
      if (e.status === 409) {
        onError(t("join.qr.emailConflict"));
      } else if (e.status === 401) {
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
      <p className="text-sm text-muted-foreground">
        {t("join.qr.emailHelp")}
      </p>

      <div className="space-y-2">
        <Label htmlFor="qr-email-name">{t("join.qr.name")}</Label>
        <Input
          id="qr-email-name"
          autoFocus
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={isLoading}
          className="h-11"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="qr-email-email">{t("join.qr.email")}</Label>
        <Input
          id="qr-email-email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          disabled={isLoading}
          placeholder="you@example.com"
          className="h-11"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="qr-email-password">{t("join.qr.password")}</Label>
        <Input
          id="qr-email-password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={isLoading}
          className="h-11"
        />
        <p className="text-xs text-muted-foreground">
          {t("join.qr.passwordHelp")}
        </p>
      </div>

      {pinNeeded && (
        <div className="space-y-2">
          <Label htmlFor="qr-email-pin" className="flex justify-between">
            <span>{t("join.qr.pinTitle")}</span>
            <span className="text-xs text-muted-foreground font-mono">
              {pin.length}/6
            </span>
          </Label>
          <Input
            id="qr-email-pin"
            type="password"
            inputMode="numeric"
            maxLength={6}
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 6))}
            disabled={isLoading}
            className="font-mono text-center text-xl tracking-[1em] h-11"
          />
        </div>
      )}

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
        <Button type="submit" className="flex-1" disabled={isLoading}>
          {isLoading ? t("join.qr.creating") : t("join.qr.submit")}
        </Button>
      </div>
    </form>
  );
}
