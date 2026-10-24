"use client";

import { useEffect, useRef } from "react";
import mermaid from "mermaid";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { resolveTokenColor } from "@/lib/ui/resolve-token-color";

/**
 * The colour slots mermaid paints the diagram with, and the CSS token each
 * one comes from.
 *
 * Mermaid parses these strings itself (through `khroma`) and cannot read
 * `var(--token)` or `oklch(...)`, so the tokens are resolved out of the
 * cascade and flattened before they are handed over. That keeps the chart on
 * the theme instead of on a hard-coded palette.
 */
const THEME_TOKENS = {
  primaryColor: "--chart-4",
  primaryTextColor: "--card-foreground",
  primaryBorderColor: "--chart-4",
  lineColor: "--muted-foreground",
  secondaryColor: "--chart-1",
  tertiaryColor: "--chart-3",
  edgeLabelBackground: "--muted",
} as const;

/**
 * Fallbacks for when a token cannot be read (no DOM yet, or a browser that
 * does not expose custom properties). These are the resolved values of the
 * light-theme tokens above, so the chart still renders in the right colours.
 */
const THEME_FALLBACKS: Record<keyof typeof THEME_TOKENS, string> = {
  primaryColor: "#6b727e", // --chart-4
  primaryTextColor: "#0c121a", // --card-foreground
  primaryBorderColor: "#6b727e", // --chart-4
  lineColor: "#5d646f", // --muted-foreground
  secondaryColor: "#21bb6f", // --chart-1
  tertiaryColor: "#0089ca", // --chart-3
  edgeLabelBackground: "#ebeff4", // --muted
};

function themeVariables(): Record<string, string> {
  const variables: Record<string, string> = {};
  for (const [slot, token] of Object.entries(THEME_TOKENS)) {
    variables[slot] =
      resolveTokenColor(token) ?? THEME_FALLBACKS[slot as keyof typeof THEME_TOKENS];
  }
  return variables;
}

function initializeMermaid() {
  mermaid.initialize({
    startOnLoad: true,
    theme: "base",
    themeVariables: themeVariables(),
    securityLevel: "loose",
    fontFamily: "var(--font-sans)",
  });
}

// The module-level call covers the SSR pass and the very first paint; the
// effect re-initialises with the tokens it can actually read, so the chart
// follows the theme.
initializeMermaid();

interface MermaidProps {
  chart: string;
}

export function Mermaid({ chart }: MermaidProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // The animation guard returns a teardown for its media-query listener;
    // the chart render itself is asynchronous, so the teardown is collected
    // here and run when the effect is cleaned up.
    let stopAnimation: (() => void) | undefined;

    const renderChart = async () => {
      if (ref.current) {
        // Re-initialise now that the document exists, so the theme colours
        // come from the tokens rather than the fallbacks.
        initializeMermaid();

        // Clear previous content
        ref.current.innerHTML = chart;

        try {
          await mermaid.run({
            nodes: [ref.current]
          });

          // The chart itself has to render whatever the reader's motion
          // preference is — only the entrance animation is optional.
          const svg = ref.current.querySelector("svg");
          if (svg) {
            svg.style.overflow = "visible";

            stopAnimation = whenMotionAllowed(() => {
              // 1. Animate nodes (rects, circles, polygons)
              const nodes = svg.querySelectorAll(".node");
              gsap.fromTo(nodes,
                { scale: 0, opacity: 0, transformOrigin: "center center" },
                {
                  scale: 1,
                  opacity: 1,
                  duration: 0.5,
                  stagger: 0.1,
                  ease: "back.out(1.7)",
                  delay: 0.5
                }
              );

              // 2. Animate edges (paths)
              const edges = svg.querySelectorAll(".edgePath path");
              edges.forEach((pathNode) => {
                const path = pathNode as SVGPathElement;
                const length = path.getTotalLength();
                gsap.fromTo(path,
                  { strokeDasharray: length, strokeDashoffset: length },
                  {
                    strokeDashoffset: 0,
                    duration: 0.8,
                    ease: E.quint,
                    delay: 0.8 // Start after nodes begin to appear
                  }
                );
              });

              // 3. Animate labels
              const labels = svg.querySelectorAll(".nodeLabel, .edgeLabel");
              gsap.fromTo(labels,
                { opacity: 0, y: 5 },
                { opacity: 1, y: 0, duration: 0.4, stagger: 0.05, delay: 1 }
              );
            });
          }
        } catch (error) {
          console.error("Mermaid error:", error);
        }
      }
    };

    renderChart();

    return () => {
      stopAnimation?.();
    };
  }, [chart]);

  return (
    <div className="mermaid flex justify-center bg-white p-8 rounded-3xl border border-slate-200 shadow-inner overflow-x-auto" ref={ref}>
      {chart}
    </div>
  );
}
