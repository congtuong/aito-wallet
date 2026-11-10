"use client";

// W1.2c — (public) 404. Reached when a share link / share dashboard is
// missing. Most common cause: expired or revoked share token.

import { ClockAlert } from "lucide-react";
import { buttonVariants } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";

export default function PublicNotFound() {
  const { t } = useLocale();

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card variant="elevated" className="w-full max-w-md text-center">
        <CardHeader className="items-center">
          <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-muted text-muted-foreground">
            <ClockAlert className="h-5 w-5" />
          </div>
          <CardTitle>{t('app.shareExpired.title')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t('app.shareExpired.body')}
          </p>
          <a
            href="/login"
            className={buttonVariants({ variant: "primary-glow" })}
          >
            {t('app.shareExpired.signIn')}
          </a>
        </CardContent>
      </Card>
    </div>
  );
}
