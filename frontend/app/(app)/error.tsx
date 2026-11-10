"use client";

// W1.2c — (app) error boundary. Catches errors inside the authenticated
// tenant-scoped route tree. Escape hatch points users back to the dashboard
// instead of leaving them stuck on an error screen.

import { useEffect } from "react";
import { AlertTriangle, ArrowLeft, RotateCcw } from "lucide-react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";

export default function AppError({
  error,
  retry,
}: {
  error: Error & { digest?: string };
  retry: () => void;
}) {
  const { t } = useLocale();

  useEffect(() => {
    console.error("[(app)/error.tsx] unhandled error:", error);
  }, [error]);

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card variant="elevated" className="w-full max-w-md">
        <CardHeader>
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-destructive/10 text-destructive">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <CardTitle>{t('app.appError.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t('app.appError.body')}
          </p>
          {error.digest ? (
            <p className="font-mono text-xs text-muted-foreground/70">
              {t('app.refLabel')}: {error.digest}
            </p>
          ) : null}
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button onClick={retry} variant="primary-glow" className="flex-1">
              <RotateCcw className="mr-2 h-4 w-4" />
              {t('app.error.retry')}
            </Button>
            <Link
              href="/"
              className={buttonVariants({
                variant: "outline",
                className: "flex-1",
              })}
            >
              <ArrowLeft className="mr-2 h-4 w-4" />
              {t('app.itemNotFound.back')}
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
