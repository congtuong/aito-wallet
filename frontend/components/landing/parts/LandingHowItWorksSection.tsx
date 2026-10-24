"use client";

import type React from "react";
import type { LandingTranslator } from "../landing-types";

interface LandingHowItWorksSectionProps {
  t: LandingTranslator;
  horizontalSectionRef: React.RefObject<HTMLDivElement | null>;
  horizontalWrapperRef: React.RefObject<HTMLDivElement | null>;
}

export function LandingHowItWorksSection({
  t,
  horizontalSectionRef,
  horizontalWrapperRef,
}: LandingHowItWorksSectionProps) {
  return (
    <>
    {/* Horizontal Scroll Section (Pinned) */}
    <section ref={horizontalSectionRef} className="h-screen w-full relative overflow-hidden flex items-center z-10">
      <div className="absolute top-20 left-20 z-30">
        <h2 className="text-foreground/10 text-4xl md:text-7xl font-black tracking-tighter">{t("landing.how.title")}</h2>
      </div>
      <div ref={horizontalWrapperRef} className="flex gap-10 px-10 md:px-32 w-max h-full items-center">

        {/* Card 1 */}
        <div className="w-[85vw] sm:w-[60vw] md:w-[45vw] h-[50vh] sm:h-[60vh] shrink-0 bg-gradient-to-br from-emerald-400 to-teal-600 rounded-[2.5rem] sm:rounded-[3rem] p-8 sm:p-10 md:p-16 flex flex-col justify-end shadow-2xl relative overflow-hidden">
          <div className="absolute top-10 right-10 w-32 h-32 bg-card/20 rounded-full blur-2xl" />
          <div className="text-7xl sm:text-9xl font-black text-white/20 absolute top-6 left-6 sm:top-10 sm:left-10">01</div>
          <h3 className="text-white text-3xl sm:text-4xl md:text-6xl font-black tracking-tight relative z-10">{t("landing.how.step1.title")}</h3>
          <p className="text-emerald-100 text-lg sm:text-xl md:text-2xl mt-4 font-medium relative z-10">{t("landing.how.step1.desc")}</p>
        </div>

        {/* Card 2 */}
        <div className="w-[85vw] sm:w-[60vw] md:w-[45vw] h-[60vh] shrink-0 bg-gradient-to-br from-blue-400 to-indigo-600 rounded-[3rem] p-10 md:p-16 flex flex-col justify-end shadow-2xl relative overflow-hidden">
          <div className="absolute top-10 right-10 w-32 h-32 bg-card/20 rounded-full blur-2xl" />
          <div className="text-9xl font-black text-white/20 absolute top-10 left-10">02</div>
          <h3 className="text-white text-4xl md:text-6xl font-black tracking-tight relative z-10">{t("landing.how.step2.title")}</h3>
          <p className="text-blue-100 text-xl md:text-2xl mt-4 font-medium relative z-10">{t("landing.how.step2.desc")}</p>
        </div>

        {/* Card 3 */}
        <div className="w-[85vw] sm:w-[60vw] md:w-[45vw] h-[60vh] shrink-0 bg-gradient-to-br from-purple-400 to-pink-600 rounded-[3rem] p-10 md:p-16 flex flex-col justify-end shadow-2xl relative overflow-hidden">
          <div className="absolute top-10 right-10 w-32 h-32 bg-card/20 rounded-full blur-2xl" />
          <div className="text-9xl font-black text-white/20 absolute top-10 left-10">03</div>
          <h3 className="text-white text-4xl md:text-6xl font-black tracking-tight relative z-10">{t("landing.how.step3.title")}</h3>
          <p className="text-purple-100 text-xl md:text-2xl mt-4 font-medium relative z-10">{t("landing.how.step3.desc")}</p>
        </div>

        {/* Empty space at the end to allow scrolling past the last card smoothly */}
        <div className="w-[10vw] shrink-0" />
      </div>
    </section>
    </>
  );
}
