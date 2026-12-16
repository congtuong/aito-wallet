"use client";

import { useEffect, useRef, useState } from "react";
import { Bell, Check, Loader2, Mail, Send } from "lucide-react";
import { toast } from "sonner";

import { notificationPreferencesApi } from "@/components/settings/api/notification-preferences";
import type { NotificationPreferences } from "@/components/settings/types/notification-preferences";

interface NotificationPreferencesCardProps {
  t: (key: string) => string;
}

type ExternalChannel = "telegram" | "email";

function Toggle({
  checked,
  disabled,
  label,
  onToggle,
}: {
  checked: boolean;
  disabled?: boolean;
  label: string;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={onToggle}
      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors disabled:opacity-50 ${
        checked
          ? "border-primary/40 bg-primary"
          : "border-border bg-muted"
      }`}
    >
      <span
        className={`inline-block h-4 w-4 rounded-full bg-white shadow-sm transition-transform ${
          checked ? "translate-x-6" : "translate-x-1"
        }`}
      />
    </button>
  );
}

/**
 * The account owner's channel policy. In-app is the primary surface and is
 * shown locked on; Telegram/email can be turned off without losing the
 * notification row itself.
 */
export function NotificationPreferencesCard({
  t,
}: NotificationPreferencesCardProps) {
  const tRef = useRef(t);
  tRef.current = t;
  const [preferences, setPreferences] = useState<NotificationPreferences | null>(
    null,
  );
  const [isLoading, setIsLoading] = useState(true);
  const [saving, setSaving] = useState<ExternalChannel | null>(null);

  useEffect(() => {
    let cancelled = false;
    notificationPreferencesApi
      .get()
      .then((value) => {
        if (!cancelled) setPreferences(value);
      })
      .catch((error) => {
        console.error("Failed to load notification preferences:", error);
        if (!cancelled) {
          toast.error(tRef.current("profile.notifications.toast.loadFailed"));
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // Load once per mount; changing locale must not reset the switches.
  }, []);

  async function toggle(channel: ExternalChannel) {
    if (!preferences || saving) return;
    const next = !preferences[channel];
    setSaving(channel);
    try {
      const updated = await notificationPreferencesApi.update({
        [channel]: next,
      });
      setPreferences(updated);
      toast.success(
        next
          ? t("profile.notifications.toast.enabled")
          : t("profile.notifications.toast.disabled"),
      );
    } catch (error) {
      console.error("Failed to update notification preferences:", error);
      toast.error(t("profile.notifications.toast.saveFailed"));
    } finally {
      setSaving(null);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 py-4 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        {t("profile.notifications.loading")}
      </div>
    );
  }

  if (!preferences) {
    return (
      <p className="py-3 text-sm text-muted-foreground">
        {t("profile.notifications.toast.loadFailed")}
      </p>
    );
  }

  const telegramHint = preferences.telegram_available
    ? t("profile.notifications.telegram.ready")
    : preferences.telegram_linked
      ? t("profile.notifications.telegram.unavailable")
      : t("profile.notifications.telegram.notLinked");
  const emailHint = preferences.email_available
    ? t("profile.notifications.email.ready")
    : t("profile.notifications.email.unavailable");

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-4 rounded-xl border bg-card/60 p-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 rounded-lg bg-primary/10 p-2 text-primary">
            <Bell className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium">
              {t("profile.notifications.inApp.title")}
            </p>
            <p className="text-xs text-muted-foreground">
              {t("profile.notifications.inApp.desc")}
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary">
          <Check className="h-3.5 w-3.5" />
          {t("profile.notifications.alwaysOn")}
        </span>
      </div>

      <div className="flex items-center justify-between gap-4 rounded-xl border p-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 rounded-lg bg-signal-info-muted p-2 text-signal-info">
            <Send className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium">
              {t("profile.notifications.telegram.title")}
            </p>
            <p className="text-xs text-muted-foreground">{telegramHint}</p>
          </div>
        </div>
        {saving === "telegram" ? (
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
        ) : (
          <Toggle
            checked={preferences.telegram}
            label={t("profile.notifications.telegram.title")}
            onToggle={() => void toggle("telegram")}
          />
        )}
      </div>

      <div className="flex items-center justify-between gap-4 rounded-xl border p-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="mt-0.5 rounded-lg bg-signal-warning-muted p-2 text-signal-warning">
            <Mail className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium">
              {t("profile.notifications.email.title")}
            </p>
            <p className="text-xs text-muted-foreground">{emailHint}</p>
          </div>
        </div>
        {saving === "email" ? (
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
        ) : (
          <Toggle
            checked={preferences.email}
            label={t("profile.notifications.email.title")}
            onToggle={() => void toggle("email")}
          />
        )}
      </div>

      <p className="text-xs text-muted-foreground">
        {t("profile.notifications.note")}
      </p>
    </div>
  );
}
