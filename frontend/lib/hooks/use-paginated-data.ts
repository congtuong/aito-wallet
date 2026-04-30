import { useCallback, useEffect, useRef, useState } from "react";
import type { PaginatedData } from "@/lib/api";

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

  // Sync loading state when dependencies change to avoid cascading renders in useEffect
  const currentDeps = [page, pageSize, refreshKey, ...deps];
  const [prevDeps, setPrevDeps] = useState(currentDeps);
  if (currentDeps.length !== prevDeps.length || currentDeps.some((d, i) => d !== prevDeps[i])) {
    setPrevDeps(currentDeps);
    setLoading(true);
  }

  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  }, [fetcher]);


  useEffect(() => {
    let cancelled = false;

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
