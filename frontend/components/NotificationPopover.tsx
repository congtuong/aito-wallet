"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { Bell, Loader2, CheckCheck, Inbox } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { notificationApi, memberApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import type { NotificationResponse } from "@/lib/types";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { gsap } from "gsap";
import { useRef } from "react";

interface NotificationPopoverProps {
  tenantId?: string;
  isCollapsed?: boolean;
}

export function NotificationPopover({ tenantId, isCollapsed }: NotificationPopoverProps) {
  const { user } = useAuth();
  const [notifications, setNotifications] = useState<NotificationResponse[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [isMarkingAll, setIsMarkingAll] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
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
  }, [notifications]);

  const loadNotifications = useCallback(async () => {
    if (!user) return;

    try {
      if (tenantId) {
        // Tenant-specific view
        const membersRes = await memberApi.list(tenantId, 1, 100);
        const member = findCurrentTenantMember(membersRes.items, user.id);
        if (!member) return;

        const res = await notificationApi.list(tenantId, member.id, true);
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
    const interval = setInterval(loadNotifications, 30000);
    return () => clearInterval(interval);
  }, [loadNotifications]);

  const handleMarkAllRead = async () => {
    if (!user) return;
    if (!tenantId) {
      toast.info("Please mark notifications as read individually for now in global view");
      return;
    }

    setIsMarkingAll(true);
    try {
      const membersRes = await memberApi.list(tenantId, 1, 1000);
      const member = findCurrentTenantMember(membersRes.items, user.id);
      if (!member) return;

      await notificationApi.markAllRead(tenantId, member.id);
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
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className={cn(
            "relative rounded-xl bg-card/50 border border-primary/5 hover:bg-primary/5 transition-all group",
            isCollapsed ? "h-9 w-9" : "h-12 w-12 rounded-2xl"
          )}
        >
          <Bell className={cn("text-muted-foreground group-hover:text-primary transition-colors", isCollapsed ? "h-4 w-4" : "h-5 w-5")} />
          {unreadCount > 0 && (
            <span className={cn(
              "absolute flex items-center justify-center rounded-full bg-primary text-[10px] font-bold text-primary-foreground shadow-lg shadow-primary/20 animate-in zoom-in",
              isCollapsed ? "top-0.5 right-0.5 h-3.5 w-3.5 text-[8px]" : "top-3 right-3 h-4 w-4"
            )}>
              {unreadCount > 9 ? "9+" : unreadCount}
            </span>
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-80 rounded-[2rem] p-2 border-primary/5 shadow-2xl bg-background/95 backdrop-blur-xl"
      >
        <div className="flex items-center justify-between px-4 py-3">
          <DropdownMenuLabel className="p-0 text-sm font-black uppercase tracking-widest text-muted-foreground">
            Notifications
          </DropdownMenuLabel>
          {unreadCount > 0 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleMarkAllRead}
              disabled={isMarkingAll}
              className="h-8 rounded-xl text-[10px] font-bold uppercase tracking-tight hover:bg-primary/10 hover:text-primary"
            >
              {isMarkingAll ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <CheckCheck className="mr-1 h-3 w-3" />
              )}
              Mark All
            </Button>
          )}
        </div>
        <DropdownMenuSeparator className="bg-primary/5" />

        <div className="max-h-[400px] overflow-y-auto py-2 custom-scrollbar">
          {notifications.length === 0 ? (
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
          ) : (
            <div ref={listRef} className="space-y-1 px-1">
              {notifications.map((notification) => (
                <div
                  key={notification.id}
                  className="notification-item group relative flex flex-col gap-1 rounded-2xl p-4 hover:bg-primary/5 transition-all cursor-pointer border border-transparent hover:border-primary/10"
                  onClick={() => handleMarkRead(notification.id, notification.tenant_id)}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-0.5">
                      {notification.tenant_name && (
                        <p className="text-[9px] font-black uppercase tracking-wider text-primary/60">
                          {notification.tenant_name}
                        </p>
                      )}
                      <h4 className="text-xs font-bold leading-none group-hover:text-primary transition-colors">
                        {notification.title}
                      </h4>
                    </div>
                    <span className="text-[10px] text-muted-foreground whitespace-nowrap">
                      {new Date(notification.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                    </span>
                  </div>
                  <p className="text-[11px] text-muted-foreground leading-relaxed line-clamp-2">
                    {notification.message}
                  </p>

                  {notification.notif_metadata?.actions && notification.notif_metadata.actions.length > 0 && (
                    <div className="flex flex-wrap gap-2 mt-2" onClick={(e) => e.stopPropagation()}>
                      {notification.notif_metadata.actions.map((action) => (
                        <Button
                          key={action.id}
                          variant={action.variant}
                          size="sm"
                          className="h-7 px-3 text-[10px] font-bold rounded-lg"
                          onClick={async () => {
                            try {
                              await notificationApi.callAction(
                                action.method,
                                action.url,
                                action.payload
                              );
                              toast.success(`${action.label} thành công`);
                              handleMarkRead(notification.id, notification.tenant_id);
                            } catch (err: unknown) {
                              toast.error(err instanceof Error ? err.message : `Lỗi: ${action.label}`);
                            }
                          }}
                        >
                          {action.label}
                        </Button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <DropdownMenuSeparator className="bg-primary/5" />
        <div className="p-2">
          <Link
            href={tenantId ? `/t/${tenantId}/notifications` : "/notifications"}
            className={cn(
              buttonVariants({ variant: "ghost" }),
              "w-full h-10 rounded-xl text-xs font-bold hover:bg-primary/5 flex items-center justify-center"
            )}
          >
            View All Activity
          </Link>
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
