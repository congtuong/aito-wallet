"use client";

import { UserX } from "lucide-react";
import { useLocale } from "@/lib/locale-context";

// Visual marker for a member that is not yet linked to a user account.
// The `user_id === null` invariant is what defines a "ghost"; this component
// just renders the UserX icon + a tooltip so admins can spot them quickly.
export function GhostBadge() {
  const { t } = useLocale();

  return (
    <span
      data-testid="ghost-badge"
      title={t("members.ghost.tooltip")}
      aria-label={t("members.ghost.tooltip")}
      className="inline-flex h-5 w-5 items-center justify-center rounded-md bg-muted text-muted-foreground"
    >
      <UserX className="h-3.5 w-3.5" aria-hidden />
    </span>
  );
}