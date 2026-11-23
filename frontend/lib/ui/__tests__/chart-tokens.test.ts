import { describe, expect, test } from "bun:test";

import { CHART_CHROME, chartTooltipStyles } from "../chart-tokens";

/**
 * These values are handed to Recharts, which writes them into SVG
 * presentation attributes and inline styles. They must stay CSS variable
 * references: resolving them to hex at render time snapshots the theme that
 * was active *before* `ThemeProvider` applied `data-theme` in its effect, so
 * a live toggle kept painting the previous theme.
 */
describe("chart tokens", () => {
  test("chrome is always a live CSS variable reference", () => {
    const values = Object.values(CHART_CHROME);
    expect(values.length).toBeGreaterThan(0);
    for (const value of values) {
      expect(value.startsWith("var(--")).toBe(true);
      expect(value).not.toContain("hsl(");
    }
  });

  test("labels track the muted-foreground token, not a fixed colour", () => {
    expect(CHART_CHROME.axis).toBe("var(--muted-foreground)");
  });

  test("tooltip styles follow the popover tokens", () => {
    const { contentStyle, labelStyle, itemStyle } = chartTooltipStyles();
    expect(contentStyle.backgroundColor).toBe("var(--popover)");
    expect(contentStyle.border).toContain("var(--border)");
    expect(labelStyle.color).toBe("var(--popover-foreground)");
    expect(itemStyle.color).toBe("var(--popover-foreground)");
  });
});
