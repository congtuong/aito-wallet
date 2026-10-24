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
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  if (activity.length === 0) {
    return (
      <div data-testid="detail-activity">
        <EmptyState
          title="No activity yet"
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
            <p className="text-sm font-medium capitalize">
              {entry.action.replace(/_/g, " ")}
              <span className="text-muted-foreground">
                {" "}
                · {entry.entity_type}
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
