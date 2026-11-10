"use client";

import Link from "next/link";
import type { RefObject } from "react";
import {
  Building2,
  Ellipsis,
  HelpCircle,
  LogOut,
  Plus,
  Trophy,
  User,
} from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { NotificationPopover } from "@/components/NotificationPopover";
import { useLocale } from "@/components/members/context/locale-context";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";
import type { TenantListResponse } from "@/components/settings/types/tenant";

interface Props {
  tenantId?: string;
  tenantName?: string;
  tenants: TenantListResponse[];
  /** The active tab's label, shown under the group name. */
  activeLabel: string;
  onLogout: () => void;
  /** The scroll-progress line GSAP writes to. */
  progressRef: RefObject<HTMLDivElement | null>;
}

/**
 * iOS-style compact navigation bar for the owner/admin shell.
 *
 * Edge-to-edge and translucent, inset by the device's safe area rather than
 * floating inside it. Leading: the group (the app's context). Trailing: the
 * notification bell and one "more" button. Navigation itself lives in the
 * bottom tab bar; appearance toggles live in this menu, not in the bar.
 */
export function AppMobileHeader({
  tenantId,
  tenantName,
  tenants,
  activeLabel,
  onLogout,
  progressRef,
}: Props) {
  const { t } = useLocale();

  return (
    <header className="relative z-50 shrink-0 md:hidden">
      <div className="duo-glass-strong border-b border-border/50 px-4 pt-[env(safe-area-inset-top)]">
        <div className="flex h-11 items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary shadow-sm">
              <Trophy className="h-4 w-4 text-primary-foreground" />
            </div>
            <div className="min-w-0 leading-tight">
              <p className="truncate text-[15px] font-semibold tracking-tight text-foreground">
                {tenantName ?? t("common.courtpay")}
              </p>
              <p className="truncate text-[11px] font-medium text-muted-foreground">
                {activeLabel}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-0.5">
            <NotificationPopover compact tenantId={tenantId} />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-9 w-9 rounded-full"
                  aria-label={t("app.mobile.navigation")}
                >
                  <Ellipsis className="h-5 w-5" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                align="end"
                sideOffset={8}
                className="w-72 rounded-2xl border border-border bg-popover/95 p-2 shadow-2xl backdrop-blur-xl"
              >
                <DropdownMenuLabel className="px-3 py-1.5 text-xs font-medium text-muted-foreground">
                  {t("app.nav.myGroups")}
                </DropdownMenuLabel>
                <div className="max-h-48 overflow-y-auto">
                  {tenants.map((tenant) => (
                    <DropdownMenuItem
                      key={tenant.id}
                      asChild
                      className={`mb-0.5 rounded-xl p-2.5 ${
                        tenant.id === tenantId
                          ? "bg-primary/10 text-primary"
                          : "hover:bg-muted"
                      }`}
                    >
                      <Link
                        href={`/t/${tenant.id}/dashboard`}
                        className="flex items-center gap-3"
                      >
                        <Building2 className="h-4 w-4 shrink-0" />
                        <span className="truncate font-medium">
                          {tenant.name}
                        </span>
                      </Link>
                    </DropdownMenuItem>
                  ))}
                  <DropdownMenuItem
                    asChild
                    className="mb-0.5 rounded-xl p-2.5 text-primary hover:bg-primary/10"
                  >
                    <Link href="/t/new" className="flex items-center gap-3">
                      <Plus className="h-4 w-4 shrink-0" />
                      <span className="font-medium">
                        {t("app.nav.joinGroup")}
                      </span>
                    </Link>
                  </DropdownMenuItem>
                </div>

                <DropdownMenuSeparator className="opacity-50" />
                <DropdownMenuItem asChild className="rounded-xl p-2.5">
                  <Link href="/profile" className="flex items-center gap-3">
                    <User className="h-4 w-4" />
                    <span className="font-medium">{t("app.nav.profile")}</span>
                  </Link>
                </DropdownMenuItem>
                <DropdownMenuItem asChild className="rounded-xl p-2.5">
                  <Link href="/guide" className="flex items-center gap-3">
                    <HelpCircle className="h-4 w-4" />
                    <span className="font-medium">{t("common.userGuide")}</span>
                  </Link>
                </DropdownMenuItem>

                <DropdownMenuSeparator className="opacity-50" />
                <div className="flex items-center justify-between px-3 py-1.5">
                  <span className="text-xs font-medium text-muted-foreground">
                    {t("app.nav.appearance")}
                  </span>
                  <div className="flex items-center gap-1">
                    <LocaleToggle isCollapsed />
                    <ThemeToggle isCollapsed />
                  </div>
                </div>

                <DropdownMenuSeparator className="opacity-50" />
                <DropdownMenuItem
                  onClick={onLogout}
                  className="rounded-xl p-2.5 font-medium text-destructive focus:bg-destructive/10 focus:text-destructive"
                >
                  <LogOut className="mr-2 h-4 w-4" />
                  <span>{t("app.nav.signOut")}</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </div>

      {/* Liquid scroll-progress line — scaleX is written by GSAP. */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-px overflow-hidden">
        <div ref={progressRef} className="duo-progress h-full w-full" />
      </div>
    </header>
  );
}
