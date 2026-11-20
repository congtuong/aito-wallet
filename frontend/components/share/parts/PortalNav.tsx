"use client";

import type { ReactNode } from "react";
import {
  Bell,
  CalendarDays,
  Home,
  KeyRound,
  LogOut,
  Menu,
  Receipt,
  Send,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import { cn } from "@/components/parts/helpers/utils";
import { Button } from "@/components/members/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";
import { BrandMark } from "@/components/BrandMark";
import { BrandWordmark } from "@/components/BrandWordmark";
import { SidebarCollapseToggle } from "@/components/parts/SidebarCollapseToggle";
import { SidebarFooterToggles } from "@/components/parts/SidebarFooterToggles";
import { useLocale } from "@/components/members/context/locale-context";
import { useTheme } from "@/lib/context/theme-context";
import type { ThemeMode } from "@/lib/context/theme-mode";

const THEME_OPTIONS: Array<{ value: ThemeMode; labelKey: string }> = [
  { value: "light", labelKey: "common.themeLight" },
  { value: "dark", labelKey: "common.themeDark" },
  { value: "system", labelKey: "common.themeSystem" },
];

const LANGUAGE_OPTIONS = [
  { value: "vi" as const, label: "Tiếng Việt" },
  { value: "en" as const, label: "English" },
];

export type PortalView =
  | "overview"
  | "expenses"
  | "payments"
  | "settle"
  | "events"
  | "members"
  | "notifications";

interface ViewMeta {
  value: PortalView;
  labelKey: string;
  shortKey: string;
  subtitleKey: string;
  icon: LucideIcon;
}

export const PORTAL_VIEWS: ViewMeta[] = [
  {
    value: "overview",
    labelKey: "share.portal.nav.overview",
    shortKey: "share.portal.nav.short.overview",
    subtitleKey: "share.portal.subtitle.overview",
    icon: Home,
  },
  {
    value: "expenses",
    labelKey: "share.portal.nav.expenses",
    shortKey: "share.portal.nav.short.expenses",
    subtitleKey: "share.portal.subtitle.expenses",
    icon: Receipt,
  },
  {
    value: "payments",
    labelKey: "share.portal.nav.payments",
    shortKey: "share.portal.nav.short.payments",
    subtitleKey: "share.portal.subtitle.payments",
    icon: Send,
  },
  {
    value: "settle",
    labelKey: "share.portal.nav.settle",
    shortKey: "share.portal.nav.short.settle",
    subtitleKey: "share.portal.subtitle.settle",
    icon: Wallet,
  },
  {
    value: "events",
    labelKey: "share.portal.nav.events",
    shortKey: "share.portal.nav.short.events",
    subtitleKey: "share.portal.subtitle.events",
    icon: CalendarDays,
  },
  {
    value: "members",
    labelKey: "share.portal.nav.members",
    shortKey: "share.portal.nav.short.members",
    subtitleKey: "share.portal.subtitle.members",
    icon: Users,
  },
  {
    value: "notifications",
    labelKey: "share.portal.nav.notifications",
    shortKey: "share.portal.nav.short.notifications",
    subtitleKey: "share.portal.subtitle.notifications",
    icon: Bell,
  },
];

/** The rail/bottom bar shows every view except notifications, which lives
 *  behind the header bell (same as the owner/admin app shell). */
export const PORTAL_NAV_VIEWS = PORTAL_VIEWS.filter(
  (entry) => entry.value !== "notifications",
);

export function portalViewMeta(view: PortalView): ViewMeta {
  return PORTAL_VIEWS.find((entry) => entry.value === view) ?? PORTAL_VIEWS[0];
}

interface PortalRailProps {
  tenantName: string;
  memberName: string;
  active: PortalView;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  onSelect: (view: PortalView) => void;
  onChangePin: () => void;
  onLogout: () => void;
  notifications?: ReactNode;
}

export function PortalRail({
  tenantName,
  memberName,
  active,
  isCollapsed,
  onToggleCollapse,
  onSelect,
  onChangePin,
  onLogout,
  notifications,
}: PortalRailProps) {
  const { t } = useLocale();

  return (
    <aside
      className={cn(
        "duo-rail relative z-30 hidden shrink-0 flex-col transition-[width] md:flex",
        isCollapsed ? "w-20" : "w-64",
      )}
    >
      <SidebarCollapseToggle
        isCollapsed={isCollapsed}
        onToggleCollapse={onToggleCollapse}
      />
      <div className={cn("p-4", isCollapsed && "px-2")}>
        <div className={cn("flex items-center gap-3", isCollapsed && "justify-center")}>
          <BrandMark size={40} className="rounded-2xl" />
          {!isCollapsed ? (
            <div className="min-w-0 leading-tight">
              <BrandWordmark className="block truncate text-sm font-semibold" />
              <p className="truncate text-[11px] font-medium text-muted-foreground">
                {tenantName}
              </p>
            </div>
          ) : null}
          {!isCollapsed && notifications ? (
            <div className="ml-auto shrink-0">{notifications}</div>
          ) : null}
        </div>
        {isCollapsed && notifications ? (
          <div className="mt-3 flex justify-center">{notifications}</div>
        ) : null}
        {!isCollapsed ? (
          <div className="mt-4 rounded-2xl bg-foreground/5 px-3 py-2">
            <p className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
              {t("share.portal.title")}
            </p>
            <p className="truncate text-sm font-semibold text-foreground">
              {memberName}
            </p>
          </div>
        ) : null}
      </div>

      <nav
        className={cn(
          "custom-scrollbar flex-1 space-y-1 overflow-y-auto pb-2",
          isCollapsed ? "px-2" : "px-3",
        )}
      >
        {PORTAL_NAV_VIEWS.map((view) => {
          const Icon = view.icon;
          const selected = view.value === active;
          return (
            <button
              key={view.value}
              type="button"
              onClick={() => onSelect(view.value)}
              className={cn(
                "duo-press flex w-full items-center rounded-xl py-2.5 text-left transition-colors",
                isCollapsed ? "justify-center px-0" : "gap-3 px-3",
                selected
                  ? "bg-primary/12 text-primary"
                  : "text-muted-foreground hover:bg-foreground/5 hover:text-foreground",
              )}
              title={isCollapsed ? t(view.labelKey) : undefined}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!isCollapsed ? (
                <span className="min-w-0 flex-1 truncate text-sm font-medium">
                  {t(view.labelKey)}
                </span>
              ) : null}
            </button>
          );
        })}
      </nav>

      <div
        className={cn(
          "space-y-1 border-t border-border/40 p-3",
          isCollapsed && "px-2",
        )}
      >
        <button
          type="button"
          onClick={onChangePin}
          title={isCollapsed ? t("share.portal.changePin") : undefined}
          className={cn(
            "duo-press flex w-full items-center rounded-xl py-2.5 text-left text-muted-foreground transition-colors hover:bg-foreground/5 hover:text-foreground",
            isCollapsed ? "justify-center px-0" : "gap-3 px-3",
          )}
        >
          <KeyRound className="h-4 w-4" />
          {!isCollapsed ? (
            <span className="text-sm font-medium">
              {t("share.portal.changePin")}
            </span>
          ) : null}
        </button>
        <button
          type="button"
          onClick={onLogout}
          title={isCollapsed ? t("common.logout") : undefined}
          className={cn(
            "duo-press flex w-full items-center rounded-xl py-2.5 text-left text-destructive transition-colors hover:bg-destructive/10",
            isCollapsed ? "justify-center px-0" : "gap-3 px-3",
          )}
        >
          <LogOut className="h-4 w-4" />
          {!isCollapsed ? (
            <span className="text-sm font-medium">{t("common.logout")}</span>
          ) : null}
        </button>
        <SidebarFooterToggles isCollapsed={isCollapsed} />
      </div>
    </aside>
  );
}

