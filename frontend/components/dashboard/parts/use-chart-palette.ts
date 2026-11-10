"use client";

import { useMemo } from "react";

import { PIE_COLOR_TOKENS } from "@/components/dashboard/parts/dashboard-chart-data";
import { resolveTokenColors } from "@/lib/ui/resolve-token-color";

/**
 * The resolved hex chart palette.
 *
 * Recharts writes colours into an SVG `fill` attribute, which cannot resolve
 * `var(--token)`, so the tokens are flattened once per render. If the tokens
 * cannot be read at all (no layout yet), the hard-coded fallbacks keep the
 * chart readable instead of collapsing every slice onto one colour.
 */
export const CHART_PALETTE_FALLBACK = [
  "#21bb6f",
  "#e38f00",
  "#0089ca",
  "#6b727e",
  "#d64938",
  "#7a5cd6",
  "#3aa8b8",
  "#d455a0",
];

export function useChartPalette(): string[] {
  return useMemo(() => {
    const resolved = resolveTokenColors(PIE_COLOR_TOKENS);
    return resolved.length > 0 ? resolved : CHART_PALETTE_FALLBACK;
  }, []);
}
