"use client";

import type { RefObject } from "react";
import { Inbox } from "lucide-react";
import { NotificationActionRenderer } from "@/components/notifications/NotificationActionRenderer";
import { notificationActionFactory } from "@/components/notifications/handlers";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { formatVnd } from "@/lib/api";
import type { NotificationResponse } from "@/components/notifications/types/notification";

interface NotificationListProps {
  notifications: NotificationResponse[];
  listRef: RefObject<HTMLDivElement | null>;
  tenantId?: string;
  onMarkRead: (id: string, tenantId: string) => void;
  onActionComplete: (id: string, tenantId: string) => void;
  /** Portal readers must open the share page, not the management app. */
  preferShareLink?: boolean;
}

function paymentLink(
  notification: NotificationResponse,
  preferShareLink: boolean,
): string | null {
  const metadata = (notification.notif_metadata ?? {}) as Record<string, unknown>;
  const links = (metadata.links ?? null) as Record<string, unknown> | null;
  const app = typeof links?.app === "string" ? links.app : null;
  const share = typeof links?.share === "string" ? links.share : null;
  return preferShareLink ? (share ?? app) : (app ?? share);
}

export function NotificationList({
  notifications,
  listRef,
  tenantId,
  onMarkRead,
  onActionComplete,
  preferShareLink = false,
}: NotificationListProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  if (notifications.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12 px-4 text-center space-y-3">
        <div className="h-12 w-12 rounded-2xl bg-primary/5 flex items-center justify-center">
          <Inbox className="h-6 w-6 text-primary/40" />
        </div>
        <div className="space-y-1">
          <p className="text-sm font-bold">All caught up!</p>
          <p className="text-xs text-muted-foreground">
            You have no unread notifications{tenantId ? " for this group" : ""}.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div ref={listRef} className="space-y-1 px-1">
      {notifications.map((notification) => (
        <div
          key={notification.id}
          className="notification-item group relative flex flex-col gap-1 rounded-2xl p-4 hover:bg-primary/5 transition-colors cursor-pointer border border-transparent hover:border-primary/10"
          onClick={() => onMarkRead(notification.id, notification.tenant_id)}
        >
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0 space-y-0.5">
              {notification.tenant_name && (
                <p className="truncate text-[10px] font-medium text-primary/60">
                  {notification.tenant_name}
                </p>
              )}
              <h4 className="truncate text-xs font-bold leading-none group-hover:text-primary transition-colors">
                {notification.title}
              </h4>
            </div>
            <span className="text-[10px] text-muted-foreground whitespace-nowrap">
              {new Date(notification.created_at).toLocaleDateString(intlLocale, { month: 'short', day: 'numeric' })}
            </span>
          </div>
          <p className="text-[11px] text-muted-foreground leading-relaxed line-clamp-2">
            {notification.message}
          </p>

          {notification.type === "cash_out_closed" &&
          typeof (notification.notif_metadata as Record<string, unknown> | null)
            ?.share_amount === "number" ? (
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-foreground">
                {formatVnd(
                  (notification.notif_metadata as Record<string, unknown>)
                    .share_amount as number,
                )}
              </span>
              {paymentLink(notification, preferShareLink) ? (
                <a
                  href={paymentLink(notification, preferShareLink) ?? undefined}
                  onClick={(event) => event.stopPropagation()}
                  className="text-[11px] font-medium text-primary hover:underline"
                >
                  {t("notifications.settlement.payNow")}
                </a>
              ) : null}
            </div>
          ) : notification.type !== "cash_out_closed" &&
            paymentLink(notification, preferShareLink) ? (
            <a
              href={paymentLink(notification, preferShareLink) ?? undefined}
              onClick={(event) => event.stopPropagation()}
              className="text-[11px] font-medium text-primary hover:underline"
            >
              {t("notifications.openLink")}
            </a>
          ) : null}

          <div onClick={(e) => e.stopPropagation()}>
            <NotificationActionRenderer
              notification={notification}
              onActionComplete={(id) => onActionComplete(id, notification.tenant_id)}
              factory={notificationActionFactory}
              compact
            />
          </div>
        </div>
      ))}
    </div>
  );
}
