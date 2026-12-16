"use client";

import { useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import gsap from "gsap";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { Badge } from "@/components/members/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import { Bell, CheckCheck, Loader2, Building2 } from "lucide-react";
import { PaginationControls } from "@/components/finance/ui/pagination-controls";
import { SlideOver } from "@/components/motion/SlideOver";
import { EmptyState } from "@/components/members/ui/empty-state";
import { NotificationDetail } from "@/components/notifications/NotificationDetail";
import { useNotifications } from "@/lib/hooks/use-notifications";
import type { NotificationFilter } from "@/lib/hooks/use-notifications";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { NotificationActionRenderer } from "@/components/notifications/NotificationActionRenderer";
import { PageHero } from "@/components/layouts/PageHero";
import { notificationActionFactory } from "@/components/notifications/handlers";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { E } from "@/lib/motion/tokens";

export default function GlobalNotificationsPage() {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const hasAnimated = useRef(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const notifications = useNotifications(t);
  const { markRead, markAllRead, markReadLocalId, filter, setFilter } =
    notifications;

  useLayoutEffect(() => {
    if (
      notifications.loading ||
      hasAnimated.current ||
      notifications.items.length === 0
    )
      return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        gsap.fromTo(
          containerRef.current!.querySelectorAll("[data-notification-card]"),
          { opacity: 0, y: 16 },
          { opacity: 1, y: 0, duration: 0.35, stagger: 0.08, ease: E.quart },
        );
      }, containerRef);
      return () => ctx.revert();
    });
  }, [notifications.loading, notifications.items.length]);

  return (
    <div ref={containerRef} className="space-y-6">
      <PageHero
        className="animate-page-in"
        icon={<Bell className="h-5 w-5" />}
        title={t("notifications.title")}
        subtitle={t("notifications.subtitleGlobal")}
        actions={
          <Button
            onClick={markAllRead}
            disabled={notifications.items.length === 0}
            className="h-9 rounded-lg"
          >
            <CheckCheck className="mr-2 h-4 w-4" />
            {t("notifications.markAllRead")}
          </Button>
        }
      />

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
            <div key={filter} className="animate-page-in">
              <EmptyState
                title={t("notifications.empty.title")}
                body={t("notifications.empty.subtitleGlobal")}
                icon={<Bell className="h-10 w-10" />}
              />
            </div>
          ) : (
            <>
              <div
                key={`${filter}-${notifications.page}`}
                className="space-y-3 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar animate-page-in"
              >
                {notifications.items.map((notification) => (
                  <div
                    key={notification.id}
                    data-notification-card
                    role="button"
                    tabIndex={0}
                    onClick={() => setSelectedId(notification.id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelectedId(notification.id);
                      }
                    }}
                    className="rounded-xl border bg-card/70 p-4 cursor-pointer hover:border-primary/40 transition-colors"
                  >
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                      <div className="min-w-0 space-y-2">
                        <div className="flex items-center gap-2 flex-wrap">
                          {notification.tenant_name && (
                            <Link
                              href={`/t/${notification.tenant_id}/dashboard`}
                              className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary hover:bg-primary/20 transition-colors"
                            >
                              <Building2 className="h-3 w-3" />
                              {notification.tenant_name}
                            </Link>
                          )}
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
                          <span>&#x2022;</span>
                          <span>
                            {new Date(notification.created_at).toLocaleString(
                              intlLocale,
                            )}
                          </span>
                        </div>
                      </div>
                      {!notification.is_read && (
                        <div
                          className="flex flex-wrap items-center gap-2 sm:flex-col sm:items-stretch"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <NotificationActionRenderer
                            notification={notification}
                            onActionComplete={(id) => {
                              void markRead(id);
                            }}
                            factory={notificationActionFactory}
                          />
                          <Button
                            variant="outline"
                            size="sm"
                            className="w-full"
                            onClick={() => void markRead(notification.id)}
                            disabled={markReadLocalId === notification.id}
                          >
                            {markReadLocalId === notification.id ? (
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

      <SlideOver
        open={selectedId !== null}
        onClose={() => setSelectedId(null)}
        side="right"
      >
        {selectedId &&
          (() => {
            const sel = notifications.items.find((n) => n.id === selectedId);
            return sel ? (
              <div className="p-4 pr-12 md:p-6">
                <NotificationDetail
                  notification={sel}
                  isUpdating={markReadLocalId === sel.id}
                  onMarkRead={(id) => void markRead(id)}
                  onActionComplete={(id) => {
                    void markRead(id);
                  }}
                  onClose={() => setSelectedId(null)}
                />
              </div>
            ) : null;
          })()}
      </SlideOver>
    </div>
  );
}
