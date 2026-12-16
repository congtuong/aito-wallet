"use client";
import { Activity } from "react";

interface Props {
  /** Stable identity for this panel. Changing it intentionally remounts. */
  tabKey: string;
  /**
   * Hidden panels stay mounted inside <Activity> so their state and DOM
   * survive tab switches; only effects are torn down while hidden.
   */
  active?: boolean;
  children: React.ReactNode;
  /**
   * Optional accessibility wiring. When `panelId` and `tabId` are provided the
   * wrapper renders with `role="tabpanel"` + `aria-labelledby={tabId}` so AT
   * users hear the panel switch announced.
   */
  panelId?: string;
  tabId?: string;
}

// Each tab owns one TabTransition. Render visited panels side by side and
// toggle `active` instead of mounting only the active child: keeping the
// panel mounted preserves state and DOM, so switching back does not remount
// components, refetch data, or replay entrance animations.
export function TabTransition({
  tabKey,
  active = true,
  children,
  panelId,
  tabId,
}: Props) {
  const a11yProps =
    panelId && tabId
      ? ({ role: "tabpanel", id: panelId, "aria-labelledby": tabId } as const)
      : ({} as const);

  return (
    <Activity mode={active ? "visible" : "hidden"}>
      <div key={tabKey} {...a11yProps}>
        {children}
      </div>
    </Activity>
  );
}
