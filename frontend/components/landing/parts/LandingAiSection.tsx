"use client";

import type React from "react";
import { Zap } from "lucide-react";
import type { LandingTranslator } from "../landing-types";

interface LandingAiSectionProps {
  t: LandingTranslator;
  aiSectionRef: React.RefObject<HTMLDivElement | null>;
}

export function LandingAiSection({
  t,
  aiSectionRef,
}: LandingAiSectionProps) {
  return (
    <>
    {/* Let AI Handle It Section (Dedicated) */}
    <section ref={aiSectionRef} className="relative w-full min-h-screen flex flex-col items-center justify-center py-32 px-4 overflow-hidden border-t border-border/50 z-10 perspective-[1500px] dark:border-white/10">
      <div className="ai-header relative z-10 text-center space-y-6 max-w-3xl mb-12 md:mb-20">
         <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-fuchsia-500/30 bg-fuchsia-500/10 text-fuchsia-600 text-[10px] sm:text-xs font-bold uppercase tracking-widest shadow-[0_0_20px_rgba(217,70,239,0.1)]">
           <Zap className="w-3.5 h-3.5 sm:w-4 sm:h-4" /> {t("landing.ai.badge")}
         </div>
         <h2 className="text-3xl xs:text-4xl sm:text-5xl md:text-7xl font-black text-foreground tracking-tighter dark:text-white">
           {t("landing.ai.title").split("AI")[0]}
           <span className="text-transparent bg-clip-text bg-gradient-to-r from-fuchsia-500 to-indigo-600">
             AI {t("landing.ai.title").split("AI")[1]}
           </span>
         </h2>
         <p className="text-muted-foreground text-lg md:text-xl lg:text-2xl font-medium dark:text-muted-foreground">
           {t("landing.ai.desc")}
         </p>
      </div>

      {/* Interactive 3D Receipt Scanner */}
      <div className="ai-receipt relative w-full max-w-md bg-card rounded-xl shadow-[0_40px_100px_-20px_rgba(0,0,0,0.15)] p-8 transform-style-3d border border-slate-100 dark:bg-muted dark:border-white/10">
        {/* The Laser */}
        <div className="absolute left-[-10%] right-[-10%] h-[3px] bg-fuchsia-500 shadow-[0_0_25px_6px_rgba(217,70,239,0.5)] z-50 animate-[scan_4s_infinite]"></div>

        {/* Receipt Header */}
        <div className="text-center mb-8 border-b border-border pb-4 dark:border-white/10">
          <h4 className="text-sm font-black text-foreground dark:text-white">{t("landing.ai.receipt.club")}</h4>
          <p className="text-[10px] text-muted-foreground font-bold">{t("landing.ai.receipt.date")}</p>
        </div>

        {/* Line Items */}
        <div className="space-y-4 relative">
          <div className="flex justify-between text-xs font-medium text-muted-foreground dark:text-muted-foreground">
            <span>{t("landing.ai.receipt.item1")}</span>
            <span>1,200,000 ₫</span>
          </div>
          <div className="flex justify-between text-xs font-medium text-muted-foreground dark:text-muted-foreground">
            <span>{t("landing.ai.receipt.item2")}</span>
            <span>360,000 ₫</span>
          </div>
          <div className="flex justify-between text-xs font-medium text-muted-foreground dark:text-muted-foreground">
            <span>{t("landing.ai.receipt.item3")}</span>
            <span>60,000 ₫</span>
          </div>
        </div>

        {/* Total */}
        <div className="flex justify-between pt-4 border-t border-slate-100 dark:border-white/5 mt-8">
          <span className="text-xl font-black text-foreground dark:text-white">{t("landing.ai.receipt.total")}</span>
          <span className="text-xl font-black text-accent">1,620,000 ₫</span>
        </div>
      </div>
    </section>
    </>
  );
}
