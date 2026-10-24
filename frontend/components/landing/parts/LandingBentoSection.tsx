"use client";

import type React from "react";
import { Zap, Shield } from "lucide-react";
import type { LandingTranslator } from "../landing-types";

interface LandingBentoSectionProps {
  t: LandingTranslator;
  bentoSectionRef: React.RefObject<HTMLDivElement | null>;
  bentoRef: React.RefObject<HTMLDivElement | null>;
}

export function LandingBentoSection({
  t,
  bentoSectionRef,
  bentoRef,
}: LandingBentoSectionProps) {
  return (
    <>
    {/* Bento Grid Section (Pinned & Themed) */}
    <section ref={bentoSectionRef} className="py-12 md:py-20 px-4 relative z-10 min-h-screen border-t border-border/50 overflow-hidden flex flex-col justify-center dark:border-white/10">
      <div className="max-w-7xl mx-auto space-y-10 relative z-10 w-full">
        <div className="bento-header text-center space-y-4">
          <h2 className="text-3xl xs:text-4xl md:text-5xl font-black tracking-tighter text-foreground dark:text-white">
            {t("landing.bento.header.title")} <br className="hidden xs:block"/>
            <span className="text-accent font-bold">{t("landing.bento.header.subtitle")}</span>
          </h2>
          <p className="text-muted-foreground text-base md:text-lg max-w-2xl mx-auto font-medium dark:text-muted-foreground">
            {t("landing.bento.header.desc")}
          </p>
        </div>

        <div ref={bentoRef} className="grid grid-cols-1 md:grid-cols-3 gap-6 auto-rows-[20rem] md:auto-rows-[22rem]">

          {/* Card 1: Automated Splits (Large) */}
          <div className="md:col-span-2 group relative rounded-[2.5rem] border border-border bg-card/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-emerald-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between dark:bg-card/60 dark:border-white/10">
            <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-gradient-to-bl from-emerald-500/5 to-transparent rounded-full blur-3xl -translate-y-1/2 translate-x-1/3 group-hover:scale-110 transition-transform duration-1000" />
            <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-card shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6 dark:bg-muted dark:border-white/5">
              <Zap className="w-5 h-5 sm:w-6 sm:h-6 text-accent" />
            </div>
            <div className="relative z-10 space-y-2">
              <h3 className="text-2xl sm:text-3xl font-black tracking-tight text-foreground dark:text-white">{t("landing.bento.splits.title")}</h3>
              <p className="text-muted-foreground text-base sm:text-lg max-w-md font-medium leading-relaxed">
                {t("landing.bento.splits.desc")}
              </p>
            </div>
          </div>

          {/* Card 2: AI Scanner (Small but featured) */}
          <div className="group relative rounded-[2.5rem] border border-border bg-card/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-fuchsia-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between dark:bg-card/60 dark:border-white/10">
            <div className="absolute inset-0 bg-gradient-to-br from-fuchsia-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-700" />
            <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-card shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6 dark:bg-muted dark:border-white/5">
              <div className="relative">
                <Zap className="w-5 h-5 sm:w-6 sm:h-6 text-fuchsia-600 animate-pulse" />
                <div className="absolute inset-0 bg-fuchsia-500 blur-md opacity-40" />
              </div>
            </div>
            <div className="relative z-10 space-y-2">
              <h3 className="text-xl sm:text-2xl font-black tracking-tight text-foreground dark:text-white">{t("landing.bento.ai.title")}</h3>
              <p className="text-muted-foreground text-sm sm:text-base font-medium leading-relaxed">
                {t("landing.bento.ai.desc")}
              </p>
            </div>
          </div>

          {/* Card 3: Bulletproof Audit (Small) */}
          <div className="group relative rounded-[2.5rem] border border-border bg-card/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-blue-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between dark:bg-card/60 dark:border-white/10">
            <div className="absolute inset-0 bg-gradient-to-b from-blue-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-700" />
            <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-card shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6 dark:bg-muted dark:border-white/5">
              <Shield className="w-5 h-5 sm:w-6 sm:h-6 text-accent" />
            </div>
            <div className="relative z-10 space-y-2">
              <h3 className="text-xl sm:text-2xl font-black tracking-tight text-foreground dark:text-white">{t("landing.bento.audit.title")}</h3>
              <p className="text-muted-foreground text-sm sm:text-base font-medium leading-relaxed">
                {t("landing.bento.audit.desc")}
              </p>
            </div>
          </div>

          {/* Card 4 removed. */}
        </div>
      </div>
    </section>
    </>
  );
}
