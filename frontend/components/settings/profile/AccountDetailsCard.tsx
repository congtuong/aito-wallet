"use client";

import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";

interface AccountDetailsCardProps {
  userId: string;
  userCreatedAt: string;
  t: (key: string) => string;
}

export function AccountDetailsCard({
  userId,
  userCreatedAt,
  t,
}: AccountDetailsCardProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between border-b py-2">
        <span className="text-sm text-muted-foreground">
          {t("profile.details.userId")}
        </span>
        <span className="font-mono text-sm text-foreground">
          {userId}
        </span>
      </div>
      <div className="flex items-center justify-between py-2">
        <span className="text-sm text-muted-foreground">
          {t("profile.details.memberSince")}
        </span>
        <span className="text-sm text-foreground">
          {new Date(userCreatedAt).toLocaleDateString(intlLocale)}
        </span>
      </div>
    </div>
  );
}
