"use client";

import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";

interface AccountDetailsCardProps {
  userId: string;
  userCreatedAt: string;
  accessToken?: string | null;
  t: (key: string) => string;
}

export function AccountDetailsCard({
  userId,
  userCreatedAt,
  accessToken,
  t,
}: AccountDetailsCardProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between py-2 border-b">
        <span className="text-sm text-muted-foreground">
          {t("profile.details.userId")}
        </span>
        <span className="text-sm font-mono text-foreground">
          {userId}
        </span>
      </div>
      <div className="flex items-center justify-between py-2 border-b">
        <span className="text-sm text-muted-foreground">
          {t("profile.details.memberSince")}
        </span>
        <span className="text-sm text-foreground">
          {new Date(userCreatedAt).toLocaleDateString(intlLocale)}
        </span>
      </div>
      <div className="flex items-center justify-between py-2">
        <span className="text-sm text-muted-foreground">
          {t("profile.details.authToken")}
        </span>
        <span className="text-sm font-mono text-xs text-foreground truncate max-w-[200px]">
          {accessToken
            ? `${accessToken.slice(0, 10)}...`
            : t("profile.details.tokenUnavailable")}
        </span>
      </div>
    </div>
  );
}
