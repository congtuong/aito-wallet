"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Check, X } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { telegramApi } from "@/components/settings/api/telegram";
import { useLocale } from "@/components/members/context/locale-context";
import type { TelegramStatusResponse } from "@/components/settings/types/telegram";

interface TelegramSettingsFormProps {
  tenantId: string;
  onStatusChange: (status: TelegramStatusResponse | null) => void;
}

export function TelegramSettingsForm({
  tenantId,
  onStatusChange,
}: TelegramSettingsFormProps) {
  const { t } = useLocale();
  const [telegramStatus, setTelegramStatus] =
    useState<TelegramStatusResponse | null>(null);
  const [isLinking, setIsLinking] = useState(false);

  useEffect(() => {
    async function loadTelegramStatus() {
      try {
        const status = await telegramApi.getStatus(tenantId);
        setTelegramStatus(status);
        onStatusChange(status);
      } catch (error) {
        console.error("Failed to load telegram status:", error);
      }
    }

    if (tenantId) {
      loadTelegramStatus();
    }
  }, [tenantId]);

  async function handleConnectTelegram() {
    try {
      setIsLinking(true);
      const { token, bot_username } = await telegramApi.getLinkToken(tenantId);

      const link = `https://t.me/${bot_username}?start=${token}`;
      if (typeof window !== "undefined") {
        window.open(link, "_blank");
      }

      toast.info("Đang chuyển hướng đến Telegram...");
    } catch (error) {
      console.error("Failed to get telegram link token:", error);
      toast.error(t("settings.toast.telegramLinkFailed"));
    } finally {
      setIsLinking(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium">{t("settings.telegram.status")}</p>
          {telegramStatus?.is_linked ? (
            <p className="text-sm text-accent font-medium">
              {t("settings.telegram.linked")}
              <Check aria-hidden="true" className="ml-1 inline-block h-4 w-4 align-text-bottom" />
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">
              {t("settings.telegram.notLinked")}
              <X aria-hidden="true" className="ml-1 inline-block h-4 w-4 align-text-bottom" />
            </p>
          )}
        </div>
        <Button
          onClick={handleConnectTelegram}
          disabled={isLinking}
          variant={telegramStatus?.is_linked ? "outline" : "default"}
        >
          {telegramStatus?.is_linked
            ? t("settings.telegram.reconnect")
            : t("settings.telegram.connect")}
        </Button>
      </div>

      {telegramStatus?.is_linked && (
        <div className="text-xs text-muted-foreground bg-muted p-2 rounded">
          <p>
            {t("settings.telegram.userId", {
              id: telegramStatus.telegram_user_id || "",
            })}
          </p>
        </div>
      )}

      <div className="rounded-lg bg-primary/5 p-3 border border-primary/10">
        <p className="text-xs text-primary leading-tight">
          <strong>{t("settings.telegram.howTitle")}</strong>{" "}
          {t("settings.telegram.howBody")}
        </p>
      </div>
    </div>
  );
}
