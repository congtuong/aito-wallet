"use client";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { Building2, Loader2 } from "lucide-react";
import { NotificationActionRenderer } from "@/components/notifications/NotificationActionRenderer";
import { notificationActionFactory } from "@/components/notifications/handlers";
import { NotificationSettlementCard } from "@/components/notifications/parts/NotificationSettlementCard";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import type { NotificationResponse } from "@/components/notifications/types/notification";

interface Props {
  notification: NotificationResponse;
  isUpdating: boolean;
  onMarkRead: (id: string) => void;
  onActionComplete: (id: string) => void;
  onClose: () => void;
}

// Full detail view rendered inside the SlideOver.
export function NotificationDetail({
  notification,
  isUpdating,
  onMarkRead,
  onActionComplete,
  onClose,
}: Props) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const linkMap =
    (notification.notif_metadata?.links as Record<string, unknown> | undefined) ??
    null;
  const appLink =
    notification.type !== "cash_out_closed" && typeof linkMap?.app === "string"
      ? linkMap.app
      : null;

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <div className="flex items-center gap-2 flex-wrap">
          {notification.tenant_name && (
 <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary">
              <Building2 className="h-3 w-3" />
              {notification.tenant_name}
            </span>
          )}
          <h2 className="text-lg font-semibold">{notification.title}</h2>
          <Badge variant={notification.is_read ? "outline" : "default"}>
            {notification.is_read
              ? t("notifications.status.read")
              : t("notifications.status.unread")}
          </Badge>
        </div>
        <p className="text-sm text-muted-foreground">
          {notification.message || t("notifications.noMessage")}
        </p>
        {appLink && (
          <a
            href={appLink}
            className="inline-block text-sm font-medium text-primary hover:underline"
          >
            {t("notifications.openLink")}
          </a>
        )}
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="capitalize">
            {notification.type.replace(/_/g, " ")}
          </span>
          <span>&#x2022;</span>
          <span>
            {new Date(notification.created_at).toLocaleString(intlLocale)}
          </span>
        </div>
      </div>

      <NotificationSettlementCard notification={notification} />

      <div className="flex flex-col gap-2 pt-4 border-t">
        {!notification.is_read && (
          <>
            <NotificationActionRenderer
              notification={notification}
              onActionComplete={(id) => {
                onActionComplete(id);
                onClose();
              }}
              factory={notificationActionFactory}
            />
            <Button
              variant="outline"
              size="sm"
              onClick={() => onMarkRead(notification.id)}
              disabled={isUpdating}
            >
              {isUpdating ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                t("notifications.markRead")
              )}
            </Button>
          </>
        )}
        <Button variant="ghost" onClick={onClose}>
          {t("common.close")}
        </Button>
      </div>
    </div>
  );
}
