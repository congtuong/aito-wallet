"use client";

import { useCallback, useSyncExternalStore } from "react";

/**
 * Subscribe to a CSS media query without an effect-driven first paint.
 *
 * Server snapshot is `false`, so SSR renders the unmounted branch and the
 * client resolves it after hydration. Used to keep desktop-only surfaces out
 * of the phone tree entirely (a `hidden` class still mounts hooks and
 * animations).
 */
export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const media = window.matchMedia(query);
      media.addEventListener("change", onChange);
      return () => media.removeEventListener("change", onChange);
    },
    [query],
  );
  const getSnapshot = useCallback(
    () => window.matchMedia(query).matches,
    [query],
  );
  return useSyncExternalStore(subscribe, getSnapshot, () => false);
}
