"use client";
import { useEffect, useState, useRef } from "react";

// Module-level cache survives unmount/remount within the same browser session.
// Returns stale data instantly, then refreshes in the background.
const CACHE = new Map<string, { ts: number; data: unknown }>();
const TTL_MS = 60_000;

function read(url: string): { ts: number; data: unknown } | undefined {
  return CACHE.get(url);
}

function write(url: string, data: unknown) {
  CACHE.set(url, { ts: Date.now(), data });
}

interface Options<T> {
  initial?: T;
  skip?: boolean;
  onSuccess?: (data: T) => void;
}

interface Result<T> {
  data: T | null;
  isLoading: boolean;
  error: Error | null;
  refresh: () => void;
}

// SWR-style hook. First render: returns cached (stale OK) data instantly.
// In background: revalidates and updates state.
export function useCachedFetch<T = unknown>(
  url: string | null,
  opts: Options<T> = {},
): Result<T> {
  const { initial, skip, onSuccess } = opts;
  const initialCache = url ? read(url) : undefined;
  const [data, setData] = useState<T | null>(
    (initialCache?.data as T) ?? initial ?? null,
  );
  const [isLoading, setLoading] = useState<boolean>(
    !skip && !initialCache,
  );
  const [error, setError] = useState<Error | null>(null);
  const [tick, setTick] = useState(0);
  const onSuccessRef = useRef(onSuccess);
  useEffect(() => {
    onSuccessRef.current = onSuccess;
  });
  useEffect(() => {
    if (skip || !url) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setLoading(false);
      return;
    }
    let cancelled = false;
    const cached = read(url);

    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json() as Promise<T>;
      })
      .then((fresh) => {
        if (cancelled) return;
        write(url, fresh);
        setData(fresh);
        setLoading(false);
        onSuccessRef.current?.(fresh);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err : new Error(String(err)));
        setLoading(false);
        // Keep cached data if available; otherwise leave null.
        if (!cached) setData(null);
      });

    return () => {
      cancelled = true;
    };
  }, [url, skip, tick]);

  return {
    data,
    isLoading,
    error,
    refresh: () => setTick((n) => n + 1),
  };
}

export function clearCachedFetch(url: string) {
  CACHE.delete(url);
}
