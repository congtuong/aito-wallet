"use client";

import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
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
 * Single audit-feed entry. Renders the dot-notation event name and a
 * compact changes summary so admins can scan the feed quickly.
 */
export function ActivityEntry({ entry }: Props) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const label = EVENT_LABELS[entry.action] ?? entry.action;
  const summary =
    entry.changes && typeof entry.changes === "object"
      ? Object.entries(entry.changes)
          .slice(0, 2)
          .map(([k, v]) => `${k}: ${String(v)}`)
          .join(" · ")
      : null;

  return (
    <li
      data-testid={`activity-entry-${entry.id}`}
      className="rounded-lg border border-border bg-card px-4 py-3"
    >
      <div className="flex items-center justify-between gap-3">
        <span className="font-mono text-xs text-muted-foreground">
          {entry.action}
        </span>
        <span className="text-xs text-muted-foreground">
          {formatTimestamp(entry.created_at, intlLocale)}
        </span>
      </div>
      <div className="mt-1.5 text-sm text-foreground">{label}</div>
      {summary ? (
        <div className="mt-1 text-xs text-muted-foreground break-words">
          {summary}
        </div>
      ) : null}
    </li>
  );
}

export { EVENT_LABELS };
