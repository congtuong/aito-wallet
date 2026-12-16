import { useCallback, useEffect, useRef, useState } from "react";
import type { PaginatedData } from "@/lib/api/http";
import { useDataRefresh } from "@/lib/hooks/use-data-refresh";

interface UsePaginatedDataOptions<T> {
  fetcher: (page: number, pageSize: number) => Promise<PaginatedData<T>>;
  pageSize?: number;
  deps?: unknown[];
}

export interface UsePaginatedDataReturn<T> {
  items: T[];
  /** Server count of every row matching the query, not just this page. */
  total: number;
  totalPages: number;
  loading: boolean;
  /** Last fetch failure. The previous page stays rendered while this is set. */
  error: string | null;
  page: number;
  pageSize: number;
  setPage: (page: number) => void;
  setPageSize: (size: number) => void;
  refresh: () => void;
}

export function usePaginatedData<T>({
  fetcher,
  pageSize: initialPageSize = 10,
  deps = [],
}: UsePaginatedDataOptions<T>): UsePaginatedDataReturn<T> {
  const [items, setItems] = useState<T[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSizeState] = useState(initialPageSize);
  const [refreshKey, setRefreshKey] = useState(0);
  // <Activity> tears down and re-runs effects when a hidden tab becomes
  // visible again while keeping hook state/DOM. Remember the completed
  // request key so reconnecting does not flip loading back on and refetch
  // the list (which flashed the inline spinner on every return to a tab).
  const loadedKeyRef = useRef<string | null>(null);

  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  }, [fetcher]);


  useEffect(() => {
    const loadKey = JSON.stringify([page, pageSize, refreshKey, ...deps]);
    if (loadedKeyRef.current === loadKey) {
      // Activity reconnect for the same query: keep the already-loaded list
      // and do not show the initial-load spinner again.
      setLoading(false);
      return;
    }
    let cancelled = false;
    // Flip loading synchronously inside the effect — the previous version did
    // this during render, which React 19 concurrent rendering may drop,
    // leaving the list looking "done" while a refetch is actually in flight.
    setLoading(true);

    fetcherRef
      .current(page, pageSize)
      .then((res) => {
        if (!cancelled) {
          setItems(res.items);
          setTotal(res.total);
          setTotalPages(res.pages);
          setError(null);
          loadedKeyRef.current = loadKey;
        }
      })
      .catch((error: unknown) => {
        // Keep the last good page: `refresh()` runs right after a money
        // action, and an empty list on a flaky GET reads as "records gone".
        if (!cancelled) {
          console.error(error);
          setError(error instanceof Error ? error.message : "Failed to load");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
    // The fetcher is captured via ref above; the deps array intentionally
    // mirrors the consumer-provided keys so any change triggers a refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, refreshKey, ...deps]);

  const setPageSize = useCallback((size: number) => {
    setPageSizeState(size);
    setPage(1);
  }, []);

  const refresh = useCallback(() => {
    setRefreshKey((prev) => prev + 1);
  }, []);

  // Quick actions live in the app shell, outside this hook's page; a create
  // there must refetch the list in view.
  useDataRefresh(refresh);

  return {
    items,
    total,
    totalPages,
    loading,
    error,
    page,
    pageSize,
    setPage,
    setPageSize,
    refresh,
  };
}
