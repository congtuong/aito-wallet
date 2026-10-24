"use client";

import Link from "next/link";
import { Button } from "@/components/members/ui/button";
import {
  ArrowRight,
  ChevronRight,
  ChevronDown,
  CheckCircle2,
} from "lucide-react";
import type React from "react";
import type { UserResponse } from "@/lib/types/auth";
import type { LandingTranslator } from "../landing-types";

interface LandingHeroProps {
  user?: UserResponse | null;
  t: LandingTranslator;
  heroTextRef: React.RefObject<HTMLDivElement | null>;
}

export function LandingHero({
  user,
  t,
  heroTextRef,
}: LandingHeroProps) {
  return (
    <>
    {/* Hero Section */}
    <main className="relative flex-1 flex flex-col items-center justify-center min-h-[90vh] pt-32 pb-20 px-4 text-center perspective-[2000px] overflow-visible">

      {/* Crazy 3D Floating UI Galaxy Background */}
      <div className="absolute inset-0 z-0 flex items-center justify-center pointer-events-none" style={{ transformStyle: "preserve-3d" }}>
        <div className="hero-3d-container relative w-full max-w-6xl h-full flex items-center justify-center" style={{ transformStyle: "preserve-3d" }}>

          {/* Element 1: Top Left Glass Card */}
          <div className="absolute top-[10%] left-[5%] md:left-[15%] w-48 md:w-64 p-5 bg-card/30 backdrop-blur-3xl rounded-3xl border border-white/60 shadow-[0_20px_40px_-10px_rgba(0,0,0,0.1)] floating-item-1 dark:bg-card/30 dark:border-white/20" style={{ transform: "translateZ(-200px) rotateY(15deg) rotateX(-10deg)" }}>
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 rounded-full bg-gradient-to-br from-emerald-400 to-teal-500 shadow-lg" />
              <div className="space-y-1">
                <div className="h-3 w-20 bg-muted/40 rounded-full" />
                <div className="h-2 w-12 bg-muted/20 rounded-full" />
              </div>
            </div>
            <div className="h-16 w-full bg-card/40 rounded-xl border border-white/40" />
          </div>

          {/* Element 2: Bottom Right Receipt */}
          <div className="absolute bottom-[10%] right-[5%] md:right-[15%] w-56 md:w-72 p-6 bg-card/40 backdrop-blur-2xl rounded-[2.5rem] border border-white/60 shadow-[0_30px_60px_-15px_rgba(0,0,0,0.15)] floating-item-2 dark:bg-card/40 dark:border-white/20" style={{ transform: "translateZ(150px) rotateY(-25deg) rotateX(15deg)" }}>
            <div className="text-left space-y-4">
              <div className="h-4 w-24 bg-muted/30 rounded-full" />
              <div className="text-3xl font-black text-foreground tracking-tighter dark:text-white">-350k ₫</div>
              <div className="flex gap-2">
                <div className="h-8 w-8 rounded-full bg-rose-400 shadow-inner" />
                <div className="h-8 w-8 rounded-full bg-blue-400 shadow-inner" />
              </div>
            </div>
          </div>

          {/* Element 3: Abstract 3D Coin/Pill */}
          <div className="absolute top-[30%] right-[20%] w-24 h-12 bg-gradient-to-r from-amber-300 to-orange-400 rounded-full shadow-[0_20px_40px_rgba(251,191,36,0.4)] backdrop-blur-md border border-white/50 floating-item-3" style={{ transform: "translateZ(300px) rotateZ(45deg) rotateY(45deg)" }} />

          {/* Element 4: Floating Graph Line */}
          <div className="absolute bottom-[30%] left-[20%] w-64 h-32 floating-item-4" style={{ transform: "translateZ(50px) rotateY(30deg)" }}>
            <svg viewBox="0 0 100 50" className="w-full h-full overflow-visible drop-shadow-xl">
              <path d="M0,50 Q20,40 40,20 T80,30 T100,10" fill="none" stroke="url(#emerald-grad)" strokeWidth="4" strokeLinecap="round" />
              <defs>
                <linearGradient id="emerald-grad" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor="#34d399" />
                  <stop offset="100%" stopColor="#3b82f6" />
                </linearGradient>
              </defs>
            </svg>
          </div>
          {/* Element 5: Floating Verified Badge */}
          <div className="absolute top-[50%] left-[10%] bg-card/90 backdrop-blur-xl border border-white shadow-[0_20px_50px_-10px_rgba(0,0,0,0.15)] p-3 pr-5 rounded-full flex items-center gap-3 floating-item-5 dark:bg-card/90 dark:border-white/10" style={{ transform: "translateZ(400px) rotateY(-15deg)" }}>
            <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-indigo-500 to-purple-500 flex items-center justify-center shadow-lg shadow-purple-500/30">
              <CheckCircle2 className="w-5 h-5 text-white" />
            </div>
            <span className="text-slate-800 font-bold text-sm tracking-wide dark:text-slate-200">{t("landing.hero.floating.verified")}</span>
          </div>

          {/* Element 6: Frosted Glass Ring */}
          <div className="absolute top-[15%] right-[25%] w-32 h-32 rounded-full border-[8px] border-white/20 backdrop-blur-sm floating-item-6" style={{ transform: "translateZ(-400px) rotateX(60deg) rotateY(20deg)" }} />

          {/* Element 7: Code Snippet Card */}
          <div className="absolute bottom-[20%] right-[30%] bg-card/90 backdrop-blur-2xl p-5 rounded-2xl border border-border shadow-2xl floating-item-7" style={{ transform: "translateZ(-150px) rotateY(-30deg) rotateZ(10deg)" }}>
            <div className="flex gap-1.5 mb-3">
              <div className="w-2.5 h-2.5 rounded-full bg-destructive/100" />
              <div className="w-2.5 h-2.5 rounded-full bg-amber-500" />
              <div className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
            </div>
            <div className="font-mono text-xs text-emerald-400">const<span className="text-white"> split </span>= <span className="text-blue-400">auto()</span>;</div>
            <div className="font-mono text-xs text-muted-foreground mt-1">{t("landing.hero.floating.codeComment")}</div>
          </div>

          {/* Element 8: 3D Diamond / Cube */}
          <div className="absolute top-[40%] left-[25%] w-16 h-16 bg-gradient-to-tr from-blue-400 to-indigo-500 rounded-xl shadow-[0_0_50px_rgba(99,102,241,0.5)] floating-item-8" style={{ transform: "translateZ(250px) rotateX(45deg) rotateZ(45deg)" }} />

          {/* Element 9: CourtPay Pro Badge */}
          <div className="absolute bottom-[5%] left-[30%] bg-gradient-to-r from-slate-800 to-black p-1 rounded-full shadow-[0_10px_30px_rgba(0,0,0,0.4)] border border-border floating-item-9" style={{ transform: "translateZ(500px) rotateX(-20deg) rotateY(10deg)" }}>
            <div className="bg-gradient-to-r from-amber-200 to-yellow-500 text-foreground text-[10px] font-black px-4 py-1.5 rounded-full uppercase tracking-widest">
              {t("landing.hero.floating.pro")}
            </div>
          </div>

          {/* Element 10: Distant Purple Blur Sphere */}
          <div className="absolute top-[60%] right-[5%] w-48 h-48 bg-purple-500/30 rounded-full blur-[40px] floating-item-10" style={{ transform: "translateZ(-800px)" }} />

        </div>
      </div>

      {/* Main Hero Text (Z-index above 3D elements) */}
      <div ref={heroTextRef} className="relative z-10 max-w-5xl mx-auto space-y-8 flex flex-col items-center font-sans mt-10">

        <div className="hero-badge inline-flex items-center gap-2 px-5 py-2 rounded-full border border-slate-900/10 bg-card/90 backdrop-blur-2xl shadow-[0_10px_30px_-10px_rgba(0,0,0,0.1)] text-xs font-bold text-slate-800 uppercase tracking-widest hover:scale-105 transition-transform cursor-pointer dark:bg-card/80 dark:text-slate-200 dark:border-white/10">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse shadow-[0_0_12px_rgba(16,185,129,0.8)]" />
          {t("landing.hero.badge")}
          <ChevronRight className="w-3.5 h-3.5 ml-1 text-muted-foreground" />
        </div>

        <h1 className="text-[3.5rem] xs:text-[5rem] sm:text-[7rem] md:text-[9rem] font-black tracking-tighter leading-[0.85] flex flex-col items-center drop-shadow-xl">
          <span className="hero-title-line block text-transparent bg-clip-text bg-gradient-to-br from-slate-900 via-slate-800 to-slate-600 pb-2 xs:pb-4 mix-blend-multiply dark:from-white dark:via-slate-200 dark:to-slate-400 dark:mix-blend-normal">
            {t("landing.hero.title1")}
          </span>
          <span className="hero-title-line block text-transparent bg-clip-text bg-gradient-to-r from-emerald-500 via-teal-500 to-blue-600 pb-2 xs:pb-4 filter drop-shadow-[0_10px_20px_rgba(16,185,129,0.2)]">
            {t("landing.hero.title2")}
          </span>
        </h1>

        <p className="hero-desc text-xl md:text-3xl text-muted-foreground max-w-3xl mx-auto font-medium tracking-tight leading-snug mt-8 bg-card/30 backdrop-blur-sm p-4 rounded-3xl border border-white/50 shadow-sm dark:bg-card/30 dark:text-slate-300 dark:border-white/10">
          {t("landing.hero.desc")}
        </p>

        <div className="flex flex-col sm:flex-row gap-5 justify-center pt-12 w-full sm:w-auto relative z-20">
          <Link href={user ? "/t/new" : "/register"} className="hero-cta w-full sm:w-auto relative group">
            <div className="absolute -inset-2 bg-gradient-to-r from-emerald-400 via-teal-400 to-blue-500 rounded-full blur-lg opacity-40 group-hover:opacity-100 transition duration-500 animate-pulse-slow"></div>
            <Button size="lg" className="relative w-full h-16 rounded-full px-10 text-lg font-black bg-card text-white hover:bg-muted shadow-[0_10px_40px_-10px_rgba(0,0,0,0.5)] hover:-translate-y-1 transition-all flex items-center gap-3 dark:bg-card dark:text-foreground dark:hover:bg-muted">
              {t("landing.hero.ctaStart")} <ArrowRight className="w-5 h-5 group-hover:translate-x-1.5 transition-transform" />
            </Button>
          </Link>
          <Link href={user ? "/profile" : "/login"} className="hero-cta w-full sm:w-auto relative group">
            <div className="absolute inset-0 bg-card rounded-full shadow-[0_10px_40px_-10px_rgba(0,0,0,0.1)] group-hover:shadow-[0_20px_50px_-10px_rgba(0,0,0,0.15)] transition-shadow dark:bg-muted"></div>
            <Button size="lg" variant="outline" className="relative w-full h-16 rounded-full px-10 text-lg font-bold bg-transparent border-border text-foreground hover:bg-slate-50 transition-all hover:-translate-y-1 dark:text-white dark:border-border dark:hover:bg-muted">
              {user ? t("common.profile") : t("landing.hero.ctaSignIn")}
            </Button>
          </Link>
        </div>
      </div>

      {/* Scroll Down Indicator */}
      <div className="hero-scroll absolute bottom-10 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2 text-muted-foreground animate-bounce cursor-pointer hover:text-muted-foreground transition-colors z-30">
        <span className="text-[10px] font-bold uppercase tracking-[0.3em] opacity-60">{t("landing.hero.scroll")}</span>
        <ChevronDown className="w-5 h-5" />
      </div>
    </main>
    </>
  );
}
