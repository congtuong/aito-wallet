"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCheck } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import { useAuth } from "@/components/cash-out/context/auth";
import { NotificationActionRenderer } from "@/components/notifications/NotificationActionRenderer";
import { notificationActionFactory } from "@/components/notifications/handlers";
import { NotificationSettlementCard } from "@/components/notifications/parts/NotificationSettlementCard";
import { NotificationPreferencesCard } from "@/components/settings/profile/NotificationPreferencesCard";
import { notificationApi } from "@/lib/api";
import { toIntlLocale } from "@/lib/i18n";
import type { NotificationResponse } from "@/components/notifications/types/notification";
import { PortalPager, paginate } from "./portal-pager";
import { PortalSection } from "./portal-section";

export function PortalNotifications({
  tenantId,
  onUnreadChange,
}: {
  tenantId: string;
  onUnreadChange?: (count: number) => void;
}) {
  const { t, locale } = useLocale();
  const { user } = useAuth();
  const intlLocale = toIntlLocale(locale);
  const [items, setItems] = useState<NotificationResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [processingId, setProcessingId] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [page, setPage] = useState(1);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    notificationApi
      .list(tenantId, false, 1, 50)
      .then((res) => {
        if (!cancelled) {
          setItems(res.items);
          onUnreadChange?.(
            res.items.filter((item) => !item.is_read).length,
          );
        }
      })
      .catch(() => {
        if (!cancelled) setItems([]);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshKey, onUnreadChange]);

  // Keep this identity stable: SettlementConfirmAction reports completion
  // through it, and a new identity on every render would re-trigger its
  // effect loop.
  const handleActionComplete = useCallback(() => {
    setRefreshKey((key) => key + 1);
  }, []);

  const unread = items.filter((item) => !item.is_read).length;
  const view = paginate(items, page, 5);

  const markRead = useCallback(
    async (id: string) => {
      setProcessingId(id);
      try {
        await notificationApi.markRead(tenantId, id);
        setRefreshKey((key) => key + 1);
      } catch {
        toast.error(t("share.portal.loadFailed"));
      } finally {
        setProcessingId(null);
      }
    },
    [tenantId, t],
  );

  const markAllRead = useCallback(async () => {
    try {
      await notificationApi.markAllRead(tenantId);
      setRefreshKey((key) => key + 1);
    } catch {
      toast.error(t("share.portal.loadFailed"));
    }
  }, [tenantId, t]);

  const action = (
    <div className="flex items-center gap-2">
      {unread > 0 ? (
        <>
          <span className="text-[11px] font-medium text-primary">
            {t("share.portal.unreadCount", { count: unread })}
          </span>
          <Button
            size="sm"
            variant="ghost"
            className="h-7 rounded-lg text-xs"
            onClick={() => void markAllRead()}
          >
            <CheckCheck className="mr-1.5 h-3.5 w-3.5" />
            {t("share.portal.markAllRead")}
          </Button>
        </>
      ) : null}
      <PortalPager
        page={view.page}
        pages={view.pages}
        onPageChange={setPage}
      />
    </div>
  );

  return (
    <>
      {!user?.is_ghost ? (
        <details className="duo-glass mt-4 rounded-[var(--duo-radius)] px-4 py-3">
          <summary className="cursor-pointer text-xs font-medium text-muted-foreground">
            {t("share.portal.notificationChannels")}
          </summary>
          <div className="pt-3">
            <NotificationPreferencesCard t={t} />
          </div>
        </details>
      ) : null}

      <PortalSection
        title={t("share.portal.notifications")}
        empty={t("share.portal.noNotifications")}
        isEmpty={!isLoading && items.length === 0}
        action={action}
      >
      {isLoading && items.length === 0 ? (
        <p className="py-8 text-center text-sm text-muted-foreground">
          {t("share.portal.loading")}
        </p>
      ) : (
        view.items.map((notification) => (
          <div key={notification.id} className="flex flex-col gap-1 py-3">
            <div className="flex items-start justify-between gap-3">
              <button
                type="button"
                onClick={() => {
                  if (!notification.is_read) void markRead(notification.id);
                }}
                className="flex min-w-0 items-start gap-2 text-left"
              >
                {!notification.is_read ? (
                  <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-primary" />
                ) : null}
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-foreground">
                    {notification.title}
                  </p>
                  {notification.message ? (
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      {notification.message}
                    </p>
                  ) : null}
                </div>
              </button>
              <span className="shrink-0 text-[11px] text-muted-foreground">
                {new Date(notification.created_at).toLocaleDateString(
                  intlLocale,
                  { month: "short", day: "numeric" },
                )}
              </span>
            </div>
            <NotificationSettlementCard
              notification={notification}
              preferShareLink
            />
            <div
              className={processingId === notification.id ? "opacity-60" : ""}
            >
              <NotificationActionRenderer
                notification={notification}
                onActionComplete={handleActionComplete}
                factory={notificationActionFactory}
                compact
              />
            </div>
          </div>
        ))
        )}
      </PortalSection>
    </>
  );
}
