"use client";

import { KeyRound } from "lucide-react";

import { useLocale } from "@/components/members/context/locale-context";

/** "Guest" badge for members with no linked user account.
 *  Renders inline next to the member name in the members list. */
export function GuestBadge() {
  const { t } = useLocale();
  return (
    <span
      data-testid="guest-badge"
      className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-700 dark:text-amber-300"
    >
      <KeyRound className="h-3 w-3" aria-hidden />
      {t("members.guest")}
    </span>
  );
}

/** Small key icon next to a member name when PIN login is enabled.
 *  Mirrors the GhostBadge style so the row reads consistently. */
export function PinLoginIndicator() {
  const { t } = useLocale();
  return (
    <span
      data-testid="member-has-pin"
      title={t("members.hasPin")}
      className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-muted/60 text-muted-foreground"
    >
      <KeyRound className="h-3 w-3" aria-hidden />
      <span className="sr-only">{t("members.hasPin")}</span>
    </span>
  );
}
