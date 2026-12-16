"use client";

import { useEffect, useLayoutEffect, useState, useCallback } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuSeparator,
} from "@/components/parts/ui/dropdown-menu";
import { notificationApi } from "@/lib/api";
import { useAuth } from "@/components/cash-out/context/auth";
import type { NotificationResponse } from "@/components/notifications/types/notification";
import { toast } from "sonner";
import { gsap } from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { useRef } from "react";
import { NotificationBellButton } from "@/components/notifications/parts/NotificationBellButton";
import { NotificationDropdownHeader } from "@/components/notifications/parts/NotificationDropdownHeader";
import { NotificationList } from "@/components/notifications/parts/NotificationList";
import { NotificationViewAllLink } from "@/components/notifications/parts/NotificationViewAllLink";

interface NotificationPopoverProps {
  tenantId?: string;
  isCollapsed?: boolean;
  /** Borderless icon button that sits inside a shared control capsule. */
  compact?: boolean;
}

export function NotificationPopover({
  tenantId,
  isCollapsed,
  compact,
}: NotificationPopoverProps) {
  const { user } = useAuth();
  const [notifications, setNotifications] = useState<NotificationResponse[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [isMarkingAll, setIsMarkingAll] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => whenMotionAllowed(() => {
    if (notifications.length > 0 && listRef.current) {
      gsap.fromTo(
        ".notification-item",
        { x: 20, opacity: 0 },
        {
          x: 0,
          opacity: 1,
          duration: 0.4,
          stagger: 0.05,
          ease: "back.out(1.7)",
        }
      );
    }
  }), [notifications]);

  const loadNotifications = useCallback(async () => {
    if (!user) return;

    // A guest (PIN) session has no `users` row, so the user-scoped
    // global feed always answers 401. Asking for it would trigger a
    // refresh-and-logout cycle every 30 seconds for a session that is
    // perfectly valid — skip it instead.
    if (user.is_ghost) return;

    try {
      if (tenantId) {
        // Tenant-specific view: the endpoint already scopes to the caller's
        // member row, so no separate member lookup is needed.
        const res = await notificationApi.list(tenantId, true);
        setNotifications(res.items.slice(0, 10));
        setUnreadCount(res.total);
      } else {
        // Global view
        const res = await notificationApi.listGlobal(true);
        setNotifications(res.items.slice(0, 10));
        setUnreadCount(res.total);
      }
    } catch (error) {
      console.error("Failed to load notifications:", error);
    }
  }, [tenantId, user]);

  useEffect(() => {
    loadNotifications();

    // A hidden tab does not need the feed: the interval and the visibility
    // listener keep one poll per foreground window instead of background
    // request churn on phones.
    const poll = () => {
      if (document.visibilityState === "visible") void loadNotifications();
    };
    const interval = setInterval(poll, 60_000);
    document.addEventListener("visibilitychange", poll);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", poll);
    };
  }, [loadNotifications]);

  const handleMarkAllRead = async () => {
    if (!user) return;
    if (!tenantId) {
      toast.info("Please mark notifications as read individually for now in global view");
      return;
    }

    setIsMarkingAll(true);
    try {
      await notificationApi.markAllRead(tenantId);
      setNotifications([]);
      setUnreadCount(0);
      toast.success("All notifications marked as read");
    } catch (error) {
      toast.error("Failed to mark all read");
    } finally {
      setIsMarkingAll(false);
    }
  };

  const handleMarkRead = async (id: string, nTenantId: string) => {
    try {
      await notificationApi.markRead(nTenantId, id);
      setNotifications((prev) => prev.filter((n) => n.id !== id));
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch (error) {
      toast.error("Failed to mark as read");
    }
  };

  return (
    <DropdownMenu>
      <NotificationBellButton
        unreadCount={unreadCount}
        isCollapsed={isCollapsed}
        compact={compact}
      />
      <DropdownMenuContent
        align="end"
        className="w-80 rounded-[2rem] p-2 border-primary/5 shadow-2xl bg-background/95 backdrop-blur-xl"
      >
        <NotificationDropdownHeader
          unreadCount={unreadCount}
          isMarkingAll={isMarkingAll}
          onMarkAllRead={handleMarkAllRead}
        />
        <DropdownMenuSeparator className="bg-primary/5" />

        <div className="max-h-[400px] overflow-y-auto py-2 custom-scrollbar">
          <NotificationList
            notifications={notifications}
            listRef={listRef}
            tenantId={tenantId}
            onMarkRead={handleMarkRead}
            onActionComplete={(id, nTenantId) => {
              handleMarkRead(id, nTenantId);
              loadNotifications();
            }}
          />
        </div>

        <DropdownMenuSeparator className="bg-primary/5" />
        <NotificationViewAllLink />
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
