"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/components/parts/helpers/utils";
import { useLocale } from "@/components/members/context/locale-context";
import { tenantNavItems } from "@/lib/helpers/nav-config";

/**
 * iOS-style bottom tab bar for the owner/admin shell.
 *
 * Five primary destinations, always visible, with the active tab in the brand
 * colour. It is fixed to the viewport on compact screens so nested scrolling
 * (and the browser's dynamic toolbar) cannot move it; the document scroll area
 * reserves space for the bar and its home-indicator inset.
 */
export function MobileTabBar({ tenantId }: { tenantId?: string }) {
  const { t } = useLocale();
  const pathname = usePathname() ?? "";
  if (!tenantId) return null;

  const items = tenantNavItems(tenantId, t);

  return (
    <nav
      aria-label={t("app.mobile.navigation")}
      className="duo-glass-strong fixed inset-x-0 bottom-0 z-40 shrink-0 border-t border-border/50 pb-[env(safe-area-inset-bottom)] md:relative md:inset-x-auto md:bottom-auto md:hidden"
    >
      <ul className="grid h-14 grid-cols-5">
        {items.map(({ href, labelKey, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex h-full flex-col items-center justify-center gap-1 outline-none focus-visible:bg-muted/60",
                  active ? "text-primary" : "text-muted-foreground",
                )}
              >
                <Icon
                  className="h-[22px] w-[22px]"
                  strokeWidth={active ? 2.4 : 1.8}
                  aria-hidden="true"
                />
                <span className="text-[10px] font-medium leading-none">
                  {t(labelKey)}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
