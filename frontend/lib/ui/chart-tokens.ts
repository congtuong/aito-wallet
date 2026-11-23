// Chrome colours shared by every Recharts surface.
//
// These are CSS custom-property references, not resolved colours, and that is
// deliberate: Recharts writes them into SVG presentation attributes and inline
// tooltip styles, where `var(--token)` resolves in Chrome and WebKit and
// re-resolves the instant the theme attribute flips. Resolving to hex at
// render time is the bug this replaced — `ThemeProvider` applies
// `data-theme` in an effect *after* the render that produced the colour, so a
// live toggle kept the previous theme's snapshot.
export const CHART_CHROME = {
  /** Axis tick labels and other small chart text. */
  axis: "var(--muted-foreground)",
  /** Grid lines and axis rules. */
  grid: "var(--border)",
  /** Card colour, used to separate donut slices. */
  card: "var(--card)",
  /** Hover band behind a bar. */
  cursor: "var(--muted)",
  /** "Money leaves the member" series. */
  negative: "var(--destructive)",
  /** "Money arrives" series. */
  positive: "var(--signal-success)",
} as const;

/** Tooltip styles; spread into Recharts' `contentStyle`/label/item props. */
export function chartTooltipStyles() {
  return {
    contentStyle: {
      backgroundColor: "var(--popover)",
      border: "1px solid var(--border)",
      borderRadius: 8,
      fontSize: 12,
    },
    labelStyle: { color: "var(--popover-foreground)" },
    itemStyle: { color: "var(--popover-foreground)" },
  };
}
