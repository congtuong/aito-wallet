"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import gsap from "gsap";
import { useAuth } from "@/lib/auth";
import { memberApi, notificationApi } from "@/lib/api";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import type { MemberResponse, NotificationResponse } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Bell, CheckCheck, Loader2 } from "lucide-react";
import { PaginationControls } from "@/components/ui/pagination-controls";

type NotificationFilter = "all" | "unread";

export default function NotificationsPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { user } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [notifications, setNotifications] = useState<NotificationResponse[]>(
    [],
  );
  const [filter, setFilter] = useState<NotificationFilter>("all");
  const [isUpdating, setIsUpdating] = useState<string | null>(null);
  const [isMarkingAll, setIsMarkingAll] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [pageSize, setPageSize] = useState(5);

  const currentTenantMember = findCurrentTenantMember(members, user?.id);

  const loadNotifications = useCallback(() => {
    setIsLoading(true);

    memberApi
      .list(tenantId, 1, 100)
      .then(async (res) => {
        setMembers(res.items);
        const member = findCurrentTenantMember(res.items, user?.id);
        if (!member) {
          setNotifications([]);
          return;
        }

        const notificationsRes = await notificationApi.list(
          tenantId,
          member.id,
          filter === "unread",
          page,
          pageSize,
        );
        setNotifications(notificationsRes.items);
        setTotalPages(notificationsRes.pages);
      })
      .catch(() => toast.error("Failed to load notifications"))
      .finally(() => setIsLoading(false));
  }, [filter, tenantId, user?.id, page, pageSize]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  useEffect(() => {
    if (!containerRef.current) return;
    gsap.fromTo(
      containerRef.current.querySelectorAll("[data-notification-card]"),
      { opacity: 0, y: 16 },
      { opacity: 1, y: 0, duration: 0.35, stagger: 0.08, ease: "power2.out" },
    );
  }, [isLoading, notifications.length]);

  const handleMarkRead = async (notificationId: string) => {
    setIsUpdating(notificationId);
    try {
      await notificationApi.markRead(tenantId, notificationId);
      setNotifications((currentNotifications) => {
        if (filter === "unread") {
          return currentNotifications.filter(
            (notification) => notification.id !== notificationId,
          );
        }

        return currentNotifications.map((notification) =>
          notification.id === notificationId
            ? { ...notification, is_read: true }
            : notification,
        );
      });
      toast.success("Notification marked as read");
    } catch (error) {
      console.error(error);
      toast.error("Failed to update notification");
    } finally {
      setIsUpdating(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (!currentTenantMember) return;

    setIsMarkingAll(true);
    try {
      await notificationApi.markAllRead(tenantId, currentTenantMember.id);
      setNotifications((currentNotifications) =>
        filter === "unread"
          ? []
          : currentNotifications.map((notification) => ({
              ...notification,
              is_read: true,
            })),
      );
      toast.success("All notifications marked as read");
    } catch (error) {
      console.error(error);
      toast.error("Failed to mark notifications as read");
    } finally {
      setIsMarkingAll(false);
    }
  };

  return (
    <div ref={containerRef} className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Notifications</h1>
          <p className="text-muted-foreground">
            Stay on top of payment, transfer, and expense updates
          </p>
        </div>
        <Button
          onClick={handleMarkAllRead}
          disabled={
            isMarkingAll || notifications.length === 0 || !currentTenantMember
          }
        >
          {isMarkingAll ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <CheckCheck className="mr-2 h-4 w-4" />
          )}
          Mark All Read
        </Button>
      </div>

      <Card data-notification-card>
        <CardHeader>
          <CardTitle>Inbox</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="w-full max-w-xs space-y-2">
            <Select
              value={filter}
              onValueChange={(value) => {
                setFilter(value as NotificationFilter);
                setPage(1); // Reset to first page on filter change
              }}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All notifications</SelectItem>
                <SelectItem value="unread">Unread only</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {isLoading ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          ) : notifications.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed py-12 text-center">
              <Bell className="h-10 w-10 text-muted-foreground" />
              <div>
                <p className="font-medium">No notifications</p>
                <p className="text-sm text-muted-foreground">
                  You are all caught up for this tenant.
                </p>
              </div>
            </div>
          ) : (
            <>
              <div className="space-y-3 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar">
                {notifications.map((notification) => (
                  <div
                    key={notification.id}
                    data-notification-card
                    className="rounded-xl border bg-card/70 p-4"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div className="space-y-2">
                        <div className="flex items-center gap-2">
                          <h3 className="font-medium">{notification.title}</h3>
                          <Badge
                            variant={
                              notification.is_read ? "outline" : "default"
                            }
                          >
                            {notification.is_read ? "Read" : "Unread"}
                          </Badge>
                        </div>
                        <p className="text-sm text-muted-foreground">
                          {notification.message || "No message"}
                        </p>
                        <div className="flex items-center gap-2 text-xs text-muted-foreground">
                          <span className="capitalize">
                            {notification.type.replace(/_/g, " ")}
                          </span>
                          <span>•</span>
                          <span>
                            {new Date(notification.created_at).toLocaleString()}
                          </span>
                        </div>
                      </div>
                      {!notification.is_read && (
                        <div className="flex flex-col gap-2">
                          {notification.notif_metadata?.actions &&
                            notification.notif_metadata.actions.length > 0 && (
                              <div className="flex flex-wrap gap-2 mb-1">
                                {notification.notif_metadata.actions.map(
                                  (action) => (
                                    <Button
                                      key={action.id}
                                      variant={
                                        action.variant as
                                          | "default"
                                          | "destructive"
                                          | "outline"
                                          | "secondary"
                                          | "ghost"
                                          | "link"
                                      }
                                      size="sm"
                                      className="h-8 px-4 text-xs font-bold rounded-lg"
                                      onClick={async () => {
                                        try {
                                          await notificationApi.callAction(
                                            action.method,
                                            action.url,
                                            action.payload,
                                          );
                                          toast.success(
                                            `${action.label} thành công`,
                                          );
                                          handleMarkRead(notification.id);
                                        } catch (err: unknown) {
                                          toast.error(
                                            (err instanceof Error
                                              ? err.message
                                              : "") || `Lỗi: ${action.label}`,
                                          );
                                        }
                                      }}
                                    >
                                      {action.label}
                                    </Button>
                                  ),
                                )}
                              </div>
                            )}
                          <Button
                            variant="outline"
                            size="sm"
                            className="w-full"
                            onClick={() => handleMarkRead(notification.id)}
                            disabled={isUpdating === notification.id}
                          >
                            {isUpdating === notification.id ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              "Mark Read"
                            )}
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <PaginationControls
                currentPage={page}
                totalPages={totalPages}
                onPageChange={setPage}
                pageSize={pageSize}
                onPageSizeChange={setPageSize}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
