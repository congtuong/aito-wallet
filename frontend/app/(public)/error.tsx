"use client";

// W1.2c — (public) error boundary. Catches errors inside the share
// portal. The escape hatch asks the user to request a fresh share link
// instead of leaving them trapped inside a broken view.

import { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";

export default function PublicError({
  error,
  retry,
}: {
  error: Error & { digest?: string };
  retry: () => void;
}) {
  useEffect(() => {
    console.error("[(public)/error.tsx] unhandled error:", error);
  }, [error]);

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card variant="elevated" className="w-full max-w-md">
        <CardHeader>
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-destructive/10 text-destructive">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <CardTitle>Couldn&rsquo;t load this view</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Try again. If it keeps failing, your share link may have expired —
            ask the group admin for a new one.
          </p>
          {error.digest ? (
            <p className="font-mono text-xs text-muted-foreground/70">
              ref: {error.digest}
            </p>
          ) : null}
          <Button onClick={retry} variant="primary-glow" className="w-full">
            <RotateCcw className="mr-2 h-4 w-4" />
            Try again
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
