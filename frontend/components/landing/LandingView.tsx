"use client";

import { useEffect, useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useLocale } from "@/components/members/context/locale-context";
import type { UserResponse } from "@/lib/types/auth";
import {
  createHeroParallaxHandler,
  runLandingAnimations,
  type LandingAnimationRefs,
} from "./landing-animations";
import { LandingScrollIndicator } from "./parts/LandingScrollIndicator";
import { LandingNavbar } from "./parts/LandingNavbar";
import { LandingHero } from "./parts/LandingHero";
import { LandingMockupSection } from "./parts/LandingMockupSection";
import { LandingBentoSection } from "./parts/LandingBentoSection";
import { LandingHowItWorksSection } from "./parts/LandingHowItWorksSection";
import { LandingAiSection } from "./parts/LandingAiSection";
import { LandingFooter } from "./parts/LandingFooter";

if (typeof window !== "undefined") {
  gsap.registerPlugin(ScrollTrigger);
}

interface LandingViewProps {
  user?: UserResponse | null;
  onLogout?: () => void;
}

export function LandingView({ user, onLogout }: LandingViewProps) {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);
  const heroTextRef = useRef<HTMLDivElement>(null);
  const mockupRef = useRef<HTMLDivElement>(null);
  const floatLeftRef = useRef<HTMLDivElement>(null);
  const floatRightRef = useRef<HTMLDivElement>(null);
  const bentoRef = useRef<HTMLDivElement>(null);
  const scrollLineRef = useRef<HTMLDivElement>(null);
  const hero3DRef = useRef<HTMLDivElement>(null);
  const horizontalSectionRef = useRef<HTMLDivElement>(null);
  const horizontalWrapperRef = useRef<HTMLDivElement>(null);
  const aiSectionRef = useRef<HTMLDivElement>(null);
  const mockupSectionRef = useRef<HTMLDivElement>(null);
  const bentoSectionRef = useRef<HTMLDivElement>(null);
  const bentoOrbsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const animationRefs: LandingAnimationRefs = {
      containerRef,
      hero3DRef,
      scrollLineRef,
      mockupSectionRef,
      mockupRef,
      floatLeftRef,
      floatRightRef,
      bentoSectionRef,
      bentoRef,
      bentoOrbsRef,
      horizontalSectionRef,
      horizontalWrapperRef,
      aiSectionRef,
    };

    // Mouse Parallax for 3D Hero
    const handleMouseMove = createHeroParallaxHandler(hero3DRef);

    window.addEventListener("mousemove", handleMouseMove);

    const ctx = gsap.context(() => {
      runLandingAnimations(animationRefs);
    }, containerRef);

    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      ctx.revert();
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className="relative min-h-screen w-full overflow-hidden text-foreground selection:bg-emerald-500/30 selection:text-emerald-900"
    >
      <div className="relative z-10 flex flex-col min-h-screen">
        <LandingScrollIndicator scrollLineRef={scrollLineRef} />
        <LandingNavbar user={user} onLogout={onLogout} t={t} />
        <LandingHero user={user} t={t} heroTextRef={heroTextRef} />
        <LandingMockupSection
          t={t}
          mockupSectionRef={mockupSectionRef}
          mockupRef={mockupRef}
          floatLeftRef={floatLeftRef}
          floatRightRef={floatRightRef}
        />
        <LandingBentoSection
          t={t}
          bentoSectionRef={bentoSectionRef}
          bentoRef={bentoRef}
        />
        <LandingHowItWorksSection
          t={t}
          horizontalSectionRef={horizontalSectionRef}
          horizontalWrapperRef={horizontalWrapperRef}
        />
        <LandingAiSection t={t} aiSectionRef={aiSectionRef} />
        <LandingFooter user={user} t={t} />

        <style jsx global>{`
          @keyframes scan {
            0%, 100% { top: 0%; opacity: 0.2; }
            50% { top: 100%; opacity: 1; }
          }
        `}</style>
      </div>
    </div>
  );
}
