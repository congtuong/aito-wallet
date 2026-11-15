"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
} from "@/components/parts/ui/dropdown-menu";
import { NotificationBellButton } from "@/components/notifications/parts/NotificationBellButton";
import { NotificationDropdownHeader } from "@/components/notifications/parts/NotificationDropdownHeader";
import { NotificationList } from "@/components/notifications/parts/NotificationList";
import { useLocale } from "@/components/members/context/locale-context";
import { notificationApi } from "@/lib/api";
import type { NotificationResponse } from "@/components/notifications/types/notification";

/**
 * Tenant-scoped notification bell for the share portal. It deliberately uses
 * `notificationApi.list(tenantId, …)` rather than the user-scoped global feed:
 * a PIN-only ghost has no `users` row, so `/notifications/me` would 401.
 */
export function PortalNotificationsBell({
  tenantId,
  unreadCount,
  onUnreadChange,
  onOpenAll,
}: {
  tenantId: string;
  unreadCount: number;
  onUnreadChange: (count: number) => void;
  onOpenAll: () => void;
}) {
  const { t } = useLocale();
  const [items, setItems] = useState<NotificationResponse[]>([]);
  const [isMarkingAll, setIsMarkingAll] = useState(false);
  const [open, setOpen] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      const res = await notificationApi.list(tenantId, true, 1, 10);
      setItems(res.items);
      onUnreadChange(res.total);
    } catch {
      // The bell is decorative when the feed is unavailable; the
      // notifications view surfaces the real error.
    }
  }, [tenantId, onUnreadChange]);

  useEffect(() => {
    void load();
    const interval = setInterval(() => void load(), 30_000);
    return () => clearInterval(interval);
  }, [load]);

  useEffect(() => {
    if (open) void load();
  }, [open, load]);

  const markAllRead = async () => {
    setIsMarkingAll(true);
    try {
      await notificationApi.markAllRead(tenantId);
      await load();
      toast.success(t("notifications.toast.allMarked"));
    } catch {
      toast.error(t("notifications.toast.markAllFailed"));
    } finally {
      setIsMarkingAll(false);
    }
  };

  const markRead = async (id: string) => {
    try {
      await notificationApi.markRead(tenantId, id);
      await load();
    } catch {
      toast.error(t("notifications.toast.updateFailed"));
    }
  };

  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <NotificationBellButton unreadCount={unreadCount} compact />
      <DropdownMenuContent
        align="end"
        className="w-80 rounded-[2rem] border-primary/5 bg-background/95 p-2 shadow-2xl backdrop-blur-xl"
      >
        <NotificationDropdownHeader
          unreadCount={unreadCount}
          isMarkingAll={isMarkingAll}
          onMarkAllRead={() => void markAllRead()}
        />
        <DropdownMenuSeparator className="bg-primary/5" />
        <div className="custom-scrollbar max-h-[400px] overflow-y-auto py-2">
          <NotificationList
            notifications={items}
            listRef={listRef}
            tenantId={tenantId}
            onMarkRead={(id) => void markRead(id)}
            onActionComplete={() => void load()}
            preferShareLink
          />
        </div>
        <DropdownMenuSeparator className="bg-primary/5" />
        <DropdownMenuItem
          onSelect={() => {
            setOpen(false);
            onOpenAll();
          }}
          className="mt-2 rounded-xl px-3 py-2 text-sm font-medium"
        >
          {t("share.portal.nav.notifications")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
