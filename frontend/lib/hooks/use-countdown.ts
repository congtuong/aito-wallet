"use client";

import { useEffect, useState } from "react";

/**
 * Tick-down to a target epoch-ms deadline. Returns:
 *  - `seconds` floor-seconds remaining (0 once expired)
 *  - `expired` true once the deadline passes
 *
 * Re-runs on `intervalMs` so the surfaced text stays fresh. Defaults to 1s
 * to keep a 00:00 countdown legible; pass 1000 for compact minute-only UIs.
 */
export function useCountdown(
  deadline: number | null,
  intervalMs = 1000,
): { seconds: number; expired: boolean } {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (deadline == null) return;
    // Skip interval when already past — caller can drop the component.
    // `now` deliberately NOT in the dep list: including it would tear
    // down and re-create the interval every tick. The interval reads
    // `Date.now()` fresh each fire so it stays accurate.
    if (deadline <= Date.now()) return;
    const handle = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(handle);
  }, [deadline, intervalMs]);

  if (deadline == null) return { seconds: 0, expired: false };
  const remaining = Math.max(0, Math.floor((deadline - now) / 1000));
  return { seconds: remaining, expired: remaining === 0 };
}
