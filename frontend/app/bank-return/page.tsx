"use client";

import Link from "next/link";

import { useLocale } from "@/components/members/context/locale-context";

/**
 * Landing route the VietQR bank-app launcher returns to.
 *
 * It is deliberately fixed and query-free: the payment dialog hands the
 * launcher only this path, never the page it was opened from (which can
 * carry a share token or a `?next=` target). Nothing here is trusted input.
 */
export default function BankReturnPage() {
  const { t } = useLocale();

  return (
    <main className="flex min-h-[100dvh] items-center justify-center px-6">
      <div className="w-full max-w-sm space-y-4 text-center">
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          {t("paymentReturn.title")}
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {t("paymentReturn.body")}
        </p>
        <Link
          href="/"
          className="inline-flex h-11 w-full items-center justify-center rounded-xl bg-primary text-sm font-bold text-primary-foreground"
        >
          {t("paymentReturn.back")}
        </Link>
      </div>
    </main>
  );
}
