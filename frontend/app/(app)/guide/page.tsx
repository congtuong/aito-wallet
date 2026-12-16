"use client";

import { useLayoutEffect, useRef, useMemo } from "react";
import gsap from "gsap";
import {
  Trophy,
  Users,
  Wallet,
  Receipt,
  Zap,
  Shield,
  CheckCircle2,
  Sparkles,
  HelpCircle,
  Repeat,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/cash-out/ui/card";
import { useLocale } from "@/components/members/context/locale-context";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E, PRESETS, STAGGER, STAGGER_MAX_TOTAL } from "@/lib/motion/tokens";
import { PageHero } from "@/components/layouts/PageHero";
import { GuideCta } from "./GuideCta";

export default function GuidePage() {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    // Reduced motion: the whole reveal and icon float never runs when the
    // reader asked for less motion.
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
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
    <div ref={containerRef} className="space-y-6 pb-20">
      <PageHero
        icon={<HelpCircle className="h-5 w-5" />}
        eyebrow={t("guide.badge")}
        title={`${t("guide.title")}${t("guide.titleHighlight")}`}
        subtitle={t("guide.description")}
      />

      {/* Main Steps */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {steps.map((step) => {
          const Icon = step.icon;
          return (
            <Card
              key={step.title}
              className="step-card relative overflow-hidden rounded-xl border-border/70 bg-card transition-colors duration-200 hover:border-primary/30"
            >
              <CardHeader>
                <div
                  className={`step-icon mb-4 flex h-10 w-10 items-center justify-center rounded-lg ${step.bg} ${step.color}`}
                >
                  <Icon className="h-5 w-5" />
                </div>
                <CardTitle className="text-base font-semibold">
                  {step.title}
                </CardTitle>
                <CardDescription className="text-sm text-muted-foreground">
                  {step.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  {step.tips.map((tip, j) => (
                    <div
                      key={j}
                      className="flex items-center gap-2 text-xs font-medium text-foreground"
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
        <Card className="step-card relative flex flex-col justify-center overflow-hidden rounded-xl border-none bg-primary p-6 text-primary-foreground">
          <CardHeader className="relative z-10 mb-5 p-0">
            <CardTitle className="text-lg font-semibold">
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
                  <div className="step-icon flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-foreground/15 transition-colors group-hover/item:bg-primary-foreground/25">
                    <Icon className="w-5 h-5 text-primary-foreground" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold">{f.title}</p>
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
        <Card className="step-card rounded-xl border-primary/20 bg-primary/5">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <CardTitle className="text-base font-semibold">
                  {t("guide.ai.title")}
                </CardTitle>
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

        <Card className="step-card rounded-xl border-signal-info/20 bg-signal-info-muted/60">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon flex h-9 w-9 items-center justify-center rounded-lg bg-signal-info text-background">
                <Shield className="h-4 w-4" />
              </div>
              <div>
                <CardTitle className="text-base font-semibold">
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

      <GuideCta />
    </div>
  );
}
