"use client";

import { useEffect, useState, type ComponentType, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import {
  BellRing,
  Check,
  Loader2,
  LogOut,
  Palette,
  Send,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAuth } from "@/components/cash-out/context/auth";
import { useLocale } from "@/components/members/context/locale-context";
import { NotificationPreferencesCard } from "@/components/settings/profile/NotificationPreferencesCard";
import { telegramApi } from "@/components/settings/api/telegram";
import type { TelegramStatusResponse } from "@/components/settings/types/telegram";
import type { MemberMeResponse } from "@/components/members/types/member";
import { getShareToken } from "@/lib/helpers/share-token";

interface PortalSettingsProps {
  tenantId: string;
  member: MemberMeResponse;
  onChangePin: () => void;
  onLogout: () => void;
}

interface SettingsCardProps {
  icon: ComponentType<{ className?: string }>;
  title: string;
  description?: string;
  children: ReactNode;
}

function SettingsCard({
  icon: Icon,
  title,
  description,
  children,
}: SettingsCardProps) {
  return (
    <section className="duo-glass rounded-[var(--duo-radius)] p-4">
      <div className="mb-3 flex items-start gap-2.5">
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary">
          <Icon className="h-4 w-4" />
        </span>
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-foreground">{title}</h2>
          {description ? (
            <p className="text-xs text-muted-foreground">{description}</p>
          ) : null}
        </div>
      </div>
      {children}
    </section>
  );
}

function Row({
  label,
  value,
  action,
}: {
  label: string;
  value?: string | null;
  action?: ReactNode;
}) {
  return (
    <div className="flex min-h-11 items-center justify-between gap-3 py-2.5">
      <span className="min-w-0 text-sm text-muted-foreground">{label}</span>
      <span className="flex min-w-0 items-center gap-2">
        {value ? (
          <span className="truncate text-sm font-medium text-foreground">
            {value}
          </span>
        ) : null}
        {action}
      </span>
    </div>
  );
}

function linkedUrl(token: string, botUsername: string): string {
  return `https://t.me/${botUsername}?start=${token}`;
}

/**
 * Telegram linking for an account member. The agents API mints the token
 * for the signed-in *account*; a ghost (PIN-only) session has no user row, so
 * the caller gates this card.
 *
 * The Connect action navigates straight to the bot — no intermediate link to
 * copy. The tab is opened during the click so a popup blocker cannot swallow
 * the async redirect; when that fails, the same tab is used.
 */
function TelegramLinkCard({ tenantId }: { tenantId: string }) {
  const { t } = useLocale();
  const [status, setStatus] = useState<TelegramStatusResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLinking, setIsLinking] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    telegramApi
      .getStatus(tenantId)
      .then((value) => {
        if (!cancelled) setStatus(value);
      })
      .catch(() => {
        if (!cancelled) setLoadFailed(true);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId]);

  // The bot is a separate app: the member leaves this page to /start it.
  // Re-read the link when they come back instead of leaving a stale badge.
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState !== "visible") return;
      void telegramApi
        .getStatus(tenantId)
        .then(setStatus)
        .catch(() => {});
    };
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [tenantId]);

  async function startLink() {
    // Opened inside the click gesture; its location is set once the token
    // arrives, so the browser treats it as user-initiated.
    const tab = window.open("about:blank", "_blank");
    setIsLinking(true);
    try {
      const info = await telegramApi.getLinkToken(tenantId);
      const url = linkedUrl(info.token, info.bot_username);
      if (tab && !tab.closed) {
        tab.opener = null;
        tab.location.href = url;
      } else {
        window.location.href = url;
      }
      setLoadFailed(false);
    } catch {
      if (tab) tab.close();
      toast.error(t("settings.toast.telegramLinkFailed"));
    } finally {
      setIsLinking(false);
    }
  }

  const linked = Boolean(status?.is_linked);

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3">
        <span className="inline-flex min-w-0 items-center gap-2 text-sm">
          {isLoading ? (
            <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
          ) : (
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                linked ? "bg-signal-success" : "bg-muted-foreground/40"
              }`}
            />
          )}
          <span
            className={`truncate text-sm font-medium ${
              linked ? "text-foreground" : "text-muted-foreground"
            }`}
          >
            {isLoading
              ? t("share.portal.settings.telegram.loading")
              : linked
                ? t("share.portal.settings.telegram.linked")
                : loadFailed
                  ? t("share.portal.settings.telegram.loadFailed")
                  : t("share.portal.settings.telegram.notLinked")}
          </span>
          {linked ? (
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-medium text-primary">
              <Check className="h-3 w-3" />
              {t("settings.telegram.linked")}
            </span>
          ) : null}
        </span>
        <Button
          size="sm"
          variant={linked ? "outline" : "default"}
          className="h-8 shrink-0 rounded-lg"
          onClick={() => void startLink()}
          disabled={isLinking || isLoading}
          data-testid="portal-settings-telegram-connect"
        >
          {isLinking ? (
            <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
          ) : (
            <Send className="mr-1.5 h-3.5 w-3.5" />
          )}
          {linked
            ? t("settings.telegram.reconnect")
            : t("settings.telegram.connect")}
        </Button>
      </div>
      <p className="text-xs leading-relaxed text-muted-foreground">
        {linked
          ? t("share.portal.settings.telegram.linkedHint")
          : t("share.portal.settings.telegram.hint")}
      </p>
    </div>
  );
}

/**
 * The member's own configuration surface: the account the group knows,
 * how CourtPay reaches them, and their sign-in PIN. It is reachable from the
 * rail footer and the account menu on every portal view.
 */
export function PortalSettings({
  tenantId,
  member,
  onChangePin,
  onLogout,
}: PortalSettingsProps) {
  const { t } = useLocale();
  const router = useRouter();
  const { user, logout } = useAuth();
  // `member.user_id` is not proof of an account session: a linked member
  // who signs in with the group PIN gets a ghost token, and every
  // account-scoped API rejects it. The session is authoritative.
  const isAccountSession = user !== null && !user.is_ghost;
  const isLinkedPinSession = !isAccountSession && Boolean(member.user_id);
  const roleLabel = t(
    `members.role.${member.role === "tenant_admin" ? "admin" : member.role}`,
  );
  const initials =
    member.name
      .trim()
      .split(/\s+/)
      .slice(-2)
      .map((part) => part.charAt(0).toUpperCase())
      .join("") || "?";

  function createAccount() {
    const params = new URLSearchParams({ tenant_id: tenantId });
    const token = getShareToken(tenantId);
    if (token) params.set("share_token", token);
    router.push(`/register?${params.toString()}`);
  }

  function signInToAccount() {
    const next = `/t/${tenantId}/share/settings`;
    // `/login?next=` bounces straight back while any session is live, and a
    // PIN session counts as authenticated. End it first or the CTA is a
    // dead end.
    logout();
    router.push(`/login?next=${encodeURIComponent(next)}`);
  }

  const appearanceCard = (
    <SettingsCard
      icon={Palette}
      title={t("share.portal.settings.appearance.title")}
    >
      <div className="divide-y divide-border/50">
        <Row label={t("common.language")} action={<LocaleToggle />} />
        <Row label={t("common.theme")} action={<ThemeToggle />} />
      </div>
    </SettingsCard>
  );

  const securityCard = (
    <SettingsCard
      icon={ShieldCheck}
      title={t("share.portal.settings.security.title")}
    >
      <div className="divide-y divide-border/50">
        <Row
          label={t("share.portal.settings.security.pin")}
          value={
            member.has_pin
              ? t("share.portal.settings.security.pinSet")
              : t("share.portal.settings.security.pinNotSet")
          }
          action={
            <Button
              variant="outline"
              size="sm"
              className="h-8 rounded-lg"
              onClick={onChangePin}
            >
              {t("share.portal.changePin")}
            </Button>
          }
        />
        <Row
          label={t("share.portal.settings.security.session")}
          action={
            <Button
              variant="outline"
              size="sm"
              className="h-8 rounded-lg text-destructive"
              onClick={onLogout}
            >
              <LogOut className="mr-1.5 h-3.5 w-3.5" />
              {t("common.logout")}
            </Button>
          }
        />
      </div>
    </SettingsCard>
  );

  return (
    <div className="space-y-4">
      {/* Identity first: who the group sees, and how this session relates to
          an account. */}
      <section className="duo-glass flex flex-wrap items-center gap-3 rounded-[var(--duo-radius)] p-4">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-primary/12 text-base font-semibold text-primary">
          {initials}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-base font-semibold text-foreground">
            {member.name}
          </p>
          <p className="truncate text-xs text-muted-foreground">
            {member.email || member.phone || "—"}
          </p>
          <span className="mt-1 inline-flex rounded-full bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
            {roleLabel}
          </span>
        </div>
        {isAccountSession ? null : (
          <Button
            size="sm"
            className="h-8 rounded-lg"
            onClick={isLinkedPinSession ? signInToAccount : createAccount}
            data-testid="portal-settings-account-cta"
          >
            <UserRound className="mr-1.5 h-3.5 w-3.5" />
            {isLinkedPinSession
              ? t("share.portal.settings.guest.signIn")
              : t("share.portal.createAccount")}
          </Button>
        )}
      </section>

      {!isAccountSession ? (
        <p className="rounded-xl border border-border/40 bg-muted/40 px-3 py-2 text-xs leading-relaxed text-muted-foreground">
          {isLinkedPinSession
            ? t("share.portal.settings.guest.linkedBody")
            : t("share.portal.settings.guest.body")}
        </p>
      ) : null}

      {isAccountSession ? (
        <div className="grid items-start gap-4 md:grid-cols-2">
          <SettingsCard
            icon={BellRing}
            title={t("share.portal.settings.notifications.title")}
            description={t("share.portal.settings.notifications.desc")}
          >
            <NotificationPreferencesCard t={t} />
          </SettingsCard>
          <div className="space-y-4">
            <SettingsCard
              icon={Send}
              title={t("share.portal.settings.telegram.title")}
              description={t("share.portal.settings.telegram.desc")}
            >
              <TelegramLinkCard tenantId={tenantId} />
            </SettingsCard>
            {appearanceCard}
            {securityCard}
          </div>
        </div>
      ) : (
        <div className="grid items-start gap-4 md:grid-cols-2">
          {appearanceCard}
          {securityCard}
        </div>
      )}
    </div>
  );
}
