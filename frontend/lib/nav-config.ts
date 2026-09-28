import {
  LayoutDashboard,
  Wallet,
  Users,
  Settings,
  HelpCircle,
  Trophy,
  CalendarDays,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  labelKey: string;
  icon: LucideIcon;
}

// Tenant-scoped nav (dashboard / finance / community / events / settings).
export const tenantNavItems = (tenantId: string, t: (k: string) => string): NavItem[] => [
  { href: `/t/${tenantId}/dashboard`, labelKey: "common.dashboard", icon: LayoutDashboard },
  { href: `/t/${tenantId}/finance`, labelKey: "common.finance", icon: Wallet },
  { href: `/t/${tenantId}/members`, labelKey: "common.community", icon: Users },
  { href: `/t/${tenantId}/calendar`, labelKey: "common.events", icon: CalendarDays },
  { href: `/t/${tenantId}/settings`, labelKey: "common.settings", icon: Settings },
];

// Global nav (user guide etc) — not tenant-scoped.
export const globalNavItems = (t: (k: string) => string): NavItem[] => [
  { href: "/guide", labelKey: "common.userGuide", icon: HelpCircle },
];

// Convenience: tenant + global combined, used by Sidebar + mobile dropdown.
export const allNavItems = (
  tenantId: string | undefined,
  t: (k: string) => string,
): NavItem[] => [
  ...(tenantId ? tenantNavItems(tenantId, t) : []),
  ...globalNavItems(t),
];

// App branding icon reused in mobile header.
export { Trophy as BrandIcon };
