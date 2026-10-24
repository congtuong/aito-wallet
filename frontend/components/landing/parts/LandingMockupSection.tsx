"use client";

import type React from "react";
import { CheckCircle2, Zap } from "lucide-react";
import type { LandingTranslator } from "../landing-types";

interface LandingMockupSectionProps {
  t: LandingTranslator;
  mockupSectionRef: React.RefObject<HTMLDivElement | null>;
  mockupRef: React.RefObject<HTMLDivElement | null>;
  floatLeftRef: React.RefObject<HTMLDivElement | null>;
  floatRightRef: React.RefObject<HTMLDivElement | null>;
}

export function LandingMockupSection({
  t,
  mockupSectionRef,
  mockupRef,
  floatLeftRef,
  floatRightRef,
}: LandingMockupSectionProps) {
  return (
    <>
    {/* Mockup Showcase Section */}
    <section ref={mockupSectionRef} className="w-full relative bg-slate-50 py-20 md:py-32 z-10 overflow-hidden min-h-screen flex flex-col items-center justify-center dark:bg-card/50">

      {/* Section Header */}
      <div className="text-center space-y-4 md:space-y-6 max-w-3xl px-4 mb-12 md:mb-20 relative z-40">
         <h2 className="text-3xl xs:text-4xl sm:text-5xl md:text-6xl font-black text-foreground tracking-tighter dark:text-white">
           {t("landing.mockup.title", { name: "@@@" }).split("@@@")[0]}
           <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-500 to-teal-600">
             {t("landing.mockup.group")}
           </span>
           {t("landing.mockup.title", { name: "@@@" }).split("@@@")[1]}
         </h2>
         <p className="text-muted-foreground text-lg md:text-xl font-medium dark:text-muted-foreground">
           {t("landing.mockup.desc")}
         </p>
      </div>

      <div className="w-full max-w-6xl mx-auto px-4 relative h-[600px] md:h-[700px] flex justify-center items-start">
      {/* Left Floating Badge (Notification) */}
      <div ref={floatLeftRef} className="absolute left-0 lg:-left-12 top-20 z-30 hidden md:flex">
        <div className="flex items-center gap-3 bg-card/95 backdrop-blur-xl p-4 pr-6 rounded-2xl shadow-[0_20px_50px_-10px_rgba(0,0,0,0.15)] border border-white/50 dark:bg-muted/95 dark:border-white/10">
          <div className="w-10 h-10 rounded-full bg-emerald-100 flex items-center justify-center">
              <CheckCircle2 className="w-5 h-5 text-accent" />
            </div>
            <div className="text-left">
              <p className="text-sm font-bold text-foreground">{t("landing.mockup.notification.title")}</p>
              <p className="text-xs font-semibold text-accent">{t("landing.mockup.notification.desc")}</p>
            </div>
          </div>
        </div>

        {/* Desktop Mockup (Hidden on Mobile) */}
        <div
          ref={mockupRef}
          className="relative w-full max-w-5xl rounded-2xl md:rounded-[2rem] border border-border/50 bg-card/80 backdrop-blur-3xl overflow-hidden shadow-[0_0_0_1px_rgba(0,0,0,0.02)] aspect-[16/10] sm:aspect-[16/9] hidden md:flex flex-col transform-gpu z-10 dark:bg-muted/80 dark:border-white/10"
        >
          {/* Fake Browser Header */}
          <div className="h-12 border-b border-slate-100 bg-card/50 flex items-center px-4 gap-4 shrink-0">
            <div className="flex gap-2">
              <div className="w-3 h-3 rounded-full bg-rose-400" />
              <div className="w-3 h-3 rounded-full bg-amber-400" />
              <div className="w-3 h-3 rounded-full bg-emerald-400" />
            </div>
            <div className="h-6 w-64 bg-muted/50 rounded-md mx-auto border border-border/50 flex items-center justify-center gap-2 text-[10px] text-muted-foreground font-medium tracking-wide">
              {t("landing.mockup.header.url")}
            </div>
          </div>

          {/* Detailed Fake Desktop UI */}
          <div className="flex-1 p-6 flex gap-6 bg-slate-50/50 overflow-hidden dark:bg-card/50">
            {/* Sidebar */}
            <div className="w-56 hidden lg:flex flex-col gap-6 shrink-0">
              <div className="text-sm font-black text-slate-800 px-4 dark:text-slate-200">{t("landing.mockup.sidebar.groupName")}</div>
              <div className="space-y-1">
                <div className="h-10 w-full bg-card rounded-xl shadow-sm border border-slate-100 flex items-center px-4 gap-3 text-sm font-semibold text-accent">
                  <div className="w-5 h-5 rounded bg-emerald-100 flex items-center justify-center"><Zap className="w-3 h-3" /></div>
                  {t("landing.mockup.sidebar.dashboard")}
                </div>
                <div className="h-10 w-full rounded-xl flex items-center px-4 gap-3 text-sm font-medium text-muted-foreground hover:bg-muted/50">
                  <div className="w-5 h-5 rounded bg-muted" />
                  {t("landing.mockup.sidebar.cashouts")}
                </div>
                <div className="h-10 w-full rounded-xl flex items-center px-4 gap-3 text-sm font-medium text-muted-foreground hover:bg-muted/50">
                  <div className="w-5 h-5 rounded bg-muted" />
                  {t("landing.mockup.sidebar.members")}
                </div>
              </div>

              <div className="mt-auto p-4 bg-gradient-to-br from-blue-50 to-indigo-50 rounded-2xl border border-blue-100/50 space-y-2">
                <div className="text-xs font-bold text-blue-900">{t("landing.mockup.sidebar.totalDebt")}</div>
                <div className="text-xl font-black text-accent">2,450,000 ₫</div>
                <div className="text-[10px] text-blue-500 font-medium">{t("landing.mockup.sidebar.pending")}</div>
              </div>
            </div>

            {/* Main Content Area */}
            <div className="flex-1 flex flex-col gap-6 overflow-hidden">
              <div className="flex items-center justify-between">
                <div className="text-xl font-bold text-slate-800">{t("landing.mockup.content.title")}</div>
                <div className="px-3 py-1.5 bg-card text-white rounded-lg text-xs font-bold shadow-sm">
                  {t("landing.mockup.content.new")}
                </div>
              </div>

              {/* Top Stats Row */}
              <div className="flex gap-4">
                <div className="flex-1 bg-card rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col justify-between relative overflow-hidden">
                  <div className="absolute top-0 right-0 w-32 h-32 bg-emerald-100/30 rounded-full blur-2xl -translate-y-1/2 translate-x-1/2" />
                  <div className="text-xs font-bold text-muted-foreground uppercase tracking-wider relative z-10">{t("landing.mockup.content.toReceive")}</div>
                  <div className="mt-4 space-y-1 relative z-10">
                    <div className="text-3xl font-black text-slate-800">+1,200,000 ₫</div>
                    <div className="text-xs font-medium text-accent flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" /> {t("landing.mockup.content.verified")}
                    </div>
                  </div>
                </div>
                <div className="flex-1 bg-card rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col justify-between relative overflow-hidden">
                  <div className="absolute top-0 right-0 w-32 h-32 bg-rose-100/30 rounded-full blur-2xl -translate-y-1/2 translate-x-1/2" />
                  <div className="text-xs font-bold text-muted-foreground uppercase tracking-wider relative z-10">{t("landing.mockup.content.toPay")}</div>
                  <div className="mt-4 space-y-1 relative z-10">
                    <div className="text-3xl font-black text-slate-800">-350,000 ₫</div>
                    <div className="text-xs font-medium text-destructive">{t("landing.mockup.content.pending")}</div>
                  </div>
                </div>
              </div>

              {/* List View */}
              <div className="flex-1 bg-card rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col gap-4 min-h-0">
                <div className="text-sm font-bold text-slate-800">{t("landing.mockup.content.activity")}</div>
                <div className="flex-1 overflow-hidden flex flex-col gap-2">
                  <div className="flex items-center justify-between p-3 rounded-xl border border-slate-100/50 bg-slate-50/50">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-full bg-emerald-100 flex items-center justify-center text-accent font-bold text-xs">TN</div>
                      <div>
                        <div className="text-sm font-bold text-slate-800">Transfer from Tuan</div>
                        <div className="text-xs text-muted-foreground">Sat, 14 Oct</div>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-black text-accent">+450,000 ₫</div>
                      <div className="text-[9px] font-bold text-emerald-500 bg-emerald-50 px-2 py-0.5 rounded-full inline-block mt-1 uppercase tracking-wider">Completed</div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between p-3 rounded-xl border border-slate-100/50 bg-slate-50/50">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-full bg-destructive/10 flex items-center justify-center text-destructive font-bold text-xs">M</div>
                      <div>
                        <div className="text-sm font-bold text-slate-800">Paid Court Fee (Minh)</div>
                        <div className="text-xs text-muted-foreground">Fri, 13 Oct</div>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-black text-slate-800">-350,000 ₫</div>
                      <div className="text-[9px] font-bold text-destructive bg-destructive/10 px-2 py-0.5 rounded-full inline-block mt-1 uppercase tracking-wider">Pending</div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Mobile Phone Mockup (Primary on Mobile, Floating on Desktop) */}
        <div
          ref={floatRightRef}
          className="md:absolute relative mx-auto md:right-0 lg:-right-4 md:top-40 z-30 flex w-72 h-[550px] md:w-64 md:h-[500px]"
        >
          <div className="w-full h-full bg-card border-[6px] border-slate-900 rounded-[2.5rem] shadow-[0_30px_80px_-20px_rgba(0,0,0,0.3)] overflow-hidden flex flex-col relative dark:bg-card dark:border-border">
            {/* Dynamic Island / Notch */}
            <div className="absolute top-0 left-1/2 -translate-x-1/2 w-24 h-6 bg-card rounded-b-xl z-50" />

            {/* Mobile UI Content */}
            <div className="flex-1 bg-slate-50 pt-10 px-4 flex flex-col gap-4 dark:bg-card/50">
              <div className="text-center space-y-1 mb-2">
                <h3 className="text-lg font-black text-foreground dark:text-white">{t("landing.mockup.mobile.title")}</h3>
                <p className="text-[10px] font-medium text-muted-foreground">{t("landing.mockup.sidebar.groupName")}</p>
              </div>

              <div className="bg-card rounded-2xl p-4 shadow-sm border border-slate-100 dark:bg-muted dark:border-white/5">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider mb-2">Money to Pay</p>
                <div className="flex justify-between items-start mb-3">
                  <div>
                    <p className="font-bold text-sm text-slate-800 dark:text-slate-200">Court Fee</p>
                    <p className="text-[10px] text-muted-foreground dark:text-muted-foreground">To: <span className="font-bold text-slate-700 dark:text-slate-300">Minh Host</span></p>
                  </div>
                  <p className="text-sm font-black text-destructive">-350,000 ₫</p>
                </div>
                <div className="w-full bg-card text-white rounded-xl py-2 flex items-center justify-center gap-2 text-xs font-bold shadow-md">
                  <span className="w-4 h-4 rounded bg-card/20 flex items-center justify-center">📷</span>
                  {t("landing.mockup.mobile.scan")}
                </div>
              </div>

              <div className="bg-card rounded-2xl p-4 shadow-sm border border-slate-100 opacity-60 dark:bg-muted dark:border-white/5">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider mb-2">Money to Pay</p>
                <div className="flex justify-between items-start">
                  <div>
                    <p className="font-bold text-sm text-slate-800 dark:text-slate-200">Shuttlecocks</p>
                    <p className="text-[10px] text-muted-foreground dark:text-muted-foreground">To: <span className="font-bold text-slate-700 dark:text-slate-300">Minh Host</span></p>
                  </div>
                  <p className="text-sm font-black text-destructive">-120,000 ₫</p>
                </div>
              </div>
            </div>

            {/* Home Indicator */}
            <div className="h-1 w-20 bg-slate-300 rounded-full mx-auto my-2 absolute bottom-1 left-1/2 -translate-x-1/2 z-50" />
          </div>
        </div>
      </div>
    </section>
    </>
  );
}