export function PortalMobileHeader({
  tenantName,
  memberName,
  active,
  onSelect,
  onChangePin,
  onLogout,
  notifications,
}: {
  tenantName: string;
  memberName: string;
  active: PortalView;
  onSelect: (view: PortalView) => void;
  onChangePin: () => void;
  onLogout: () => void;
  notifications?: ReactNode;
}) {
  const { t } = useLocale();
  const meta = portalViewMeta(active);

  return (
    <header className="duo-glass-strong fixed inset-x-3 top-[calc(0.75rem+env(safe-area-inset-top))] z-50 flex h-14 items-center justify-between rounded-2xl px-3 md:relative md:inset-x-auto md:top-auto md:mx-3 md:mt-3 md:hidden">
      <div className="flex min-w-0 items-center gap-2">
        <BrandMark size={34} />
        <div className="min-w-0 leading-tight">
          <p className="truncate text-sm font-semibold text-foreground">
            {tenantName}
          </p>
          <p className="truncate text-[11px] font-medium text-muted-foreground">
            {t(meta.labelKey)}
          </p>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-1">
        {notifications}
        <PortalMobileMenu
          tenantName={tenantName}
          memberName={memberName}
          active={active}
          onSelect={onSelect}
          onChangePin={onChangePin}
          onLogout={onLogout}
        />
      </div>
    </header>
  );
}

