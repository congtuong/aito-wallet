"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { QrCode, Receipt, Scale } from "lucide-react";

import { useLocale } from "@/components/members/context/locale-context";
import { cn } from "@/components/parts/helpers/utils";

type Props =
  | {
      /** Wordmark + content only — for the loading and missing-link states. */
      minimal: true;
      groupName?: never;
      children: ReactNode;
    }
  | {
      minimal?: false;
      /** The group the link belongs to; the page hero on desktop. */
      groupName: string;
      children: ReactNode;
    };

function Wordmark() {
  return (
    <Link
      href="/"
      className="inline-flex items-center gap-2 rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <span
        aria-hidden="true"
        className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-lg font-bold text-primary-foreground"
      >
        C
      </span>
      <span className="text-xl font-bold tracking-tight text-foreground">
        CourtPay
      </span>
    </Link>
  );
}

/**
 * The invitation page: the group identity and what is inside the group on
 * the left, the action card on the right. On a phone the order is hero, card,
 * then the feature list — the action is never below a wall of marketing copy.
 *
 * `minimal` drops the hero and features so the loading and missing-link
 * states stay one small card, not a half-filled invitation.
 */
export function InvitationShell(props: Props) {
  const { children } = props;
  const { t } = useLocale();

  if (props.minimal) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center px-4 py-16">
        <div className="w-full max-w-md">
          <div className="mb-6 flex justify-center">
            <Wordmark />
          </div>
          {children}
        </div>
      </div>
    );
  }

  const { groupName } = props;
  const features = [
    {
      icon: Receipt,
      title: t("share.invite.feature.expenses.title"),
      body: t("share.invite.feature.expenses.body"),
    },
    {
      icon: Scale,
      title: t("share.invite.feature.balances.title"),
      body: t("share.invite.feature.balances.body"),
    },
    {
      icon: QrCode,
      title: t("share.invite.feature.settle.title"),
      body: t("share.invite.feature.settle.body"),
    },
  ];

  return (
    <div className="min-h-screen w-full px-4 py-8 sm:px-6 lg:flex lg:items-center lg:px-8">
      <div
        className={cn(
          "mx-auto grid w-full max-w-6xl grid-cols-1 gap-8",
          "lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]",
          "lg:grid-rows-[auto_1fr_auto] lg:items-center lg:gap-x-14 lg:gap-y-6",
          "lg:[grid-template-areas:'head_main'_'feat_main'_'foot_main']",
        )}
      >
        <header className="lg:[grid-area:head]">
          <Wordmark />
          <p className="mt-8 text-xs font-medium text-muted-foreground lg:mt-12">
            {t("share.eyebrow")}
          </p>
          <h1 className="mt-2 break-words text-4xl font-black leading-[1.05] tracking-tight text-balance text-foreground sm:text-5xl lg:text-6xl">
            {groupName}
          </h1>
          <p className="mt-4 max-w-md text-base leading-relaxed text-muted-foreground">
            {t("share.invite.hero")}
          </p>
        </header>

        <main className="lg:[grid-area:main] lg:self-center">{children}</main>

        <section
          aria-label={t("share.invite.featuresLabel")}
          className="lg:[grid-area:feat] lg:self-start lg:pt-2"
        >
          <ul className="grid gap-4">
            {features.map(({ icon: Icon, title, body }) => (
              <li key={title} className="flex gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-foreground">
                    {title}
                  </p>
                  <p className="mt-0.5 text-sm leading-relaxed text-muted-foreground">
                    {body}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <footer className="lg:[grid-area:foot] lg:self-end">
          <p className="text-xs leading-relaxed text-muted-foreground">
            {t("share.invite.footer")}
          </p>
        </footer>
      </div>
    </div>
  );
}
