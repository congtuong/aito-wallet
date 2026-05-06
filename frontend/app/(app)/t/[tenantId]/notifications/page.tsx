"use client";

import { use, useCallback, useEffect, useMemo, useRef, useState } from "react";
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
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";

type NotificationFilter = "all" | "unread";

export default function NotificationsPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { user } = useAuth();
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const hasAnimated = useRef(false);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [filter, setFilter] = useState<NotificationFilter>("all");
  const [isUpdating, setIsUpdating] = useState<string | null>(null);
  const [isMarkingAll, setIsMarkingAll] = useState(false);

  const currentMember = useMemo(
    () => findCurrentTenantMember(members, user?.id),
    [members, user?.id],
  );

  // Fetch members once on mount
  useEffect(() => {
    memberApi
      .list(tenantId, 1, 100)
      .then((res) => setMembers(res.items))
      .catch((err: unknown) => {
        console.error(err);
        toast.error(t("notifications.toast.loadMembersFailed"));
      });
  }, [tenantId, t]);

  // Paginated notifications — only fetches when currentMember is available
  const notifications = usePaginatedData<NotificationResponse>({
    fetcher: useCallback(
      (page, pageSize) =>
        notificationApi.list(
          tenantId,
          currentMember?.id || "",
          filter === "unread",
          page,
          pageSize,
        ),
      [tenantId, currentMember?.id, filter],
    ),
    deps: [tenantId, currentMember?.id, filter],
  });

  // Reset page to 1 when filter changes (avoid double-fetch race)
  const prevFilter = useRef(filter);
  useEffect(() => {
    if (prevFilter.current !== filter) {
      prevFilter.current = filter;
      notifications.setPage(1);
    }
  }, [filter, notifications]);

  // GSAP entrance animation — runs once when notifications first load
  useEffect(() => {
    if (
      notifications.loading ||
      hasAnimated.current ||
      notifications.items.length === 0
    )
      return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        containerRef.current!.querySelectorAll("[data-notification-card]"),
        { opacity: 0, y: 16 },
        { opacity: 1, y: 0, duration: 0.35, stagger: 0.08, ease: "power2.out" },
      );
    }, containerRef);
    return () => ctx.revert();
  }, [notifications.loading, notifications.items.length]);

  const handleMarkRead = async (notificationId: string) => {
    setIsUpdating(notificationId);
    try {
      await notificationApi.markRead(tenantId, notificationId);
      notifications.refresh();
      toast.success(t("notifications.toast.markedRead"));
    } catch (error) {
      console.error(error);
      toast.error(t("notifications.toast.updateFailed"));
    } finally {
      setIsUpdating(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (!currentMember) return;

    setIsMarkingAll(true);
    try {
      await notificationApi.markAllRead(tenantId, currentMember.id);
      notifications.refresh();
      toast.success(t("notifications.toast.allMarked"));
    } catch (error) {
      console.error(error);
      toast.error(t("notifications.toast.markAllFailed"));
    } finally {
      setIsMarkingAll(false);
    }
  };

  return (
    <div ref={containerRef} className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            {t("notifications.title")}
          </h1>
          <p className="text-muted-foreground">{t("notifications.subtitle")}</p>
        </div>
        <Button
          onClick={handleMarkAllRead}
          disabled={
            isMarkingAll || notifications.items.length === 0 || !currentMember
          }
        >
          {isMarkingAll ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <CheckCheck className="mr-2 h-4 w-4" />
          )}
          {t("notifications.markAllRead")}
        </Button>
      </div>

      <Card data-notification-card>
        <CardHeader>
          <CardTitle>{t("notifications.inbox")}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="w-full max-w-xs space-y-2">
            <Select
              value={filter}
              onValueChange={(value) => setFilter(value as NotificationFilter)}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">
                  {t("notifications.filter.all")}
                </SelectItem>
                <SelectItem value="unread">
                  {t("notifications.filter.unread")}
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          {notifications.loading && notifications.items.length === 0 ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          ) : notifications.items.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed py-12 text-center">
              <Bell className="h-10 w-10 text-muted-foreground" />
              <div>
                <p className="font-medium">{t("notifications.empty.title")}</p>
                <p className="text-sm text-muted-foreground">
                  {t("notifications.empty.subtitle")}
                </p>
              </div>
            </div>
          ) : (
            <>
              <div
                key={notifications.page}
                className="space-y-3 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar animate-page-in"
              >
                {notifications.items.map((notification) => (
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
                            {notification.is_read
                              ? t("notifications.status.read")
                              : t("notifications.status.unread")}
                          </Badge>
                        </div>
                        <p className="text-sm text-muted-foreground">
                          {notification.message || t("notifications.noMessage")}
                        </p>
                        <div className="flex items-center gap-2 text-xs text-muted-foreground">
                          <span className="capitalize">
                            {notification.type.replace(/_/g, " ")}
                          </span>
                          <span>•</span>
                          <span>
                            {new Date(notification.created_at).toLocaleString(
                              intlLocale,
                            )}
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
                                            t(
                                              "notifications.toast.actionSuccess",
                                              { label: action.label },
                                            ),
                                          );
                                          handleMarkRead(notification.id);
                                        } catch (err: unknown) {
                                          toast.error(
                                            (err instanceof Error
                                              ? err.message
                                              : "") ||
                                              t(
                                                "notifications.toast.actionError",
                                                { label: action.label },
                                              ),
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
                              t("notifications.markRead")
                            )}
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              <PaginationControls
                currentPage={notifications.page}
                totalPages={notifications.totalPages}
                onPageChange={notifications.setPage}
                pageSize={notifications.pageSize}
                onPageSizeChange={notifications.setPageSize}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
