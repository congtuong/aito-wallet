"use client";

import { useEffect, useState } from "react";

/**
 * Keeps a component mounted for `delayMs` after `show` flips to `false`,
 * so the SidePanel's exit animation can play out before the parent unmounts.
 *
 * Pair with SidePanel:
 *   const keepMounted = useDelayedUnmount(open);
 *   if (!keepMounted) return null;
 *   return <SidePanel open={open} onClose={...}>...</SidePanel>;
 */
export function useDelayedUnmount(show: boolean, delayMs = 260): boolean {
  const [mounted, setMounted] = useState(show);
  const [prevShow, setPrevShow] = useState(show);

  // React 19: track transitions during render instead of calling setState
  // synchronously inside an effect body (which triggers cascading renders).
  // When `show` flips back to true we re-mount immediately; the effect below
  // owns only the delayed-unmount path.
  if (show !== prevShow) {
    setPrevShow(show);
    if (show) setMounted(true);
  }

  useEffect(() => {
    if (show) return;
    const timer = window.setTimeout(() => setMounted(false), delayMs);
    return () => window.clearTimeout(timer);
  }, [show, delayMs]);

  return mounted;
}
