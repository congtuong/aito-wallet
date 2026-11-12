"use client";

import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import {
  activityEntityLabel,
  statusLabel,
} from "@/components/finance/helpers/finance-status";
import type { ActivityLogResponse } from "@/components/members/types/activity";

interface Props {
  entry: ActivityLogResponse;
}

const EVENT_LABELS: Record<string, string> = {
  "share_token.rotated": "Share token rotated",
  "member.archived": "Member archived",
  "member.restored": "Member restored",
};

// The locale is passed in: the helper runs outside React, so it cannot
// read the app locale on its own.
function formatTimestamp(value: string, intlLocale: string): string {
  try {
    return new Date(value).toLocaleString(intlLocale);
  } catch {
    return value;
  }
}

/**
 * Single audit-feed entry: **who** acted, on **what**, and when.
 *
 * The row used to render only the raw action key ("created") with no actor,
 * which made the audit trail unreadable — the backend now resolves the actor's
 * name alongside the id.
 */
export function ActivityEntry({ entry }: Props) {
  const { locale, t } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const actor = entry.member_name ?? t("activity.unknownActor");
  const action = EVENT_LABELS[entry.action]
    ? entry.action
    : statusLabel(entry.action, "activity", t);
  const entity = activityEntityLabel(entry.entity_type, t);
  const summary =
    entry.changes && typeof entry.changes === "object"
      ? Object.entries(entry.changes)
          .slice(0, 2)
          .map(([k, v]) => `${k.replace(/_/g, " ")}: ${String(v)}`)
          .join(" · ")
      : null;

  return (
    <li
      data-testid={`activity-entry-${entry.id}`}
      className="rounded-lg border border-border bg-card px-4 py-3"
    >
      <div className="flex items-center justify-between gap-3">
        <span className="truncate text-sm font-medium text-foreground">
          {actor}
        </span>
        <span className="shrink-0 text-xs text-muted-foreground">
          {formatTimestamp(entry.created_at, intlLocale)}
        </span>
      </div>
      <div className="mt-1 text-sm text-muted-foreground">
        <span className="font-mono text-xs">{entry.action}</span>
        <span>
          {" "}
          · {action.toLowerCase()} · {entity}
        </span>
      </div>
      {summary ? (
        <div className="mt-1 text-xs text-muted-foreground break-words">
          {summary}
        </div>
      ) : null}
    </li>
  );
}

export { EVENT_LABELS };
