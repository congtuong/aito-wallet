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
      toast.error("Không thể tạo token. Thử lại sau.");
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg bg-primary/5 p-3 border border-primary/10">
        <p className="text-xs text-primary leading-tight">
          <strong>Liên kết group Telegram:</strong> tạo token, sau đó trong
          group chat chạy <code>/link_group &lt;token&gt;</code> (cần quyền
          admin group). Một tenant có thể liên kết nhiều group.
        </p>
      </div>

      <div className="flex items-center justify-between">
        <p className="text-sm font-medium">Token liên kết group</p>
        <Button
          onClick={handleGenerateToken}
          disabled={isGenerating}
          variant="outline"
        >
          {isGenerating ? "Đang tạo..." : "Tạo token mới"}
        </Button>
      </div>

      {tokenInfo && (
        <div className="space-y-2 text-sm">
          <div className="rounded-md border bg-muted p-3 font-mono break-all">
            <code>{tokenInfo.token}</code>
          </div>
          <p className="text-xs text-muted-foreground">
            Hết hạn lúc <strong>{formatExpiry(tokenInfo.expires_at, intlLocale)}</strong>.
            Token dùng được <strong>một lần</strong>.
          </p>
          <p className="text-xs text-muted-foreground">
            Lệnh trong group:{" "}
            <code>/link_group {tokenInfo.token}</code>
          </p>
        </div>
      )}
    </div>
  );
}
