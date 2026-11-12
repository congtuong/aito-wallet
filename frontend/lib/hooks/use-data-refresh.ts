"use client";

import { useEffect } from "react";

/** Fired when a write outside the page tree (the app-shell quick actions)
 *  landed and mounted lists must refetch. */
export const DATA_REFRESH_EVENT = "courtpay:data-refresh";

export function emitDataRefresh(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(DATA_REFRESH_EVENT));
}

/** Re-run *onRefresh* whenever a data change is announced. */
export function useDataRefresh(onRefresh: () => void): void {
  useEffect(() => {
    const handler = () => onRefresh();
    window.addEventListener(DATA_REFRESH_EVENT, handler);
    return () => window.removeEventListener(DATA_REFRESH_EVENT, handler);
  }, [onRefresh]);
}
