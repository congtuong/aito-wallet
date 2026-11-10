import { EmptyState } from "@/components/members/ui/empty-state";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { History } from "lucide-react";
import type { ActivityLogResponse } from "@/components/members/types/activity";

interface Props {
  activity: ActivityLogResponse[];
}

// The locale is passed in: the helper runs outside React, so it cannot
// read the app locale on its own.
function formatTime(iso: string, intlLocale: string): string {
  try {
    return new Date(iso).toLocaleString(intlLocale);
  } catch {
    return iso;
  }
}

export function MemberActivityTimeline({ activity }: Props) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  /** Localized action label, falling back to the raw enum for unknown codes. */
  const actionLabel = (action: string) => {
    const key = `finance.status.activity.${action}`;
    const label = t(key);
    if (label !== key) return label;
    const memberKey = `activity.filter.member.${action}`;
    const memberLabel = t(memberKey);
    return memberLabel === memberKey ? action.replace(/_/g, " ") : memberLabel;
  };

  if (activity.length === 0) {
    return (
      <div data-testid="detail-activity">
        <EmptyState
          title={t("members.activity.empty")}
          icon={<History className="h-10 w-10" />}
        />
      </div>
    );
  }

  return (
    <ol
      className="space-y-3"
      data-testid="detail-activity"
    >
      {activity.map((entry) => (
        <li
          key={entry.id}
          className="flex items-start gap-3 p-3 rounded-lg border border-border bg-card"
        >
          <div className="mt-1 h-2 w-2 rounded-full bg-primary shrink-0" />
          <div className="min-w-0 flex-1 space-y-1">
            <p className="text-sm font-medium">
              {actionLabel(entry.action)}
              <span className="text-muted-foreground">
                {" "}
                · {t(`finance.status.entity.${entry.entity_type}`)}
              </span>
            </p>
            <p className="text-xs text-muted-foreground">
              {formatTime(entry.created_at, intlLocale)}
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}
