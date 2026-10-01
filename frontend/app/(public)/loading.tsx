// W1.2c — (public) loading boundary. Skeleton shown while a ghost-portal
// share page streams in.

import { Loader2 } from "lucide-react";

export default function PublicLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="Loading"
      className="flex min-h-[40vh] items-center justify-center"
    >
      <div className="flex flex-col items-center gap-3">
        <Loader2 className="h-7 w-7 animate-spin text-primary" />
        <span className="text-sm font-medium text-muted-foreground">
          Loading…
        </span>
      </div>
    </div>
  );
}
