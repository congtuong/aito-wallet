"use client";

import {
  Bell,
  CalendarDays,
  Home,
  KeyRound,
  LogOut,
  Receipt,
  Send,
  Trophy,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import { cn } from "@/components/parts/helpers/utils";
import { SidebarCollapseToggle } from "@/components/parts/SidebarCollapseToggle";
import { SidebarFooterToggles } from "@/components/parts/SidebarFooterToggles";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useLocale } from "@/components/members/context/locale-context";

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
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-primary shadow-sm">
            <Trophy className="h-5 w-5 text-primary-foreground" />
          </div>
          {!isCollapsed ? (
            <div className="min-w-0 leading-tight">
              <p className="truncate text-sm font-semibold tracking-tight text-foreground">
                CourtPay
              </p>
              <p className="truncate text-[11px] font-medium text-muted-foreground">
                {tenantName}
              </p>
            </div>
          ) : null}
        </div>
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
  onLogout,
}: {
  tenantName: string;
  onLogout: () => void;
}) {
  const { t } = useLocale();
  return (
    <header className="duo-glass-strong relative z-50 mx-3 mt-3 flex h-14 items-center justify-between rounded-2xl px-3 md:hidden">
      <div className="flex min-w-0 items-center gap-2">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-primary shadow-sm">
          <Trophy className="h-4 w-4 text-primary-foreground" />
        </div>
        <div className="min-w-0 leading-tight">
          <p className="text-sm font-semibold tracking-tight text-foreground">
            CourtPay
          </p>
          <p className="truncate text-[11px] font-medium text-muted-foreground">
            {tenantName}
          </p>
        </div>
      </div>
      <div className="flex items-center gap-1">
        <LocaleToggle isCollapsed />
        <ThemeToggle isCollapsed />
        <button
          type="button"
          onClick={onLogout}
          aria-label={t("common.logout")}
          className="duo-press flex h-9 w-9 items-center justify-center rounded-full text-muted-foreground hover:bg-foreground/5 hover:text-foreground"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </header>
  );
}

export function PortalMobileNav({
  active,
  onSelect,
}: {
  active: PortalView;
  onSelect: (view: PortalView) => void;
}) {
  const { t } = useLocale();
  return (
    <nav className="duo-glass-strong fixed inset-x-3 bottom-3 z-40 flex items-center gap-0.5 rounded-3xl p-1.5 md:hidden">
      {PORTAL_NAV_VIEWS.map((view) => {
        const Icon = view.icon;
        const selected = view.value === active;
        return (
          <button
            key={view.value}
            type="button"
            onClick={() => onSelect(view.value)}
            className={cn(
              "duo-press relative flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-2xl px-1 py-1.5 text-[9px] font-medium leading-tight transition-colors",
              selected
                ? "bg-primary/12 text-primary"
                : "text-muted-foreground hover:bg-foreground/5",
            )}
          >
            <Icon className="h-4 w-4" />
            <span className="w-full truncate text-center">{t(view.shortKey)}</span>
          </button>
        );
      })}
    </nav>
  );
}
