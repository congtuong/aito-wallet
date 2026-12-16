"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { notificationApi } from "@/lib/api/notification";
import type { NotificationResponse } from "@/components/notifications/types/notification";
import { toast } from "sonner";

export type NotificationFilter = "all" | "unread";

export interface UseNotificationsResult {
  items: NotificationResponse[];
  loading: boolean;
  page: number;
  pageSize: number;
  totalPages: number;
  filter: NotificationFilter;
  setFilter: (f: NotificationFilter) => void;
  setPage: (p: number) => void;
  setPageSize: (n: number) => void;
  markRead: (id: string) => Promise<void>;
  markAllRead: () => Promise<void>;
  refresh: () => void;
  markReadLocalId: string | null;
}

// Manages notification list state + mark-read side-effects for the
// global notifications page. Keeps `page`, `filter`, and loading in sync.
export function useNotifications(
  t: (key: string) => string,
  pageSize = 10,
): UseNotificationsResult {
  const [items, setItems] = useState<NotificationResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [filter, setFilter] = useState<NotificationFilter>("all");
  const [tick, setTick] = useState(0);
  const [markReadLocalId, setMarkReadLocalId] = useState<string | null>(null);
  const reqIdRef = useRef(0);

  // Reset to page 1 in the same event that changes the filter. Doing it in a
  // second effect fired a request for the old page and then a second request
  // for page 1, so the first result could briefly flash into the list.
  const changeFilter = useCallback(
    (f: NotificationFilter) => {
      if (f === filter) return;
      setFilter(f);
      setPage(1);
    },
    [filter],
  );

  useEffect(() => {
    const reqId = ++reqIdRef.current;
    setLoading(true);
    notificationApi
      .listGlobal(filter === "unread", page, pageSize)
      .then((res) => {
        if (reqId !== reqIdRef.current) return;
        setItems(res.items);
        setTotalPages(res.pages);
        setLoading(false);
      })
      .catch((err) => {
        if (reqId !== reqIdRef.current) return;
        console.error(err);
        setItems([]);
        setTotalPages(0);
        setLoading(false);
      });
  }, [filter, page, pageSize, tick]);

  const markRead = useCallback(
    async (id: string) => {
      setMarkReadLocalId(id);
      try {
        await notificationApi.markReadGlobal(id);
        toast.success(t("notifications.toast.markedRead"));
        setTick((n) => n + 1);
      } catch (error) {
        console.error(error);
        toast.error(t("notifications.toast.updateFailed"));
      } finally {
        setMarkReadLocalId(null);
      }
    },
    [t],
  );

  const markAllRead = useCallback(async () => {
    try {
      await notificationApi.markAllReadGlobal();
      toast.success(t("notifications.toast.allMarked"));
      setTick((n) => n + 1);
    } catch (error) {
      console.error(error);
      toast.error(t("notifications.toast.markAllFailed"));
    }
  }, [t]);

  const refresh = useCallback(() => setTick((n) => n + 1), []);

  return {
    items,
    loading,
    page,
    pageSize,
    totalPages,
    filter,
    setFilter: changeFilter,
    setPage,
    setPageSize: () => {
      // pageSize is fixed in the hook for simplicity; expose stub.
    },
    markRead,
    markAllRead,
    refresh,
    markReadLocalId,
  };
}