/** One menu for every mobile destination and account action. */
function PortalMobileMenu({
  tenantName,
  memberName,
  active,
  onSelect,
  onChangePin,
  onLogout,
}: {
  tenantName: string;
  memberName: string;
  active: PortalView;
  onSelect: (view: PortalView) => void;
  onChangePin: () => void;
  onLogout: () => void;
}) {
  const { t, locale, setLocale } = useLocale();
  const { mode, setMode } = useTheme();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="h-9 w-9 rounded-full"
          aria-label={t("app.mobile.navigation")}
        >
          <Menu className="h-5 w-5" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        sideOffset={8}
        className="max-h-[calc(100dvh-5rem)] w-72 overflow-y-auto rounded-2xl border border-border bg-popover/95 p-2 shadow-2xl backdrop-blur-xl"
      >
        <DropdownMenuLabel className="px-3 py-1.5">
          <p className="truncate text-sm font-semibold text-foreground">
            {memberName}
          </p>
          <p className="truncate text-[11px] font-normal text-muted-foreground">
            {tenantName}
          </p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator className="opacity-50" />

        <div className="max-h-[48vh] overflow-y-auto">
          {PORTAL_VIEWS.map((view) => {
            const Icon = view.icon;
            const selected = view.value === active;
            return (
              <DropdownMenuItem
                key={view.value}
                onSelect={() => onSelect(view.value)}
                className={cn(
                  "mb-0.5 rounded-xl p-2.5",
                  selected
                    ? "bg-primary/10 text-primary focus:bg-primary/10 focus:text-primary"
                    : "",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate font-medium">{t(view.labelKey)}</span>
              </DropdownMenuItem>
            );
          })}
        </div>

        <DropdownMenuSeparator className="opacity-50" />
        <DropdownMenuItem onSelect={onChangePin} className="rounded-xl p-2.5">
          <KeyRound className="h-4 w-4" />
          <span className="font-medium">{t("share.portal.changePin")}</span>
        </DropdownMenuItem>

        <DropdownMenuSeparator className="opacity-50" />
        <DropdownMenuLabel className="px-3 py-1.5 text-xs font-medium text-muted-foreground">
          {t("common.language")}
        </DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={locale}
          onValueChange={(value) => setLocale(value as "vi" | "en")}
        >
          {LANGUAGE_OPTIONS.map((option) => (
            <DropdownMenuRadioItem
              key={option.value}
              value={option.value}
              className="rounded-xl p-2.5"
            >
              {option.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>

        <DropdownMenuSeparator className="opacity-50" />
        <DropdownMenuLabel className="px-3 py-1.5 text-xs font-medium text-muted-foreground">
          {t("common.theme")}
        </DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={mode}
          onValueChange={(value) => setMode(value as ThemeMode)}
        >
          {THEME_OPTIONS.map((option) => (
            <DropdownMenuRadioItem
              key={option.value}
              value={option.value}
              className="rounded-xl p-2.5"
            >
              {t(option.labelKey)}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>

        <DropdownMenuSeparator className="opacity-50" />
        <DropdownMenuItem
          onSelect={onLogout}
          className="rounded-xl p-2.5 font-medium text-destructive focus:bg-destructive/10 focus:text-destructive"
        >
          <LogOut className="mr-2 h-4 w-4" />
          <span>{t("common.logout")}</span>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
