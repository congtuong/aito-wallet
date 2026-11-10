"use client";

// W1.2c — root 404. Reached when notFound() is thrown or the URL doesn't
// match any route (since v13.3.0 the root not-found handles unmatched URLs).

import Link from "next/link";
import { Home, Search } from "lucide-react";
import { buttonVariants } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";

export default function RootNotFound() {
  const { t } = useLocale();

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card variant="elevated" className="w-full max-w-md text-center">
        <CardHeader className="items-center">
          <div className="mb-2 text-5xl font-bold text-primary">404</div>
          <CardTitle>{t('app.notFound.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t('app.notFound.body')}
          </p>
          <div className="flex justify-center gap-2">
            <Link href="/" className={buttonVariants({ variant: "outline" })}>
              <Home className="mr-2 h-4 w-4" />
              {t('app.notFound.home')}
            </Link>
            <Link
              href="/t/new"
              className={buttonVariants({ variant: "primary-glow" })}
            >
              <Search className="mr-2 h-4 w-4" />
              {t('app.notFound.findGroup')}
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
