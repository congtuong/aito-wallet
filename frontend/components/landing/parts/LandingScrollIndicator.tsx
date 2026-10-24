"use client";

import type React from "react";

interface LandingScrollIndicatorProps {
  scrollLineRef: React.RefObject<HTMLDivElement | null>;
}

export function LandingScrollIndicator({
  scrollLineRef,
}: LandingScrollIndicatorProps) {
  return (
    <>
    {/* Scroll Flow Indicator Line */}
    <div className="fixed left-6 md:left-12 top-0 bottom-0 w-[2px] bg-card/5 z-20 pointer-events-none hidden sm:block">
      <div ref={scrollLineRef} className="w-full bg-gradient-to-b from-blue-400 via-emerald-400 to-purple-400 rounded-full relative shadow-[0_0_10px_rgba(52,211,153,0.5)]" style={{ height: "0%" }}>
        <div className="absolute bottom-0 left-1/2 -translate-x-1/2 w-2 h-2 rounded-full bg-card border border-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.8)]" />
      </div>
    </div>
    </>
  );
}
