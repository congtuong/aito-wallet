"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { Button } from "@/components/ui/button";
import {
  ArrowRight,
  ChevronRight,
  ChevronDown,
  Zap,
  Shield,
  Smartphone,
  CheckCircle2,
  User as UserIcon,
  LogOut,
} from "lucide-react";
import { useLocale } from "@/lib/locale-context";
import { LocaleToggle } from "@/components/LocaleToggle";
import { ThemeToggle } from "@/components/ThemeToggle";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { UserResponse } from "@/lib/types";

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

    // Mouse Parallax for 3D Hero
    const handleMouseMove = (e: MouseEvent) => {
      if (!hero3DRef.current) return;
      const { clientX, clientY } = e;
      const xPos = (clientX / window.innerWidth - 0.5) * 20; // -10 to 10
      const yPos = (clientY / window.innerHeight - 0.5) * 20;

      gsap.to(hero3DRef.current, {
        rotateY: xPos,
        rotateX: -yPos,
        ease: "power2.out",
        duration: 1
      });
    };

    window.addEventListener("mousemove", handleMouseMove);

    const ctx = gsap.context(() => {
      // 1. Bento Orbs Animation
      const bOrbs = bentoOrbsRef.current?.children;
      if (bOrbs) {
        Array.from(bOrbs).forEach((orb, i) => {
          gsap.to(orb, {
            x: "random(-300, 300)",
            y: "random(-300, 300)",
            scale: "random(0.8, 1.5)",
            rotation: "random(-45, 45)",
            duration: "random(20, 30)",
            ease: "sine.inOut",
            repeat: -1,
            yoyo: true,
            delay: i * -5,
          });
        });
      }

      // 2. Hyper-speed 3D Fly-In & Continuous Tumble for all 10 items
      for (let i = 1; i <= 10; i++) {
        const item = `.floating-item-${i}`;
        gsap.fromTo(item,
          { z: 1500, opacity: 0, scale: 0.2, rotateX: "random(-90, 90)", rotateY: "random(-90, 90)" },
          { z: 0, opacity: 1, scale: 1, rotateX: 0, rotateY: 0, duration: 2.5, ease: "expo.out", delay: i * 0.08 }
        );

        gsap.to(item, {
          y: "random(-60, 60)",
          x: "random(-40, 40)",
          z: "random(-100, 100)",
          rotationX: "random(-30, 30)",
          rotationY: "random(-30, 30)",
          rotationZ: "random(-15, 15)",
          duration: "random(5, 10)",
          ease: "sine.inOut",
          repeat: -1,
          yoyo: true,
          delay: 2.5 + (i * 0.1)
        });
      }

      // 3. Hero Reveal (Elegant 3D Flip)
      const tl = gsap.timeline();
      tl.fromTo(
        ".hero-badge",
        { opacity: 0, y: 30, rotateX: 90, transformOrigin: "bottom center" },
        { opacity: 1, y: 0, rotateX: 0, duration: 1.2, ease: "expo.out" }
      ).fromTo(
        ".hero-title-line",
        { opacity: 0, y: 80, rotateX: -90, transformOrigin: "top center", filter: "blur(20px)" },
        { opacity: 1, y: 0, rotateX: 0, filter: "blur(0px)", duration: 1.5, stagger: 0.2, ease: "expo.out" },
        "-=1"
      ).fromTo(
        ".hero-desc",
        { opacity: 0, y: 30, rotateX: 45, filter: "blur(10px)" },
        { opacity: 1, y: 0, rotateX: 0, filter: "blur(0px)", duration: 1.2, ease: "power4.out" },
        "-=1.2"
      ).fromTo(
        ".hero-cta",
        { opacity: 0, y: 40, scale: 0.8, rotateX: 30 },
        { opacity: 1, y: 0, scale: 1, rotateX: 0, duration: 1.2, stagger: 0.1, ease: "back.out(1.7)" },
        "-=1"
      ).fromTo(
        ".hero-scroll",
        { opacity: 0 },
        { opacity: 1, duration: 2, ease: "power2.inOut" },
        "-=0.5"
      );

      // Scroll Flow Indicator Line
      gsap.to(scrollLineRef.current, {
        height: "100%",
        ease: "none",
        scrollTrigger: {
          trigger: containerRef.current,
          start: "top top",
          end: "bottom bottom",
          scrub: 0,
        },
      });

      const isMobile = typeof window !== 'undefined' && window.innerWidth < 768;

      // 4. Mockup Showcase
      if (mockupSectionRef.current) {
        ScrollTrigger.create({
          trigger: mockupSectionRef.current,
          start: "top top",
          end: "+=150%",
          pin: true,
          pinSpacing: true,
          anticipatePin: 1
        });
      }

      if (!isMobile) {
        gsap.fromTo(
          mockupRef.current,
          {
            rotateX: 45,
            scale: 0.8,
            y: 200,
            opacity: 0,
            boxShadow: "0 0 0px rgba(0,0,0,0)"
          },
          {
            rotateX: 0,
            scale: 1,
            y: -20,
            opacity: 1,
            boxShadow: "0 40px 100px -20px rgba(0,0,0,0.15), 0 20px 40px -20px rgba(0,0,0,0.1)",
            ease: "power2.out",
            scrollTrigger: {
              trigger: mockupSectionRef.current,
              start: "top 80%",
              end: "+=150%",
              scrub: 1.2,
            },
          }
        );
      }

      if (!isMobile) {
        gsap.fromTo(
          floatLeftRef.current,
          { y: 200, x: -80, opacity: 0, rotateZ: -15, scale: 0.8 },
          {
            y: -100,
            x: 0,
            opacity: 1,
            rotateZ: -5,
            scale: 1,
            ease: "none",
            scrollTrigger: {
              trigger: mockupSectionRef.current,
              start: "top 80%",
              end: "+=150%",
              scrub: 1.5,
              pinnedContainer: mockupSectionRef.current
            },
          }
        );
      }



      gsap.fromTo(
        floatRightRef.current,
        { y: isMobile ? 100 : 300, x: isMobile ? 0 : 80, opacity: 0, rotateZ: isMobile ? 0 : 15, scale: 0.8 },
        {
          y: isMobile ? 0 : -50,
          x: 0,
          opacity: 1,
          rotateZ: isMobile ? 0 : 6,
          scale: 1,
          ease: "none",
          scrollTrigger: {
            trigger: mockupSectionRef.current,
            start: isMobile ? "top 90%" : "top 80%",
            end: "+=150%",
            scrub: isMobile ? 0.5 : 1,
            pinnedContainer: mockupSectionRef.current
          },
        }
      );

      // Continuous floating/bobbing (Applied to children to avoid conflict with ScrollTrigger on parents)
      if (floatLeftRef.current?.children[0]) {
        gsap.to(floatLeftRef.current.children[0], { y: "+=15", duration: 3, ease: "sine.inOut", repeat: -1, yoyo: true });
      }
      if (floatRightRef.current?.children[0]) {
        gsap.to(floatRightRef.current.children[0], { y: "-=15", duration: 4, ease: "sine.inOut", repeat: -1, yoyo: true });
      }

      // 5. Bento Grid Crazy Scrub Animation
      if (bentoSectionRef.current) {
        ScrollTrigger.create({
          trigger: bentoSectionRef.current,
          start: "top top",
          end: "+=200%",
          pin: true,
          pinSpacing: true,
          anticipatePin: 1
        });
      }

      gsap.fromTo(
        ".bento-header",
        { opacity: 0, y: 80, scale: 0.9, rotateX: 20 },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          rotateX: 0,
          ease: "power2.out",
          scrollTrigger: {
            trigger: bentoSectionRef.current,
            start: "top 60%",
            end: "+=80%",
            scrub: 1.2,
          },
        }
      );

      const bentoItems = bentoRef.current?.children;
      if (bentoItems) {
        // Find the actual grid items, skipping the orb background div
        const gridItems = Array.from(bentoItems).filter(item => !item.classList.contains('pointer-events-none'));

        gridItems.forEach((item, index) => {
          const isEven = index % 2 === 0;
          gsap.fromTo(
            item,
            {
              opacity: 0,
              y: 100,
              scale: 0.8,
              rotateX: -60,
              rotateY: isEven ? 15 : -15,
              transformOrigin: "center top",
              filter: "blur(20px)"
            },
            {
              opacity: 1,
              y: 0,
              scale: 1,
              rotateX: 0,
              rotateY: 0,
              rotateZ: 0,
              filter: "blur(0px)",
              ease: "expo.out",
              scrollTrigger: {
                trigger: bentoSectionRef.current,
                start: "top 60%",
                end: `+=${120 + (index * 10)}%`,
                scrub: 1.5,
              },
            }
          );
        });
      }

      // 6. Horizontal Scroll Section
      const hSection = horizontalSectionRef.current;
      const hWrapper = horizontalWrapperRef.current;

      if (hSection && hWrapper) {
        const scrollDistance = window.innerWidth < 768 ? 250 : 150;

        gsap.to(hWrapper, {
          x: () => `-${scrollDistance}vw`,
          ease: "none",
          scrollTrigger: {
            trigger: hSection,
            start: "top top",
            end: () => `+=${scrollDistance + 80}%`,
            pin: true,
            pinSpacing: true,
            scrub: 1,
            invalidateOnRefresh: true,
            anticipatePin: 1,
          }
        });
      }

      // 7. AI Section Reveal & 3D Effect
      if (aiSectionRef.current) {
        ScrollTrigger.create({
          trigger: aiSectionRef.current,
          start: "top top",
          end: "+=150%",
          pin: true,
          pinSpacing: true,
          anticipatePin: 1
        });

        // Elegant reveal for AI Section content
        const aiHeader = aiSectionRef.current.querySelector(".ai-header");
        if (aiHeader) {
          gsap.fromTo(aiHeader,
            { opacity: 0, y: 100, rotateX: 30 },
            {
              opacity: 1, y: 0, rotateX: 0,
              scrollTrigger: {
                trigger: aiSectionRef.current,
                start: "top 90%",
                end: "top 40%",
                scrub: 1.2
              }
            }
          );
        }

        gsap.fromTo(
          ".ai-receipt",
          { rotateX: 45, y: 150, opacity: 0, scale: 0.8 },
          {
            rotateX: 10,
            y: 0,
            opacity: 1,
            scale: 1,
            scrollTrigger: {
              trigger: aiSectionRef.current,
              start: "top 80%",
              end: "top 10%",
              scrub: 1.5,
            }
          }
        );
      }

      // 8. Hide Navbar on Scroll
      ScrollTrigger.create({
        start: 'top top',
        onUpdate: (self) => {
          if (self.direction === 1) { // Scrolling down
            gsap.to("header", { y: -100, xPercent: -50, opacity: 0, duration: 0.4, ease: "power2.inOut" });
          } else { // Scrolling up
            gsap.to("header", { y: 0, xPercent: -50, opacity: 1, duration: 0.4, ease: "power2.inOut" });
          }
        }
      });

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
        {/* Scroll Flow Indicator Line */}
        <div className="fixed left-6 md:left-12 top-0 bottom-0 w-[2px] bg-slate-900/5 z-20 pointer-events-none hidden sm:block">
          <div ref={scrollLineRef} className="w-full bg-gradient-to-b from-blue-400 via-emerald-400 to-purple-400 rounded-full relative shadow-[0_0_10px_rgba(52,211,153,0.5)]" style={{ height: "0%" }}>
            <div className="absolute bottom-0 left-1/2 -translate-x-1/2 w-2 h-2 rounded-full bg-white border border-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.8)]" />
          </div>
        </div>
        {/* Floating Pill Navbar */}
        <header className="fixed top-4 sm:top-6 left-1/2 -translate-x-1/2 z-50 bg-white/70 backdrop-blur-2xl border border-white/50 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.1)] rounded-full px-3 py-2 sm:px-6 sm:py-3 w-[calc(100%-1.5rem)] sm:w-[calc(100%-3rem)] max-w-4xl flex items-center justify-between transition-all hover:bg-white/90 dark:bg-slate-900/70 dark:border-white/10 dark:hover:bg-slate-900/90">
          <div className="text-lg sm:text-xl font-bold tracking-tighter flex items-center gap-1.5 sm:gap-2 text-slate-900 dark:text-white">
            <div className="w-6 h-6 sm:w-7 sm:h-7 rounded-full bg-gradient-to-br from-slate-800 to-black text-white flex items-center justify-center text-[10px] sm:text-sm font-black shadow-md shrink-0">C</div>
            <span className="hidden xs:inline">CourtPay</span>
          </div>
          <div className="flex items-center gap-2 sm:gap-4">
            <LocaleToggle />
            <ThemeToggle />
            <div className="h-4 w-[1px] bg-slate-200 dark:bg-slate-700 hidden sm:block mx-1" />
            {user ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    className="h-9 rounded-full px-2 sm:h-10 sm:px-4 gap-2 bg-white/70 hover:bg-white dark:bg-slate-800/80 dark:hover:bg-slate-800"
                  >
                    <div className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-900 text-white dark:bg-white dark:text-slate-900">
                      <UserIcon className="h-4 w-4" />
                    </div>
                    <div className="hidden sm:flex flex-col items-start leading-none">
                      <span className="max-w-32 truncate text-sm font-bold text-slate-900 dark:text-white">
                        {user.name}
                      </span>
                      <span className="max-w-32 truncate text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        {user.email}
                      </span>
                    </div>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent
                  align="end"
                  className="w-64 rounded-[2rem] border border-white/50 bg-white/95 p-2 shadow-2xl backdrop-blur-xl dark:border-slate-700/40 dark:bg-slate-900/95"
                >
                  <DropdownMenuLabel className="px-4 py-2 text-[10px] uppercase tracking-[0.2em] text-slate-400 font-black">
                    {t("app.nav.account")}
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator className="opacity-50" />
                  <DropdownMenuItem asChild className="rounded-2xl p-3 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800">
                    <Link href="/profile" className="flex items-center gap-3">
                      <UserIcon className="h-4 w-4" />
                      <span className="font-bold">{t("app.nav.profile")}</span>
                    </Link>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onClick={onLogout}
                    className="rounded-2xl p-3 cursor-pointer text-rose-600 focus:bg-rose-50 focus:text-rose-600 font-bold"
                  >
                    <LogOut className="mr-2 h-4 w-4" />
                    <span>{t("app.nav.signOut")}</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <>
                <Link href="/login" className="text-sm font-semibold text-slate-500 hover:text-slate-900 transition-colors hidden sm:block dark:text-slate-400 dark:hover:text-white">
                  {t("landing.nav.signIn")}
                </Link>
                <Link href="/register">
                  <Button className="rounded-full h-9 sm:h-10 px-4 sm:px-6 bg-slate-900 text-white hover:bg-slate-800 font-semibold text-xs sm:text-sm shadow-lg shadow-slate-900/20 transition-all hover:scale-105 active:scale-95 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100">
                    {t("landing.nav.getStarted")}
                  </Button>
                </Link>
              </>
            )}
          </div>
        </header>

        {/* Hero Section */}
        <main className="relative flex-1 flex flex-col items-center justify-center min-h-[90vh] pt-32 pb-20 px-4 text-center perspective-[2000px] overflow-visible">

          {/* Crazy 3D Floating UI Galaxy Background */}
          <div className="absolute inset-0 z-0 flex items-center justify-center pointer-events-none" style={{ transformStyle: "preserve-3d" }}>
            <div className="hero-3d-container relative w-full max-w-6xl h-full flex items-center justify-center" style={{ transformStyle: "preserve-3d" }}>

              {/* Element 1: Top Left Glass Card */}
              <div className="absolute top-[10%] left-[5%] md:left-[15%] w-48 md:w-64 p-5 bg-white/30 backdrop-blur-3xl rounded-3xl border border-white/60 shadow-[0_20px_40px_-10px_rgba(0,0,0,0.1)] floating-item-1 dark:bg-slate-900/30 dark:border-white/20" style={{ transform: "translateZ(-200px) rotateY(15deg) rotateX(-10deg)" }}>
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-10 h-10 rounded-full bg-gradient-to-br from-emerald-400 to-teal-500 shadow-lg" />
                  <div className="space-y-1">
                    <div className="h-3 w-20 bg-slate-800/40 rounded-full" />
                    <div className="h-2 w-12 bg-slate-800/20 rounded-full" />
                  </div>
                </div>
                <div className="h-16 w-full bg-white/40 rounded-xl border border-white/40" />
              </div>

              {/* Element 2: Bottom Right Receipt */}
              <div className="absolute bottom-[10%] right-[5%] md:right-[15%] w-56 md:w-72 p-6 bg-white/40 backdrop-blur-2xl rounded-[2.5rem] border border-white/60 shadow-[0_30px_60px_-15px_rgba(0,0,0,0.15)] floating-item-2 dark:bg-slate-900/40 dark:border-white/20" style={{ transform: "translateZ(150px) rotateY(-25deg) rotateX(15deg)" }}>
                <div className="text-left space-y-4">
                  <div className="h-4 w-24 bg-slate-800/30 rounded-full" />
                  <div className="text-3xl font-black text-slate-900 tracking-tighter dark:text-white">-350k ₫</div>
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
              <div className="absolute top-[50%] left-[10%] bg-white/90 backdrop-blur-xl border border-white shadow-[0_20px_50px_-10px_rgba(0,0,0,0.15)] p-3 pr-5 rounded-full flex items-center gap-3 floating-item-5 dark:bg-slate-900/90 dark:border-white/10" style={{ transform: "translateZ(400px) rotateY(-15deg)" }}>
                <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-indigo-500 to-purple-500 flex items-center justify-center shadow-lg shadow-purple-500/30">
                  <CheckCircle2 className="w-5 h-5 text-white" />
                </div>
                <span className="text-slate-800 font-bold text-sm tracking-wide dark:text-slate-200">{t("landing.hero.floating.verified")}</span>
              </div>

              {/* Element 6: Frosted Glass Ring */}
              <div className="absolute top-[15%] right-[25%] w-32 h-32 rounded-full border-[8px] border-white/20 backdrop-blur-sm floating-item-6" style={{ transform: "translateZ(-400px) rotateX(60deg) rotateY(20deg)" }} />

              {/* Element 7: Code Snippet Card */}
              <div className="absolute bottom-[20%] right-[30%] bg-slate-900/90 backdrop-blur-2xl p-5 rounded-2xl border border-slate-700 shadow-2xl floating-item-7" style={{ transform: "translateZ(-150px) rotateY(-30deg) rotateZ(10deg)" }}>
                <div className="flex gap-1.5 mb-3">
                  <div className="w-2.5 h-2.5 rounded-full bg-rose-500" />
                  <div className="w-2.5 h-2.5 rounded-full bg-amber-500" />
                  <div className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                </div>
                <div className="font-mono text-xs text-emerald-400">const<span className="text-white"> split </span>= <span className="text-blue-400">auto()</span>;</div>
                <div className="font-mono text-xs text-slate-500 mt-1">{t("landing.hero.floating.codeComment")}</div>
              </div>

              {/* Element 8: 3D Diamond / Cube */}
              <div className="absolute top-[40%] left-[25%] w-16 h-16 bg-gradient-to-tr from-blue-400 to-indigo-500 rounded-xl shadow-[0_0_50px_rgba(99,102,241,0.5)] floating-item-8" style={{ transform: "translateZ(250px) rotateX(45deg) rotateZ(45deg)" }} />

              {/* Element 9: CourtPay Pro Badge */}
              <div className="absolute bottom-[5%] left-[30%] bg-gradient-to-r from-slate-800 to-black p-1 rounded-full shadow-[0_10px_30px_rgba(0,0,0,0.4)] border border-slate-700 floating-item-9" style={{ transform: "translateZ(500px) rotateX(-20deg) rotateY(10deg)" }}>
                <div className="bg-gradient-to-r from-amber-200 to-yellow-500 text-slate-900 text-[10px] font-black px-4 py-1.5 rounded-full uppercase tracking-widest">
                  {t("landing.hero.floating.pro")}
                </div>
              </div>

              {/* Element 10: Distant Purple Blur Sphere */}
              <div className="absolute top-[60%] right-[5%] w-48 h-48 bg-purple-500/30 rounded-full blur-[40px] floating-item-10" style={{ transform: "translateZ(-800px)" }} />

            </div>
          </div>

          {/* Main Hero Text (Z-index above 3D elements) */}
          <div ref={heroTextRef} className="relative z-10 max-w-5xl mx-auto space-y-8 flex flex-col items-center font-sans mt-10">

            <div className="hero-badge inline-flex items-center gap-2 px-5 py-2 rounded-full border border-slate-900/10 bg-white/90 backdrop-blur-2xl shadow-[0_10px_30px_-10px_rgba(0,0,0,0.1)] text-xs font-bold text-slate-800 uppercase tracking-widest hover:scale-105 transition-transform cursor-pointer dark:bg-slate-900/80 dark:text-slate-200 dark:border-white/10">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse shadow-[0_0_12px_rgba(16,185,129,0.8)]" />
              {t("landing.hero.badge")}
              <ChevronRight className="w-3.5 h-3.5 ml-1 text-slate-400" />
            </div>

            <h1 className="text-[3.5rem] xs:text-[5rem] sm:text-[7rem] md:text-[9rem] font-black tracking-tighter leading-[0.85] flex flex-col items-center drop-shadow-xl">
              <span className="hero-title-line block text-transparent bg-clip-text bg-gradient-to-br from-slate-900 via-slate-800 to-slate-600 pb-2 xs:pb-4 mix-blend-multiply dark:from-white dark:via-slate-200 dark:to-slate-400 dark:mix-blend-normal">
                {t("landing.hero.title1")}
              </span>
              <span className="hero-title-line block text-transparent bg-clip-text bg-gradient-to-r from-emerald-500 via-teal-500 to-blue-600 pb-2 xs:pb-4 filter drop-shadow-[0_10px_20px_rgba(16,185,129,0.2)]">
                {t("landing.hero.title2")}
              </span>
            </h1>

            <p className="hero-desc text-xl md:text-3xl text-slate-600 max-w-3xl mx-auto font-medium tracking-tight leading-snug mt-8 bg-white/30 backdrop-blur-sm p-4 rounded-3xl border border-white/50 shadow-sm dark:bg-slate-900/30 dark:text-slate-300 dark:border-white/10">
              {t("landing.hero.desc")}
            </p>

            <div className="flex flex-col sm:flex-row gap-5 justify-center pt-12 w-full sm:w-auto relative z-20">
              <Link href={user ? "/init" : "/register"} className="hero-cta w-full sm:w-auto relative group">
                <div className="absolute -inset-2 bg-gradient-to-r from-emerald-400 via-teal-400 to-blue-500 rounded-full blur-lg opacity-40 group-hover:opacity-100 transition duration-500 animate-pulse-slow"></div>
                <Button size="lg" className="relative w-full h-16 rounded-full px-10 text-lg font-black bg-slate-900 text-white hover:bg-slate-800 shadow-[0_10px_40px_-10px_rgba(0,0,0,0.5)] hover:-translate-y-1 transition-all flex items-center gap-3 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100">
                  {t("landing.hero.ctaStart")} <ArrowRight className="w-5 h-5 group-hover:translate-x-1.5 transition-transform" />
                </Button>
              </Link>
              <Link href={user ? "/profile" : "/login"} className="hero-cta w-full sm:w-auto relative group">
                <div className="absolute inset-0 bg-white rounded-full shadow-[0_10px_40px_-10px_rgba(0,0,0,0.1)] group-hover:shadow-[0_20px_50px_-10px_rgba(0,0,0,0.15)] transition-shadow dark:bg-slate-800"></div>
                <Button size="lg" variant="outline" className="relative w-full h-16 rounded-full px-10 text-lg font-bold bg-transparent border-slate-200 text-slate-900 hover:bg-slate-50 transition-all hover:-translate-y-1 dark:text-white dark:border-slate-700 dark:hover:bg-slate-800">
                  {user ? t("common.profile") : t("landing.hero.ctaSignIn")}
                </Button>
              </Link>
            </div>
          </div>

          {/* Scroll Down Indicator */}
          <div className="hero-scroll absolute bottom-10 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2 text-slate-400 animate-bounce cursor-pointer hover:text-slate-600 transition-colors z-30">
            <span className="text-[10px] font-bold uppercase tracking-[0.3em] opacity-60">{t("landing.hero.scroll")}</span>
            <ChevronDown className="w-5 h-5" />
          </div>
        </main>
        {/* Mockup Showcase Section */}
        <section ref={mockupSectionRef} className="w-full relative bg-slate-50 py-20 md:py-32 z-10 overflow-hidden min-h-screen flex flex-col items-center justify-center dark:bg-slate-900/50">

          {/* Section Header */}
          <div className="text-center space-y-4 md:space-y-6 max-w-3xl px-4 mb-12 md:mb-20 relative z-40">
             <h2 className="text-3xl xs:text-4xl sm:text-5xl md:text-6xl font-black text-slate-900 tracking-tighter dark:text-white">
               {t("landing.mockup.title", { name: "@@@" }).split("@@@")[0]}
               <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-500 to-teal-600">
                 {t("landing.mockup.group")}
               </span>
               {t("landing.mockup.title", { name: "@@@" }).split("@@@")[1]}
             </h2>
             <p className="text-slate-500 text-lg md:text-xl font-medium dark:text-slate-400">
               {t("landing.mockup.desc")}
             </p>
          </div>

          <div className="w-full max-w-6xl mx-auto px-4 relative h-[600px] md:h-[700px] flex justify-center items-start">
          {/* Left Floating Badge (Notification) */}
          <div ref={floatLeftRef} className="absolute left-0 lg:-left-12 top-20 z-30 hidden md:flex">
            <div className="flex items-center gap-3 bg-white/95 backdrop-blur-xl p-4 pr-6 rounded-2xl shadow-[0_20px_50px_-10px_rgba(0,0,0,0.15)] border border-white/50 dark:bg-slate-800/95 dark:border-white/10">
              <div className="w-10 h-10 rounded-full bg-emerald-100 flex items-center justify-center">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                </div>
                <div className="text-left">
                  <p className="text-sm font-bold text-slate-900">{t("landing.mockup.notification.title")}</p>
                  <p className="text-xs font-semibold text-emerald-600">{t("landing.mockup.notification.desc")}</p>
                </div>
              </div>
            </div>

            {/* Desktop Mockup (Hidden on Mobile) */}
            <div
              ref={mockupRef}
              className="relative w-full max-w-5xl rounded-2xl md:rounded-[2rem] border border-slate-200/50 bg-white/80 backdrop-blur-3xl overflow-hidden shadow-[0_0_0_1px_rgba(0,0,0,0.02)] aspect-[16/10] sm:aspect-[16/9] hidden md:flex flex-col transform-gpu z-10 dark:bg-slate-800/80 dark:border-white/10"
            >
              {/* Fake Browser Header */}
              <div className="h-12 border-b border-slate-100 bg-white/50 flex items-center px-4 gap-4 shrink-0">
                <div className="flex gap-2">
                  <div className="w-3 h-3 rounded-full bg-rose-400" />
                  <div className="w-3 h-3 rounded-full bg-amber-400" />
                  <div className="w-3 h-3 rounded-full bg-emerald-400" />
                </div>
                <div className="h-6 w-64 bg-slate-100/50 rounded-md mx-auto border border-slate-200/50 flex items-center justify-center gap-2 text-[10px] text-slate-400 font-medium tracking-wide">
                  {t("landing.mockup.header.url")}
                </div>
              </div>

              {/* Detailed Fake Desktop UI */}
              <div className="flex-1 p-6 flex gap-6 bg-slate-50/50 overflow-hidden dark:bg-slate-900/50">
                {/* Sidebar */}
                <div className="w-56 hidden lg:flex flex-col gap-6 shrink-0">
                  <div className="text-sm font-black text-slate-800 px-4 dark:text-slate-200">{t("landing.mockup.sidebar.groupName")}</div>
                  <div className="space-y-1">
                    <div className="h-10 w-full bg-white rounded-xl shadow-sm border border-slate-100 flex items-center px-4 gap-3 text-sm font-semibold text-emerald-600">
                      <div className="w-5 h-5 rounded bg-emerald-100 flex items-center justify-center"><Zap className="w-3 h-3" /></div>
                      {t("landing.mockup.sidebar.dashboard")}
                    </div>
                    <div className="h-10 w-full rounded-xl flex items-center px-4 gap-3 text-sm font-medium text-slate-500 hover:bg-slate-100/50">
                      <div className="w-5 h-5 rounded bg-slate-200" />
                      {t("landing.mockup.sidebar.cashouts")}
                    </div>
                    <div className="h-10 w-full rounded-xl flex items-center px-4 gap-3 text-sm font-medium text-slate-500 hover:bg-slate-100/50">
                      <div className="w-5 h-5 rounded bg-slate-200" />
                      {t("landing.mockup.sidebar.members")}
                    </div>
                  </div>

                  <div className="mt-auto p-4 bg-gradient-to-br from-blue-50 to-indigo-50 rounded-2xl border border-blue-100/50 space-y-2">
                    <div className="text-xs font-bold text-blue-900">{t("landing.mockup.sidebar.totalDebt")}</div>
                    <div className="text-xl font-black text-blue-600">2,450,000 ₫</div>
                    <div className="text-[10px] text-blue-500 font-medium">{t("landing.mockup.sidebar.pending")}</div>
                  </div>
                </div>

                {/* Main Content Area */}
                <div className="flex-1 flex flex-col gap-6 overflow-hidden">
                  <div className="flex items-center justify-between">
                    <div className="text-xl font-bold text-slate-800">{t("landing.mockup.content.title")}</div>
                    <div className="px-3 py-1.5 bg-slate-900 text-white rounded-lg text-xs font-bold shadow-sm">
                      {t("landing.mockup.content.new")}
                    </div>
                  </div>

                  {/* Top Stats Row */}
                  <div className="flex gap-4">
                    <div className="flex-1 bg-white rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col justify-between relative overflow-hidden">
                      <div className="absolute top-0 right-0 w-32 h-32 bg-emerald-100/30 rounded-full blur-2xl -translate-y-1/2 translate-x-1/2" />
                      <div className="text-xs font-bold text-slate-500 uppercase tracking-wider relative z-10">{t("landing.mockup.content.toReceive")}</div>
                      <div className="mt-4 space-y-1 relative z-10">
                        <div className="text-3xl font-black text-slate-800">+1,200,000 ₫</div>
                        <div className="text-xs font-medium text-emerald-600 flex items-center gap-1">
                          <CheckCircle2 className="w-3 h-3" /> {t("landing.mockup.content.verified")}
                        </div>
                      </div>
                    </div>
                    <div className="flex-1 bg-white rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col justify-between relative overflow-hidden">
                      <div className="absolute top-0 right-0 w-32 h-32 bg-rose-100/30 rounded-full blur-2xl -translate-y-1/2 translate-x-1/2" />
                      <div className="text-xs font-bold text-slate-500 uppercase tracking-wider relative z-10">{t("landing.mockup.content.toPay")}</div>
                      <div className="mt-4 space-y-1 relative z-10">
                        <div className="text-3xl font-black text-slate-800">-350,000 ₫</div>
                        <div className="text-xs font-medium text-rose-500">{t("landing.mockup.content.pending")}</div>
                      </div>
                    </div>
                  </div>

                  {/* List View */}
                  <div className="flex-1 bg-white rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col gap-4 min-h-0">
                    <div className="text-sm font-bold text-slate-800">{t("landing.mockup.content.activity")}</div>
                    <div className="flex-1 overflow-hidden flex flex-col gap-2">
                      <div className="flex items-center justify-between p-3 rounded-xl border border-slate-100/50 bg-slate-50/50">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-600 font-bold text-xs">TN</div>
                          <div>
                            <div className="text-sm font-bold text-slate-800">Transfer from Tuan</div>
                            <div className="text-xs text-slate-500">Sat, 14 Oct</div>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-sm font-black text-emerald-600">+450,000 ₫</div>
                          <div className="text-[9px] font-bold text-emerald-500 bg-emerald-50 px-2 py-0.5 rounded-full inline-block mt-1 uppercase tracking-wider">Completed</div>
                        </div>
                      </div>

                      <div className="flex items-center justify-between p-3 rounded-xl border border-slate-100/50 bg-slate-50/50">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-rose-100 flex items-center justify-center text-rose-600 font-bold text-xs">M</div>
                          <div>
                            <div className="text-sm font-bold text-slate-800">Paid Court Fee (Minh)</div>
                            <div className="text-xs text-slate-500">Fri, 13 Oct</div>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-sm font-black text-slate-800">-350,000 ₫</div>
                          <div className="text-[9px] font-bold text-rose-500 bg-rose-50 px-2 py-0.5 rounded-full inline-block mt-1 uppercase tracking-wider">Pending</div>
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
              <div className="w-full h-full bg-white border-[6px] border-slate-900 rounded-[2.5rem] shadow-[0_30px_80px_-20px_rgba(0,0,0,0.3)] overflow-hidden flex flex-col relative dark:bg-slate-900 dark:border-slate-800">
                {/* Dynamic Island / Notch */}
                <div className="absolute top-0 left-1/2 -translate-x-1/2 w-24 h-6 bg-slate-900 rounded-b-xl z-50" />

                {/* Mobile UI Content */}
                <div className="flex-1 bg-slate-50 pt-10 px-4 flex flex-col gap-4 dark:bg-slate-900/50">
                  <div className="text-center space-y-1 mb-2">
                    <h3 className="text-lg font-black text-slate-900 dark:text-white">{t("landing.mockup.mobile.title")}</h3>
                    <p className="text-[10px] font-medium text-slate-500">{t("landing.mockup.sidebar.groupName")}</p>
                  </div>

                  <div className="bg-white rounded-2xl p-4 shadow-sm border border-slate-100 dark:bg-slate-800 dark:border-white/5">
                    <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-2">Money to Pay</p>
                    <div className="flex justify-between items-start mb-3">
                      <div>
                        <p className="font-bold text-sm text-slate-800 dark:text-slate-200">Court Fee</p>
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">To: <span className="font-bold text-slate-700 dark:text-slate-300">Minh Host</span></p>
                      </div>
                      <p className="text-sm font-black text-rose-500">-350,000 ₫</p>
                    </div>
                    <div className="w-full bg-slate-900 text-white rounded-xl py-2 flex items-center justify-center gap-2 text-xs font-bold shadow-md">
                      <span className="w-4 h-4 rounded bg-white/20 flex items-center justify-center">📷</span>
                      {t("landing.mockup.mobile.scan")}
                    </div>
                  </div>

                  <div className="bg-white rounded-2xl p-4 shadow-sm border border-slate-100 opacity-60 dark:bg-slate-800 dark:border-white/5">
                    <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-2">Money to Pay</p>
                    <div className="flex justify-between items-start">
                      <div>
                        <p className="font-bold text-sm text-slate-800 dark:text-slate-200">Shuttlecocks</p>
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">To: <span className="font-bold text-slate-700 dark:text-slate-300">Minh Host</span></p>
                      </div>
                      <p className="text-sm font-black text-rose-500">-120,000 ₫</p>
                    </div>
                  </div>
                </div>

                {/* Home Indicator */}
                <div className="h-1 w-20 bg-slate-300 rounded-full mx-auto my-2 absolute bottom-1 left-1/2 -translate-x-1/2 z-50" />
              </div>
            </div>
          </div>
        </section>

        {/* Bento Grid Section (Pinned & Themed) */}
        <section ref={bentoSectionRef} className="py-12 md:py-20 px-4 relative z-10 min-h-screen border-t border-slate-200/50 overflow-hidden flex flex-col justify-center dark:border-white/10">
          <div className="max-w-7xl mx-auto space-y-10 relative z-10 w-full">
            <div className="bento-header text-center space-y-4">
              <h2 className="text-3xl xs:text-4xl md:text-5xl font-black tracking-tighter text-slate-900 dark:text-white">
                {t("landing.bento.header.title")} <br className="hidden xs:block"/>
                <span className="text-emerald-600 font-bold">{t("landing.bento.header.subtitle")}</span>
              </h2>
              <p className="text-slate-500 text-base md:text-lg max-w-2xl mx-auto font-medium dark:text-slate-400">
                {t("landing.bento.header.desc")}
              </p>
            </div>

            <div ref={bentoRef} className="grid grid-cols-1 md:grid-cols-3 gap-6 auto-rows-[20rem] md:auto-rows-[22rem]">

              {/* Card 1: Automated Splits (Large) */}
              <div className="md:col-span-2 group relative rounded-[2.5rem] border border-slate-200 bg-white/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-emerald-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between dark:bg-slate-900/60 dark:border-white/10">
                <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-gradient-to-bl from-emerald-500/5 to-transparent rounded-full blur-3xl -translate-y-1/2 translate-x-1/3 group-hover:scale-110 transition-transform duration-1000" />
                <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-white shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6 dark:bg-slate-800 dark:border-white/5">
                  <Zap className="w-5 h-5 sm:w-6 sm:h-6 text-emerald-600" />
                </div>
                <div className="relative z-10 space-y-2">
                  <h3 className="text-2xl sm:text-3xl font-black tracking-tight text-slate-900 dark:text-white">{t("landing.bento.splits.title")}</h3>
                  <p className="text-slate-500 text-base sm:text-lg max-w-md font-medium leading-relaxed">
                    {t("landing.bento.splits.desc")}
                  </p>
                </div>
              </div>

              {/* Card 2: AI Scanner (Small but featured) */}
              <div className="group relative rounded-[2.5rem] border border-slate-200 bg-white/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-fuchsia-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between dark:bg-slate-900/60 dark:border-white/10">
                <div className="absolute inset-0 bg-gradient-to-br from-fuchsia-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-700" />
                <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-white shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6 dark:bg-slate-800 dark:border-white/5">
                  <div className="relative">
                    <Zap className="w-5 h-5 sm:w-6 sm:h-6 text-fuchsia-600 animate-pulse" />
                    <div className="absolute inset-0 bg-fuchsia-500 blur-md opacity-40" />
                  </div>
                </div>
                <div className="relative z-10 space-y-2">
                  <h3 className="text-xl sm:text-2xl font-black tracking-tight text-slate-900 dark:text-white">{t("landing.bento.ai.title")}</h3>
                  <p className="text-slate-500 text-sm sm:text-base font-medium leading-relaxed">
                    {t("landing.bento.ai.desc")}
                  </p>
                </div>
              </div>

              {/* Card 3: Bulletproof Audit (Small) */}
              <div className="group relative rounded-[2.5rem] border border-slate-200 bg-white/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-blue-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between dark:bg-slate-900/60 dark:border-white/10">
                <div className="absolute inset-0 bg-gradient-to-b from-blue-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-700" />
                <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-white shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6 dark:bg-slate-800 dark:border-white/5">
                  <Shield className="w-5 h-5 sm:w-6 sm:h-6 text-blue-600" />
                </div>
                <div className="relative z-10 space-y-2">
                  <h3 className="text-xl sm:text-2xl font-black tracking-tight text-slate-900 dark:text-white">{t("landing.bento.audit.title")}</h3>
                  <p className="text-slate-500 text-sm sm:text-base font-medium leading-relaxed">
                    {t("landing.bento.audit.desc")}
                  </p>
                </div>
              </div>

              {/* Card 4: Ghost Members (Large but shifted) */}
              <div className="md:col-span-2 group relative rounded-[2.5rem] border border-slate-200 bg-white/60 backdrop-blur-xl shadow-xl overflow-hidden hover:shadow-2xl hover:shadow-purple-500/10 transition-all duration-500 p-6 sm:p-8 flex flex-col justify-between items-end text-right dark:bg-slate-900/60 dark:border-white/10">
                <div className="absolute bottom-0 left-0 w-[500px] h-[500px] bg-gradient-to-tr from-purple-500/5 to-transparent rounded-full blur-3xl translate-y-1/3 -translate-x-1/3 group-hover:scale-110 transition-transform duration-1000" />
                <div className="relative z-10 w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-white shadow-md border border-slate-100 flex items-center justify-center mb-4 sm:mb-6">
                  <Smartphone className="w-5 h-5 sm:w-6 sm:h-6 text-purple-600" />
                </div>
                <div className="relative z-10 space-y-2">
                  <h3 className="text-2xl sm:text-3xl font-black tracking-tight text-slate-900 dark:text-white">Ghost Members</h3>
                  <p className="text-slate-500 text-base sm:text-lg max-w-md font-medium leading-relaxed">
                    No app? No problem. Generate secure web payment links for players without the app to pay you instantly via precise QR codes.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>


        {/* Horizontal Scroll Section (Pinned) */}
        <section ref={horizontalSectionRef} className="h-screen w-full relative overflow-hidden flex items-center z-10">
          <div className="absolute top-20 left-20 z-30">
            <h2 className="text-slate-900/10 text-4xl md:text-7xl font-black tracking-tighter">{t("landing.how.title")}</h2>
          </div>
          <div ref={horizontalWrapperRef} className="flex gap-10 px-10 md:px-32 w-max h-full items-center">

            {/* Card 1 */}
            <div className="w-[85vw] sm:w-[60vw] md:w-[45vw] h-[50vh] sm:h-[60vh] shrink-0 bg-gradient-to-br from-emerald-400 to-teal-600 rounded-[2.5rem] sm:rounded-[3rem] p-8 sm:p-10 md:p-16 flex flex-col justify-end shadow-2xl relative overflow-hidden">
              <div className="absolute top-10 right-10 w-32 h-32 bg-white/20 rounded-full blur-2xl" />
              <div className="text-7xl sm:text-9xl font-black text-white/20 absolute top-6 left-6 sm:top-10 sm:left-10">01</div>
              <h3 className="text-white text-3xl sm:text-4xl md:text-6xl font-black tracking-tight relative z-10">{t("landing.how.step1.title")}</h3>
              <p className="text-emerald-100 text-lg sm:text-xl md:text-2xl mt-4 font-medium relative z-10">{t("landing.how.step1.desc")}</p>
            </div>

            {/* Card 2 */}
            <div className="w-[85vw] sm:w-[60vw] md:w-[45vw] h-[60vh] shrink-0 bg-gradient-to-br from-blue-400 to-indigo-600 rounded-[3rem] p-10 md:p-16 flex flex-col justify-end shadow-2xl relative overflow-hidden">
              <div className="absolute top-10 right-10 w-32 h-32 bg-white/20 rounded-full blur-2xl" />
              <div className="text-9xl font-black text-white/20 absolute top-10 left-10">02</div>
              <h3 className="text-white text-4xl md:text-6xl font-black tracking-tight relative z-10">{t("landing.how.step2.title")}</h3>
              <p className="text-blue-100 text-xl md:text-2xl mt-4 font-medium relative z-10">{t("landing.how.step2.desc")}</p>
            </div>

            {/* Card 3 */}
            <div className="w-[85vw] sm:w-[60vw] md:w-[45vw] h-[60vh] shrink-0 bg-gradient-to-br from-purple-400 to-pink-600 rounded-[3rem] p-10 md:p-16 flex flex-col justify-end shadow-2xl relative overflow-hidden">
              <div className="absolute top-10 right-10 w-32 h-32 bg-white/20 rounded-full blur-2xl" />
              <div className="text-9xl font-black text-white/20 absolute top-10 left-10">03</div>
              <h3 className="text-white text-4xl md:text-6xl font-black tracking-tight relative z-10">{t("landing.how.step3.title")}</h3>
              <p className="text-purple-100 text-xl md:text-2xl mt-4 font-medium relative z-10">{t("landing.how.step3.desc")}</p>
            </div>

            {/* Empty space at the end to allow scrolling past the last card smoothly */}
            <div className="w-[10vw] shrink-0" />
          </div>
        </section>

        {/* Let AI Handle It Section (Dedicated) */}
        <section ref={aiSectionRef} className="relative w-full min-h-screen flex flex-col items-center justify-center py-32 px-4 overflow-hidden border-t border-slate-200/50 z-10 perspective-[1500px] dark:border-white/10">
          <div className="ai-header relative z-10 text-center space-y-6 max-w-3xl mb-12 md:mb-20">
             <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-fuchsia-500/30 bg-fuchsia-500/10 text-fuchsia-600 text-[10px] sm:text-xs font-bold uppercase tracking-widest shadow-[0_0_20px_rgba(217,70,239,0.1)]">
               <Zap className="w-3.5 h-3.5 sm:w-4 sm:h-4" /> {t("landing.ai.badge")}
             </div>
             <h2 className="text-3xl xs:text-4xl sm:text-5xl md:text-7xl font-black text-slate-900 tracking-tighter dark:text-white">
               {t("landing.ai.title").split("AI")[0]}
               <span className="text-transparent bg-clip-text bg-gradient-to-r from-fuchsia-500 to-indigo-600">
                 AI {t("landing.ai.title").split("AI")[1]}
               </span>
             </h2>
             <p className="text-slate-500 text-lg md:text-xl lg:text-2xl font-medium dark:text-slate-400">
               {t("landing.ai.desc")}
             </p>
          </div>

          {/* Interactive 3D Receipt Scanner */}
          <div className="ai-receipt relative w-full max-w-md bg-white rounded-xl shadow-[0_40px_100px_-20px_rgba(0,0,0,0.15)] p-8 transform-style-3d border border-slate-100 dark:bg-slate-800 dark:border-white/10">
            {/* The Laser */}
            <div className="absolute left-[-10%] right-[-10%] h-[3px] bg-fuchsia-500 shadow-[0_0_25px_6px_rgba(217,70,239,0.5)] z-50 animate-[scan_4s_infinite]"></div>

            {/* Receipt Header */}
            <div className="text-center mb-8 border-b border-slate-200 pb-4 dark:border-white/10">
              <h4 className="text-sm font-black text-slate-900 dark:text-white">{t("landing.ai.receipt.club")}</h4>
              <p className="text-[10px] text-slate-400 font-bold">{t("landing.ai.receipt.date")}</p>
            </div>

            {/* Line Items */}
            <div className="space-y-4 relative">
              <div className="flex justify-between text-xs font-medium text-slate-600 dark:text-slate-400">
                <span>{t("landing.ai.receipt.item1")}</span>
                <span>1,200,000 ₫</span>
              </div>
              <div className="flex justify-between text-xs font-medium text-slate-600 dark:text-slate-400">
                <span>{t("landing.ai.receipt.item2")}</span>
                <span>360,000 ₫</span>
              </div>
              <div className="flex justify-between text-xs font-medium text-slate-600 dark:text-slate-400">
                <span>{t("landing.ai.receipt.item3")}</span>
                <span>60,000 ₫</span>
              </div>
            </div>

            {/* Total */}
            <div className="flex justify-between pt-4 border-t border-slate-100 dark:border-white/5 mt-8">
              <span className="text-xl font-black text-slate-900 dark:text-white">{t("landing.ai.receipt.total")}</span>
              <span className="text-xl font-black text-emerald-600">1,620,000 ₫</span>
            </div>
          </div>
        </section>

        {/* Footer */}
        <footer className="relative py-32 border-t border-slate-200/50 overflow-hidden text-center z-30 dark:border-white/10">
          <div className="relative z-10 max-w-2xl mx-auto space-y-8 px-4">
            <h2 className="text-3xl sm:text-4xl md:text-6xl font-black tracking-tighter text-slate-900 mb-6 dark:text-white">
              {t("landing.footer.title")}
            </h2>
            <p className="text-slate-500 text-base sm:text-lg md:text-xl font-medium mb-10 max-w-xl mx-auto dark:text-slate-400">
              {t("landing.footer.desc")}
            </p>
            <Link href={user ? "/init" : "/register"}>
              <Button size="lg" className="h-16 px-10 rounded-full text-lg font-black bg-slate-900 text-white hover:bg-slate-800 shadow-xl shadow-slate-900/20 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100">
                {t("landing.footer.cta")}
              </Button>
            </Link>
          </div>
          <div className="relative z-10 mt-32">
            <p className="text-slate-400 text-xs font-bold uppercase tracking-widest">
              {t("landing.footer.copy", { year: new Date().getFullYear() })}
            </p>
          </div>
        </footer>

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
