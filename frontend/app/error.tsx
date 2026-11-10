"use client";

// W1.2c — root error boundary. Catches unhandled errors in route segments
// below the root layout (root-layout errors need app/global-error.tsx).
// Retry re-renders the segment.

import { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";

export default function RootError({
  error,
  retry,
}: {
  error: Error & { digest?: string };
  retry: () => void;
}) {
  const { t } = useLocale();

  useEffect(() => {
    console.error("[app/error.tsx] unhandled error:", error);
  }, [error]);

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card variant="elevated" className="w-full max-w-md">
        <CardHeader>
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-destructive/10 text-destructive">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <CardTitle>{t('app.error.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t('app.error.body')}
          </p>
          {error.digest ? (
            <p className="font-mono text-xs text-muted-foreground/70">
              {t('app.refLabel')}: {error.digest}
            </p>
          ) : null}
          <Button onClick={retry} variant="primary-glow" className="w-full">
            <RotateCcw className="mr-2 h-4 w-4" />
            {t('app.error.retry')}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
