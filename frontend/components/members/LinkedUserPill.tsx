"use client";

import { Link as LinkIcon } from "lucide-react";
import { useLocale } from "@/lib/locale-context";
import type { LinkedUserSummary } from "@/lib/types";

interface Props {
  user: LinkedUserSummary;
}

// Compact pill that surfaces the user account a tenant-member row is bound to.
// Shows the user's display name with a Link icon and an i18n tooltip prefix.
export function LinkedUserPill({ user }: Props) {
  const { t } = useLocale();

  return (
    <span
      data-testid="linked-user-pill"
      title={`${t("members.linked.tooltip")} ${user.name}`}
      className="inline-flex items-center gap-1 rounded-md bg-primary/10 px-1.5 py-0.5 text-[11px] font-medium text-primary"
    >
      <LinkIcon className="h-3 w-3" aria-hidden />
      <span className="truncate max-w-[10rem]">{user.name}</span>
    </span>
  );
}