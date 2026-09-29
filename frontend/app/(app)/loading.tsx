// W1.2c — (app) loading boundary. Skeleton shown while an authenticated
// page segment streams in. Layout-level auth/tenant guards run before this,
// so this only fires inside the actual page subtree.

import { Loader2 } from "lucide-react";

export default function AppLoading() {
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
          Loading workspace…
        </span>
      </div>
    </div>
  );
}
