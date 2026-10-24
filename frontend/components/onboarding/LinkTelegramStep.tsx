"use client";

/**
 * Onboarding terminal step: optionally link a Telegram account.
 *
 * - Fetches a single-use link token via `telegramApi.getLinkToken(tenantId)`.
 * - Builds the Telegram deep-link: `https://t.me/<bot_username>?start=<token>`.
 * - Polls `telegramApi.getStatus(tenantId)` every 1.5s; when `is_linked`
 *   becomes true, fires `onLinked` and stops polling.
 * - User can skip — `onSkip` is wired to the skip button.
 */
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Check, X } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { telegramApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import type { TelegramLinkTokenResponse } from "@/components/settings/types/telegram";

const POLL_INTERVAL_MS = 1500;
const POLL_MAX_TICKS = 20; // 30 seconds total

interface LinkTelegramStepProps {
  tenantId: string;
  onLinked?: () => void;
  onSkip?: () => void;
}

type Status = "idle" | "linking" | "linked" | "error";

export function LinkTelegramStep({
  tenantId,
  onLinked,
  onSkip,
}: LinkTelegramStepProps) {
  const { t } = useLocale();
  const [linkInfo, setLinkInfo] = useState<TelegramLinkTokenResponse | null>(
    null,
  );
  const [status, setStatus] = useState<Status>("idle");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function stopPolling() {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }

  async function startPolling() {
    let ticks = 0;
    const tick = async () => {
      ticks += 1;
      try {
        const s = await telegramApi.getStatus(tenantId);
        if (s.is_linked) {
          stopPolling();
          setStatus("linked");
          onLinked?.();
        } else if (ticks >= POLL_MAX_TICKS) {
          stopPolling();
        }
      } catch {
        // swallow; user can retry
      }
    };
    // Immediate check, then interval
    await tick();
    if (status === "linked") return;
    pollRef.current = setInterval(tick, POLL_INTERVAL_MS);
  }

  useEffect(() => () => stopPolling(), []);

  async function handleConnect() {
    try {
      setStatus("linking");
      const info = await telegramApi.getLinkToken(tenantId);
      setLinkInfo(info);
      await startPolling();
    } catch (error) {
      console.error("Failed to start Telegram linking:", error);
      setStatus("error");
      toast.error(t("settings.toast.telegramLinkFailed"));
    }
  }

  const deepLink = linkInfo
    ? `https://t.me/${linkInfo.bot_username}?start=${linkInfo.token}`
    : null;

  return (
    <div className="space-y-4" data-testid="link-telegram-step">
      <div>
        <p className="text-sm font-medium">{t("settings.telegram.status")}</p>
        {status === "linked" ? (
          <p
            className="text-sm text-accent font-medium"
            data-testid="status-linked"
          >
            {t("settings.telegram.linked")}
            <Check aria-hidden="true" className="ml-1 inline-block h-4 w-4 align-text-bottom" />
          </p>
        ) : (
          <p
            className="text-sm text-muted-foreground"
            data-testid="status-not-linked"
          >
            {t("settings.telegram.notLinked")}
            <X aria-hidden="true" className="ml-1 inline-block h-4 w-4 align-text-bottom" />
          </p>
        )}
      </div>

      {deepLink && (
        <a
          href={deepLink}
          target="_blank"
          rel="noopener noreferrer"
          className="text-sm text-primary underline break-all"
        >
          {deepLink}
        </a>
      )}

      <div className="flex gap-2">
        <Button
          onClick={handleConnect}
          disabled={status === "linking" || status === "linked"}
          variant={status === "linked" ? "outline" : "default"}
        >
          {status === "linked"
            ? t("settings.telegram.linked")
            : t("settings.telegram.connect")}
        </Button>
        <Button onClick={onSkip} variant="ghost">
          {t("common.skip")}
        </Button>
      </div>

      <div className="rounded-lg bg-primary/5 p-3 border border-primary/10">
        <p className="text-xs text-primary leading-tight">
          <strong>{t("settings.telegram.howTitle")}</strong>{" "}
          {t("settings.telegram.howBody")}
        </p>
      </div>
    </div>
  );
}
