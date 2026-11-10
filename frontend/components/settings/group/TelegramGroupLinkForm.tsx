"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/members/ui/button";
import { tenantGroupApi } from "@/components/settings/api/tenant-group";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import type { TenantGroupLinkTokenResponse } from "@/components/settings/types/telegram-group";

interface TelegramGroupLinkFormProps {
  tenantId: string;
}

// The locale is passed in: the helper runs outside React, so it cannot
// read the app locale on its own.
function formatExpiry(expiresAtIso: string, intlLocale: string): string {
  const date = new Date(expiresAtIso);
  if (Number.isNaN(date.getTime())) return expiresAtIso;
  return date.toLocaleString(intlLocale, {
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
  });
}

export function TelegramGroupLinkForm({ tenantId }: TelegramGroupLinkFormProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [tokenInfo, setTokenInfo] =
    useState<TenantGroupLinkTokenResponse | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);

  async function handleGenerateToken() {
    try {
      setIsGenerating(true);
      const info = await tenantGroupApi.createGroupLinkToken(tenantId);
      setTokenInfo(info);
    } catch (error) {
      console.error("Failed to generate group link token:", error);
      toast.error(t("settings.telegram.groupLink.error"));
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg bg-primary/5 p-3 border border-primary/10">
        <p className="text-xs text-primary leading-tight">
          {t("settings.telegram.groupLink.hint")}
        </p>
      </div>

      <div className="flex items-center justify-between">
        <p className="text-sm font-medium">
          {t("settings.telegram.groupLink.label")}
        </p>
        <Button
          onClick={handleGenerateToken}
          disabled={isGenerating}
          variant="outline"
        >
          {isGenerating
            ? t("settings.telegram.groupLink.generating")
            : t("settings.telegram.groupLink.newToken")}
        </Button>
      </div>

      {tokenInfo && (
        <div className="space-y-2 text-sm">
          <div className="rounded-md border bg-muted p-3 font-mono break-all">
            <code>{tokenInfo.token}</code>
          </div>
          <p className="text-xs text-muted-foreground">
            {t("settings.telegram.groupLink.expiry", {
              time: formatExpiry(tokenInfo.expires_at, intlLocale),
            })}
          </p>
          <p className="text-xs text-muted-foreground">
            {t("settings.telegram.groupLink.command")}{" "}
            <code>/link_group {tokenInfo.token}</code>
          </p>
        </div>
      )}
    </div>
  );
}
