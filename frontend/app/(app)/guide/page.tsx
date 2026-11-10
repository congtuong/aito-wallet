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
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E, PRESETS, STAGGER, STAGGER_MAX_TOTAL } from "@/lib/motion/tokens";

// Mermaid (~250KB min+gzip) loads on demand; render placeholder until then.
const Mermaid = dynamic(
  () => import("@/components/Mermaid").then((m) => m.Mermaid),
  {
    ssr: false,
    loading: () => (
      <div className="flex justify-center bg-card p-8 rounded-3xl border border-border shadow-inner">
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
    // Reduced motion: the whole setup — including the infinite float and the
    // mouse parallax — never runs when the reader asked for less motion.
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        // 1. Initial reveal for header
        gsap.fromTo(
          ".guide-header-content",
          { y: 60, opacity: 0 },
          { y: 0, opacity: 1, duration: D.entrance, ease: E.expo },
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
            duration: D.entrance,
            stagger: {
              amount: STAGGER_MAX_TOTAL,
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
          ...PRESETS.GLOW_PULSE,
          stagger: {
            each: STAGGER,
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
    });
  }, []);

  const steps = useMemo(
    () => [
      {
        title: t("guide.step1.title"),
        description: t("guide.step1.desc"),
        icon: Trophy,
        color: "text-signal-info",
        bg: "bg-signal-info/10",
        tips: [t("guide.step1.tip1"), t("guide.step1.tip2")],
      },
      {
        title: t("guide.step2.title"),
        description: t("guide.step2.desc"),
        icon: Users,
        color: "text-primary",
        bg: "bg-primary/10",
        tips: [t("guide.step2.tip1"), t("guide.step2.tip2")],
      },
      {
        title: t("guide.step3.title"),
        description: t("guide.step3.desc"),
        icon: Receipt,
        color: "text-accent",
        bg: "bg-accent/10",
        tips: [t("guide.step3.tip1"), t("guide.step3.tip2")],
      },
      {
        title: t("guide.step4.title"),
        description: t("guide.step4.desc"),
        icon: Wallet,
        color: "text-signal-warning-foreground",
        bg: "bg-signal-warning-muted",
        tips: [t("guide.step4.tip1"), t("guide.step4.tip2")],
      },
      {
        title: t("guide.step5.title"),
        description: t("guide.step5.desc"),
        icon: Zap,
        color: "text-destructive",
        bg: "bg-destructive/10",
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
        <div className="inline-flex items-center gap-2 text-xs font-medium text-muted-foreground">
          <HelpCircle className="w-3.5 h-3.5" /> {t("guide.badge")}
        </div>
        <h1 className="text-5xl font-black tracking-tighter text-foreground">
          {t("guide.title")}
          <span className="text-primary">{t("guide.titleHighlight")}</span>
        </h1>
        <p className="text-xl text-muted-foreground font-medium leading-relaxed">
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
              className="step-card group relative overflow-hidden border-border hover:shadow-2xl transition-[box-shadow,transform] duration-500 hover:-translate-y-1 will-change-transform "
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
                <CardTitle className="text-xl font-bold tracking-tight">
                  {step.title}
                </CardTitle>
                <CardDescription className="text-muted-foreground font-medium">
                  {step.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  {step.tips.map((tip, j) => (
                    <div
                      key={j}
                      className="flex items-center gap-2 text-xs font-bold text-foreground"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 text-primary" />
                      {tip}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          );
        })}

        {/* Feature Highlights */}
        <Card className="step-card lg:col-span-1 bg-primary text-primary-foreground border-none shadow-xl flex flex-col justify-center p-8 overflow-hidden relative will-change-transform">
          <div className="bg-blob absolute top-0 right-0 w-64 h-64 bg-primary-foreground/20 rounded-full blur-[80px] -translate-y-1/2 translate-x-1/2 will-change-transform" />
          <CardHeader className="p-0 mb-6 relative z-10">
            <CardTitle className="text-2xl font-black tracking-tight">
              {t("guide.features.title")}
            </CardTitle>
            <CardDescription className="text-primary-foreground/80">
              {t("guide.features.desc")}
            </CardDescription>
          </CardHeader>
          <div className="space-y-6 relative z-10">
            {features.map((f, i) => {
              const Icon = f.icon;
              return (
                <div key={i} className="flex gap-4 group/item">
                  <div className="step-icon shrink-0 w-10 h-10 rounded-xl bg-primary-foreground/15 flex items-center justify-center group-hover/item:bg-primary-foreground/25 transition-colors">
                    <Icon className="w-5 h-5 text-primary-foreground" />
                  </div>
                  <div>
                    <p className="font-bold text-sm">{f.title}</p>
                    <p className="text-xs text-primary-foreground/80 mt-1 leading-relaxed">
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
        <Card className="step-card border-primary/20 bg-primary/5 will-change-transform">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon w-10 h-10 rounded-full bg-primary flex items-center justify-center text-primary-foreground shadow-lg">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <CardTitle className="text-lg">{t("guide.ai.title")}</CardTitle>
                <CardDescription className="text-muted-foreground">
                  {t("guide.ai.subtitle")}
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-foreground font-medium">
              {t("guide.ai.intro")}
            </p>
            <ul className="space-y-3 list-disc pl-5 marker:text-primary">
              <li className="text-sm text-muted-foreground">
                {t("guide.ai.point1")}
              </li>
              <li className="text-sm text-muted-foreground">
                {t("guide.ai.point2")}
              </li>
              <li className="text-sm text-muted-foreground">
                {t("guide.ai.point3")}
              </li>
            </ul>
          </CardContent>
        </Card>

        <Card className="step-card border-signal-info/20 bg-signal-info-muted/60 will-change-transform">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon w-10 h-10 rounded-full bg-signal-info flex items-center justify-center text-background shadow-lg">
                <Shield className="w-5 h-5" />
              </div>
              <div>
                <CardTitle className="text-lg">
                  {t("guide.sepay.title")}
                </CardTitle>
                <CardDescription className="text-muted-foreground">
                  {t("guide.sepay.subtitle")}
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-foreground font-medium">
              {t("guide.sepay.intro")}
            </p>
            <ul className="space-y-3 list-disc pl-5 marker:text-signal-info">
              <li className="text-sm text-muted-foreground">
                {t("guide.sepay.point1")}
              </li>
              <li className="text-sm text-muted-foreground">
                {t("guide.sepay.point2")}
              </li>
              <li className="text-sm text-muted-foreground">
                {t("guide.sepay.point3")}
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Deep Dive Section */}
      <div className="pt-12 border-t border-border">
        <div className="grid md:grid-cols-2 gap-12 items-center">
          <div className="space-y-6">
            <h2 className="text-3xl font-black tracking-tight text-foreground">
              {t("guide.cta.title")}
            </h2>
            <p className="text-muted-foreground font-medium">
              {t("guide.cta.desc")}
            </p>
            <div className="flex gap-4">
              <Button className="magnetic-button rounded-full h-12 px-8 bg-primary text-primary-foreground font-bold group">
                <span>{t("guide.cta.open")}</span>
                <ChevronRight
                  className="w-4 h-4 group-hover:translate-x-1 transition-transform"
                  aria-hidden="true"
                />
              </Button>
              <Button
                variant="outline"
                className="rounded-full h-12 px-8 font-bold"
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
            <div className="absolute -bottom-6 -right-6 bg-card p-4 rounded-2xl shadow-xl border border-border max-w-[200px] hidden sm:block">
              <div className="flex items-center gap-2 mb-2">
                <MessageSquare className="w-4 h-4 text-signal-info" />
                <span className="text-xs font-medium text-muted-foreground">
                  {t("guide.expert.title")}
                </span>
              </div>
              <p className="text-[10px] font-bold text-muted-foreground leading-tight">
                {t("guide.expert.desc")}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
