"use client";

import { useMemo } from "react";

import { useTheme } from "@/lib/context/theme-context";
import { resolveTokenColor } from "@/lib/ui/resolve-token-color";

/**
 * Chrome colours for Recharts surfaces: axes, grid lines, tooltips.
 *
 * The theme tokens are `oklch(...)` with alpha, and Recharts writes these
 * straight into SVG presentation attributes, which cannot resolve
 * `var(--token)`. Wrapping a token in `hsl(...)` — as the charts used to — is
 * simply invalid: the browser falls back to black, which is invisible on the
 * dark theme's near-black card. So every token is flattened to a concrete hex
 * here, and the hook depends on the effective theme so a toggle re-resolves
 * instead of keeping the colours of the previous theme.
 */
export interface ChartTheme {
  /** Axis tick labels and other small text. */
  axis: string;
  /** Grid lines and axis rules. */
  grid: string;
  /** Card colour, used to separate donut slices. */
  card: string;
  tooltipBackground: string;
  tooltipBorder: string;
  tooltipText: string;
  /** Hover band behind a bar. */
  cursor: string;
}

/**
 * Fallbacks when the cascade cannot be read (SSR, tests, a first paint before
 * styles land). They follow the effective theme so a chart is never rendered
 * with dark chrome on a light card or vice versa.
 */
const FALLBACK_LIGHT: ChartTheme = {
  axis: "#6b7280",
  grid: "rgba(100, 116, 139, 0.25)",
  card: "#ffffff",
  tooltipBackground: "#ffffff",
  tooltipBorder: "rgba(100, 116, 139, 0.3)",
  tooltipText: "#111827",
  cursor: "rgba(100, 116, 139, 0.12)",
};

const FALLBACK_DARK: ChartTheme = {
  axis: "#9ca3af",
  grid: "rgba(148, 163, 184, 0.28)",
  card: "#111827",
  tooltipBackground: "#111827",
  tooltipBorder: "rgba(148, 163, 184, 0.4)",
  tooltipText: "#f9fafb",
  cursor: "rgba(148, 163, 184, 0.18)",
};

export function useChartTheme(): ChartTheme {
  const { theme } = useTheme();
  return useMemo(() => {
    const fallback = theme === "dark" ? FALLBACK_DARK : FALLBACK_LIGHT;
    const pick = (token: string, key: keyof ChartTheme) =>
      resolveTokenColor(token) ?? fallback[key];
    return {
      axis: pick("--muted-foreground", "axis"),
      grid: pick("--border", "grid"),
      card: pick("--card", "card"),
      tooltipBackground: pick("--popover", "tooltipBackground"),
      tooltipBorder: pick("--border", "tooltipBorder"),
      tooltipText: pick("--popover-foreground", "tooltipText"),
      cursor: pick("--muted", "cursor"),
    };
  }, [theme]);
}
