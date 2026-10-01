// W1.2c — root loading boundary. Skeleton shown while any route segment
// below the root layout streams in (Next.js wraps page in <Suspense>).

import { Loader2 } from "lucide-react";

export default function RootLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="Loading"
      className="flex min-h-[60vh] items-center justify-center"
    >
      <div className="flex flex-col items-center gap-3">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <span className="text-sm font-medium text-muted-foreground">
          Loading…
        </span>
      </div>
    </div>
  );
}
