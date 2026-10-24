"use client";

import { useEffect, useRef, useMemo } from "react";
import gsap from "gsap";
import {
  Trophy,
  Users,
  Wallet,
  Receipt,
  Zap,
  Shield,
  ArrowRight,
  CheckCircle2,
  Smartphone,
  Sparkles,
  ChevronRight,
  HelpCircle,
  MessageSquare,
  Repeat,
} from "lucide-react";
import { Button } from "@/components/members/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import dynamic from "next/dynamic";
import { useLocale } from "@/components/members/context/locale-context";
import { E } from "@/lib/motion/tokens";

// Mermaid (~250KB min+gzip) loads on demand; render placeholder until then.
const Mermaid = dynamic(
  () => import("@/components/Mermaid").then((m) => m.Mermaid),
  {
    ssr: false,
    loading: () => (
      <div className="flex justify-center bg-white p-8 rounded-3xl border border-slate-200 shadow-inner">
        <div className="h-24 w-24 animate-pulse rounded bg-muted" />
      </div>
    ),
  },
);

export default function GuidePage() {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);
  const stepsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const ctx = gsap.context(() => {
      // 1. Initial reveal for header
      gsap.fromTo(
        ".guide-header-content",
        { y: 60, opacity: 0 },
        { y: 0, opacity: 1, duration: 1.2, ease: "expo.out" },
      );

      // 2. Sophisticated stagger for cards
      gsap.fromTo(
        ".step-card",
        {
          y: 100,
          opacity: 0,
          rotateX: -15,
          transformOrigin: "center top",
        },
        {
          y: 0,
          opacity: 1,
          rotateX: 0,
          duration: 1.4,
          stagger: {
            amount: 0.6,
            grid: [2, 3],
            from: "start",
          },
          ease: E.quart,
          delay: 0.2,
          clearProps: "transform",
        },
      );

      // 3. Floating animation for step icons
      gsap.to(".step-icon", {
        y: -8,
        duration: 2,
        repeat: -1,
        yoyo: true,
        ease: "sine.inOut",
        stagger: {
          each: 0.2,
          from: "random",
        },
      });

      // 4. Subtle parallax for background blobs (Throttled)
      let rafId: number;
      const handleMouseMove = (e: MouseEvent) => {
        if (rafId) cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(() => {
          const { clientX, clientY } = e;
          const xPos = (clientX / window.innerWidth - 0.5) * 40;
          const yPos = (clientY / window.innerHeight - 0.5) * 40;

          gsap.to(".bg-blob", {
            x: xPos,
            y: yPos,
            duration: 1,
            ease: E.quart,
            overwrite: "auto",
          });
        });
      };
      window.addEventListener("mousemove", handleMouseMove);

      // 5. Magnetic effect for primary button
      const magneticBtn = document.querySelector(
        ".magnetic-button",
      ) as HTMLElement;

      const handleMagneticMove = (e: MouseEvent) => {
        const rect = magneticBtn.getBoundingClientRect();
        const x = e.clientX - rect.left - rect.width / 2;
        const y = e.clientY - rect.top - rect.height / 2;

        gsap.to(magneticBtn, {
          x: x * 0.3,
          y: y * 0.3,
          duration: 0.4,
          ease: E.quart,
          overwrite: "auto",
        });
      };

      const handleMagneticLeave = () => {
        gsap.to(magneticBtn, {
          x: 0,
          y: 0,
          duration: 0.6,
          ease: E.quart,
          overwrite: "auto",
        });
      };

      if (magneticBtn) {
        magneticBtn.addEventListener(
          "mousemove",
          handleMagneticMove as EventListener,
        );
        magneticBtn.addEventListener(
          "mouseleave",
          handleMagneticLeave as EventListener,
        );
      }

      // Cleanup function
      return () => {
        window.removeEventListener("mousemove", handleMouseMove);
        if (magneticBtn) {
          magneticBtn.removeEventListener(
            "mousemove",
            handleMagneticMove as EventListener,
          );
          magneticBtn.removeEventListener(
            "mouseleave",
            handleMagneticLeave as EventListener,
          );
        }
        if (rafId) cancelAnimationFrame(rafId);
      };
    }, containerRef);

    return () => ctx.revert();
  }, []);

  const steps = useMemo(
    () => [
      {
        title: t("guide.step1.title"),
        description: t("guide.step1.desc"),
        icon: Trophy,
        color: "text-blue-500",
        bg: "bg-blue-500/10",
        tips: [t("guide.step1.tip1"), t("guide.step1.tip2")],
      },
      {
        title: t("guide.step2.title"),
        description: t("guide.step2.desc"),
        icon: Users,
        color: "text-emerald-500",
        bg: "bg-emerald-500/10",
        tips: [t("guide.step2.tip1"), t("guide.step2.tip2")],
      },
      {
        title: t("guide.step3.title"),
        description: t("guide.step3.desc"),
        icon: Receipt,
        color: "text-purple-500",
        bg: "bg-purple-500/10",
        tips: [t("guide.step3.tip1"), t("guide.step3.tip2")],
      },
      {
        title: t("guide.step4.title"),
        description: t("guide.step4.desc"),
        icon: Wallet,
        color: "text-amber-500",
        bg: "bg-amber-500/10",
        tips: [t("guide.step4.tip1"), t("guide.step4.tip2")],
      },
      {
        title: t("guide.step5.title"),
        description: t("guide.step5.desc"),
        icon: Zap,
        color: "text-rose-500",
        bg: "bg-rose-500/10",
        tips: [t("guide.step5.tip1"), t("guide.step5.tip2")],
      },
    ],
    [t],
  );

  const features = useMemo(
    () => [
      {
        title: t("guide.features.ai.title"),
        desc: t("guide.features.ai.desc"),
        icon: Sparkles,
      },
      {
        title: t("guide.features.recurring.title"),
        desc: t("guide.features.recurring.desc"),
        icon: Repeat,
      },
      {
        title: t("guide.features.audit.title"),
        desc: t("guide.features.audit.desc"),
        icon: Shield,
      },
    ],
    [t],
  );

  return (
    <div ref={containerRef} className="space-y-12 pb-20">
      {/* Header */}
      <div className="guide-header-content space-y-4 max-w-3xl">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900 text-[10px] font-black uppercase tracking-widest">
          <HelpCircle className="w-3 h-3" /> {t("guide.badge")}
        </div>
        <h1 className="text-5xl font-black tracking-tighter text-slate-900 dark:text-slate-100">
          {t("guide.title")}
          <span className="text-emerald-600">{t("guide.titleHighlight")}</span>
        </h1>
        <p className="text-xl text-slate-500 dark:text-slate-400 font-medium leading-relaxed">
          {t("guide.description")}
        </p>
      </div>

      {/* Main Steps */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {steps.map((step) => {
          const Icon = step.icon;
          return (
            <Card
              key={step.title}
              className="step-card group relative overflow-hidden border-slate-200/50 dark:border-slate-800/50 hover:shadow-2xl transition-all duration-500 hover:-translate-y-1 will-change-transform dark:bg-slate-900/50"
            >
              <div
                className={`bg-blob absolute top-0 right-0 w-32 h-32 ${step.bg} rounded-full blur-2xl -translate-y-1/2 translate-x-1/2 opacity-0 group-hover:opacity-100 transition-opacity will-change-transform`}
              />
              <CardHeader>
                <div
                  className={`step-icon w-12 h-12 rounded-2xl ${step.bg} ${step.color} flex items-center justify-center mb-4 shadow-sm`}
                >
                  <Icon className="w-6 h-6" />
                </div>
                <CardTitle className="text-xl font-bold tracking-tight dark:text-slate-100">
                  {step.title}
                </CardTitle>
                <CardDescription className="text-slate-500 dark:text-slate-400 font-medium">
                  {step.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  {step.tips.map((tip, j) => (
                    <div
                      key={j}
                      className="flex items-center gap-2 text-xs font-bold text-slate-700 dark:text-slate-300"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                      {tip}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          );
        })}

        {/* Feature Highlights */}
        <Card className="step-card lg:col-span-1 bg-slate-900 text-white dark:bg-slate-950 border-none shadow-xl flex flex-col justify-center p-8 overflow-hidden relative will-change-transform">
          <div className="bg-blob absolute top-0 right-0 w-64 h-64 bg-emerald-500/20 rounded-full blur-[80px] -translate-y-1/2 translate-x-1/2 will-change-transform" />
          <CardHeader className="p-0 mb-6 relative z-10">
            <CardTitle className="text-2xl font-black tracking-tight">
              {t("guide.features.title")}
            </CardTitle>
            <CardDescription className="text-slate-400">
              {t("guide.features.desc")}
            </CardDescription>
          </CardHeader>
          <div className="space-y-6 relative z-10">
            {features.map((f, i) => {
              const Icon = f.icon;
              return (
                <div key={i} className="flex gap-4 group/item">
                  <div className="step-icon shrink-0 w-10 h-10 rounded-xl bg-white/10 flex items-center justify-center group-hover/item:bg-emerald-500 transition-colors">
                    <Icon className="w-5 h-5 text-emerald-400 group-hover/item:text-white" />
                  </div>
                  <div>
                    <p className="font-bold text-sm">{f.title}</p>
                    <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                      {f.desc}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      {/* AI & Automation Deep Dive */}
      <div className="grid md:grid-cols-2 gap-8">
        <Card className="step-card border-emerald-100 dark:border-emerald-900/30 bg-emerald-50/30 dark:bg-emerald-950/20 will-change-transform">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon w-10 h-10 rounded-full bg-emerald-500 flex items-center justify-center text-white shadow-lg">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <CardTitle className="text-lg dark:text-slate-100">
                  {t("guide.ai.title")}
                </CardTitle>
                <CardDescription className="dark:text-slate-400">
                  {t("guide.ai.subtitle")}
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-slate-600 dark:text-slate-300 font-medium">
              {t("guide.ai.intro")}
            </p>
            <ul className="space-y-3">
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700 dark:text-slate-400">
                  {t("guide.ai.point1")}
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700 dark:text-slate-400">
                  {t("guide.ai.point2")}
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700 dark:text-slate-400">
                  {t("guide.ai.point3")}
                </p>
              </li>
            </ul>
          </CardContent>
        </Card>

        <Card className="step-card border-blue-100 dark:border-blue-900/30 bg-blue-50/30 dark:bg-blue-950/20 will-change-transform">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon w-10 h-10 rounded-full bg-blue-500 flex items-center justify-center text-white shadow-lg">
                <Shield className="w-5 h-5" />
              </div>
              <div>
                <CardTitle className="text-lg dark:text-slate-100">
                  {t("guide.sepay.title")}
                </CardTitle>
                <CardDescription className="dark:text-slate-400">
                  {t("guide.sepay.subtitle")}
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-slate-600 dark:text-slate-300 font-medium">
              {t("guide.sepay.intro")}
            </p>
            <ul className="space-y-3">
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700 dark:text-slate-400">
                  {t("guide.sepay.point1")}
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700 dark:text-slate-400">
                  {t("guide.sepay.point2")}
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700 dark:text-slate-400">
                  {t("guide.sepay.point3")}
                </p>
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Deep Dive Section */}
      <div className="pt-12 border-t border-slate-200/50 dark:border-slate-800/50">
        <div className="grid md:grid-cols-2 gap-12 items-center">
          <div className="space-y-6">
            <h2 className="text-3xl font-black tracking-tight text-slate-900 dark:text-slate-100">
              {t("guide.cta.title")}
            </h2>
            <p className="text-slate-500 dark:text-slate-400 font-medium">
              {t("guide.cta.desc")}
            </p>
            <div className="flex gap-4">
              <Button className="magnetic-button rounded-full h-12 px-8 bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900 font-bold group">
                {t("guide.cta.open")}{" "}
                <ChevronRight className="w-4 h-4 ml-2 group-hover:translate-x-1 transition-transform" />
              </Button>
              <Button
                variant="outline"
                className="rounded-full h-12 px-8 font-bold dark:border-slate-700 dark:text-slate-100"
              >
                {t("guide.cta.faq")}
              </Button>
            </div>
          </div>
          <div className="relative">
            <Mermaid
              chart={`
graph TD
    A[Activity Occurs] --> B[Create Cash Out]
    B --> C{Choose Split Type}

    C -- Equal --> D[Split evenly]
    C -- Custom --> E[Manual amounts]
    C -- Percentage --> F[By % share]

    D & E & F --> G[Select Payer]
    G --> H[Close Expense]

    H -- Payer --> I[Balance +]
    H -- Participants --> J[Balance -]

    I & J --> K[Negative Balance?]

    K -- Yes --> L[Member Tops Up]
    L --> M[Verification]
    M --> N[Balance +]

    K -- No --> O[Healthy Standing]
    N & O --> P[Settled]
             `}
            />
            {/* Floating badge */}
            <div className="absolute -bottom-6 -right-6 bg-white dark:bg-slate-800 p-4 rounded-2xl shadow-xl border border-slate-100 dark:border-slate-700 max-w-[200px] hidden sm:block">
              <div className="flex items-center gap-2 mb-2">
                <MessageSquare className="w-4 h-4 text-blue-500" />
                <span className="text-[10px] font-black uppercase tracking-wider dark:text-slate-200">
                  {t("guide.expert.title")}
                </span>
              </div>
              <p className="text-[10px] font-bold text-slate-600 dark:text-slate-400 leading-tight">
                {t("guide.expert.desc")}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
