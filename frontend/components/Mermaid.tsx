"use client";

import { useEffect, useRef } from "react";
import mermaid from "mermaid";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";

mermaid.initialize({
  startOnLoad: true,
  theme: "base",
  themeVariables: {
    primaryColor: "#0f172a",
    primaryTextColor: "#fff",
    primaryBorderColor: "#0f172a",
    lineColor: "#64748b",
    secondaryColor: "#10b981",
    tertiaryColor: "#fff",
    edgeLabelBackground: "#f8fafc",
  },
  securityLevel: "loose",
  fontFamily: "var(--font-sans)",
});

interface MermaidProps {
  chart: string;
}

export function Mermaid({ chart }: MermaidProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const renderChart = async () => {
      if (ref.current) {
        // Clear previous content
        ref.current.innerHTML = chart;

        try {
          await mermaid.run({
            nodes: [ref.current]
          });

          // Animation logic
          const svg = ref.current.querySelector("svg");
          if (svg) {
            svg.style.overflow = "visible";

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
          }
        } catch (error) {
          console.error("Mermaid error:", error);
        }
      }
    };

    renderChart();
  }, [chart]);

  return (
    <div className="mermaid flex justify-center bg-white p-8 rounded-3xl border border-slate-200 shadow-inner overflow-x-auto" ref={ref}>
      {chart}
    </div>
  );
}
