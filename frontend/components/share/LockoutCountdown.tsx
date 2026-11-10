"use client";

import { useEffect, useRef, useState } from "react";
import { Mail, ShieldAlert } from "lucide-react";

import { useCountdown } from "@/components/share/hooks/use-countdown";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  /**
   * Total lock window in seconds. The backend doesn't surface a retry_after
   * for the 423 ghost-lockout, so the UI defaults to a 15-minute cooldown
   * (matches the most common production lock window). Callers can override
   * when the API starts returning a value.
   */
  durationSeconds?: number;
  /**
   * When the lock started. If absent, the component assumes the lock is
   * already in progress from "now" and counts forward from here.
   */
  lockedAt?: number;
  /**
   * Tenant admin's contact target. If absent, the link is not rendered
   * as a clickable CTA — we never want to point a locked-out ghost at a
   * generic address. The notice still explains the recovery path inline.
   * Wire this when the share-token endpoint starts returning an admin
   * contact alongside the ghost login response.
   */
  adminContact?: { type: "email" | "phone"; value: string };
  /**
   * Fires once the countdown reaches 0. Parents typically re-enable the
   * PIN form.
   */
  onExpire?: () => void;
}

// Format floor-seconds as `MM:SS` so the surface reads as a clock. Lock
// windows are short (5–15 min) so MM:SS is more legible than "X minutes".
function formatClock(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes.toString().padStart(2, "0")}:${seconds
    .toString()
    .padStart(2, "0")}`;
}

// Inline lockout notice for `/share/pin`. Replaces the bare toast with a
// persistent banner + countdown + "Contact your admin" CTA. The user no
// longer has to remember what the toast said — the recovery path is
// visible on the form itself.
export function LockoutCountdown({
  durationSeconds = 15 * 60,
  lockedAt,
  adminContact,
  onExpire,
}: Props) {
  const { t } = useLocale();
  // Anchor the deadline once on mount so re-renders don't reset the clock.
  const [deadline] = useState(
    () => (lockedAt ?? Date.now()) + durationSeconds * 1000,
  );
  const { seconds, expired } = useCountdown(deadline);

  // `onExpire` is read through a ref so the effect depends on `expired` alone:
  // an inline callback gets a new identity on every parent render, and
  // depending on it would re-fire the callback while the clock sits at zero.
  const onExpireRef = useRef(onExpire);
  onExpireRef.current = onExpire;

  useEffect(() => {
    if (expired) onExpireRef.current?.();
  }, [expired]);

  const ctaHref = adminContact
    ? adminContact.type === "email"
      ? `mailto:${adminContact.value}`
      : `tel:${adminContact.value}`
    : null;

  return (
    <div
      role="alert"
      data-testid="lockout-notice"
      className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 space-y-3"
    >
      <div className="flex items-start gap-3">
        <ShieldAlert
          className="h-5 w-5 shrink-0 text-destructive"
          aria-hidden="true"
        />
        <div className="space-y-1 min-w-0">
          <p className="text-sm font-semibold text-destructive">
            {t("share.pin.lockedNotice.title")}
          </p>
          <p className="text-sm text-muted-foreground leading-relaxed">
            {t("share.pin.lockedNotice.body")}
          </p>
        </div>
      </div>

      <div
        className="flex items-center justify-between gap-3 pt-1"
        data-testid="lockout-countdown"
      >
        <span
          className="font-mono text-base tabular-nums tracking-tight"
          aria-live="polite"
        >
          {formatClock(seconds)}
        </span>
        {ctaHref ? (
          <a
            href={ctaHref}
            data-testid="lockout-contact-admin"
            aria-label={t("share.pin.lockedNotice.contactAdmin")}
            className="inline-flex items-center justify-center h-9 px-3 rounded-md border border-destructive/30 text-sm font-medium text-destructive hover:bg-destructive/10 transition-colors"
          >
            <Mail className="mr-1.5 h-3.5 w-3.5" />
            {t("share.pin.lockedNotice.contactAdmin")}
          </a>
        ) : (
          <span
            data-testid="lockout-contact-hint"
            className="inline-flex items-center text-xs text-muted-foreground"
          >
            {t("share.pin.lockedNotice.body")}
          </span>
        )}
      </div>
    </div>
  );
}
