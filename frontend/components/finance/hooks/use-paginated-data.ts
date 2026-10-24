import { useCallback, useEffect, useRef, useState } from "react";
import type { PaginatedData } from "@/lib/api/http";

interface UsePaginatedDataOptions<T> {
  fetcher: (page: number, pageSize: number) => Promise<PaginatedData<T>>;
  pageSize?: number;
  deps?: unknown[];
}

interface UsePaginatedDataReturn<T> {
  items: T[];
  totalPages: number;
  loading: boolean;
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
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSizeState] = useState(initialPageSize);
  const [refreshKey, setRefreshKey] = useState(0);

  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  }, [fetcher]);


  useEffect(() => {
    let cancelled = false;
    // Flip loading synchronously inside the effect — the previous version did
    // this during render, which React 19 concurrent rendering may drop,
    // leaving the list looking "done" while a refetch is actually in flight.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);

    fetcherRef
      .current(page, pageSize)
      .then((res) => {
        if (!cancelled) {
          setItems(res.items);
          setTotalPages(res.pages);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setItems([]);
          setTotalPages(0);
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

  return { items, totalPages, loading, page, pageSize, setPage, setPageSize, refresh };
}
