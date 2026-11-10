"use client";

// W1.2c — (app) 404. Reached when notFound() fires inside an authenticated
// route. Common cases: missing member id, missing event id.

import Link from "next/link";
import { ArrowLeft, SearchX } from "lucide-react";
import { buttonVariants } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";

export default function AppNotFound() {
  const { t } = useLocale();

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card variant="elevated" className="w-full max-w-md text-center">
        <CardHeader className="items-center">
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-muted text-muted-foreground">
            <SearchX className="h-5 w-5" />
          </div>
          <CardTitle>{t('app.itemNotFound.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t('app.itemNotFound.body')}
          </p>
          <Link
            href="/"
            className={buttonVariants({ variant: "primary-glow" })}
          >
            <ArrowLeft className="mr-2 h-4 w-4" />
            {t('app.itemNotFound.back')}
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
