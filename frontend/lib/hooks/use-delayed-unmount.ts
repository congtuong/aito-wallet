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

  // React 19: setState during render is an anti-pattern (the panel stays
  // unmounted because the render is re-queued and the update is dropped in
  // some concurrent paths). Sync `mounted` via effect instead.
  useEffect(() => {
    if (show) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setMounted(true);
      return;
    }
    const timer = window.setTimeout(() => setMounted(false), delayMs);
    return () => window.clearTimeout(timer);
  }, [show, delayMs]);

  return mounted;
}
