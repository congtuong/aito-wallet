"use client";

import { useEffect, useRef } from "react";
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
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Mermaid } from "@/components/Mermaid";

export default function GuidePage() {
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
          ease: "elastic.out(1, 0.75)",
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
            ease: "power2.out",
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
          ease: "power2.out",
          overwrite: "auto",
        });
      };

      const handleMagneticLeave = () => {
        gsap.to(magneticBtn, {
          x: 0,
          y: 0,
          duration: 0.6,
          ease: "elastic.out(1, 0.3)",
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

  const steps = [
    {
      title: "Step 1: Create your Group",
      description:
        "Start by creating a group for your badminton session. You'll get a unique invite code to share with your friends.",
      icon: Trophy,
      color: "text-blue-500",
      bg: "bg-blue-500/10",
      tips: ["Give it a recognizable name", "You can manage multiple groups"],
    },
    {
      title: "Step 2: Add Members",
      description:
        "You don&apos;t need everyone to sign up immediately. Add &apos;Ghost Members&apos; to start tracking debts right away.",
      icon: Users,
      color: "text-emerald-500",
      bg: "bg-emerald-500/10",
      tips: [
        "Use ghost members for guest players",
        "History auto-links when they sign up later",
      ],
    },
    {
      title: "Step 3: Record an Expense",
      description:
        "Bought shuttles? Booked a court? Log a 'Cash Out' and pick how to split the cost.",
      icon: Receipt,
      color: "text-purple-500",
      bg: "bg-purple-500/10",
      tips: [
        "Equal, Custom, or Percentage splits",
        "The person who paid gets credited",
      ],
    },
    {
      title: "Step 4: Top up & Verify",
      description:
        "Members can top up their balance manually or via automated bank transfers.",
      icon: Wallet,
      color: "text-amber-500",
      bg: "bg-amber-500/10",
      tips: [
        "Manual payments need admin approval",
        "SePay auto-verifies bank transfers",
      ],
    },
    {
      title: "Step 5: Simplify Debts",
      description:
        "Check the Reports to see exactly who owes whom. Our algorithm simplifies debts to minimize transfers.",
      icon: Zap,
      color: "text-rose-500",
      bg: "bg-rose-500/10",
      tips: [
        "Settlement transfers clear balances",
        "Download CSV for your records",
      ],
    },
  ];

  const features = [
    {
      title: "AI Assistant",
      desc: "Just tell the AI what happened: 'I paid 500k for 2 courts, split between Me, Tuan and Hung.'",
      icon: Sparkles,
    },
    {
      title: "Recurring Costs",
      desc: "Set up automatic weekly bookings or monthly shuttle fees that apply itself.",
      icon: Repeat,
    },
    {
      title: "Audit Trail",
      desc: "Every single change is logged and can be reviewed. No more 'who changed what?'",
      icon: Shield,
    },
  ];

  return (
    <div ref={containerRef} className="space-y-12 pb-20">
      {/* Header */}
      <div className="guide-header-content space-y-4 max-w-3xl">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-900 text-white text-[10px] font-black uppercase tracking-widest">
          <HelpCircle className="w-3 h-3" /> User Guide
        </div>
        <h1 className="text-5xl font-black tracking-tighter text-slate-900">
          How to master your{" "}
          <span className="text-emerald-600">group finances.</span>
        </h1>
        <p className="text-xl text-slate-500 font-medium leading-relaxed">
          CourtPay makes managing badminton groups effortless. Follow these
          simple steps to go from zero to fully automated.
        </p>
      </div>

      {/* Main Steps */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {steps.map((step) => {
          const Icon = step.icon;
          return (
            <Card
              key={step.title}
              className="step-card group relative overflow-hidden border-slate-200/50 hover:shadow-2xl transition-all duration-500 hover:-translate-y-1 will-change-transform"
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
                <CardDescription className="text-slate-500 font-medium">
                  {step.description}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  {step.tips.map((tip, j) => (
                    <div
                      key={j}
                      className="flex items-center gap-2 text-xs font-bold text-slate-700"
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
        <Card className="step-card lg:col-span-1 bg-slate-900 text-white border-none shadow-xl flex flex-col justify-center p-8 overflow-hidden relative will-change-transform">
          <div className="bg-blob absolute top-0 right-0 w-64 h-64 bg-emerald-500/20 rounded-full blur-[80px] -translate-y-1/2 translate-x-1/2 will-change-transform" />
          <CardHeader className="p-0 mb-6 relative z-10">
            <CardTitle className="text-2xl font-black tracking-tight">
              Pro Features
            </CardTitle>
            <CardDescription className="text-slate-400">
              Unlock the full power of CourtPay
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
        <Card className="step-card border-emerald-100 bg-emerald-50/30 will-change-transform">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon w-10 h-10 rounded-full bg-emerald-500 flex items-center justify-center text-white shadow-lg">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <CardTitle className="text-lg">The AI Secretary</CardTitle>
                <CardDescription>
                  Talk to your money, literally.
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-slate-600 font-medium">
              Our AI Assistant isn&apos;t just a chatbot—it&apos;s a financial
              engine. It can:
            </p>
            <ul className="space-y-3">
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700">
                  <strong>Parse Receipts</strong>: Upload a photo, and the AI
                  extracts dates and line items automatically.
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700">
                  <strong>Handle Stories</strong>: &quot;I paid for 3 courts,
                  but Tuan only played on one. Split the rest equally.&quot;
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700">
                  <strong>Generate QR Codes</strong>: Ask for a payment link,
                  and it generates a pre-filled VietQR for you.
                </p>
              </li>
            </ul>
          </CardContent>
        </Card>

        <Card className="step-card border-blue-100 bg-blue-50/30 will-change-transform">
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="step-icon w-10 h-10 rounded-full bg-blue-500 flex items-center justify-center text-white shadow-lg">
                <Shield className="w-5 h-5" />
              </div>
              <div>
                <CardTitle className="text-lg">Automated Banking</CardTitle>
                <CardDescription>SePay Integration explained.</CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-slate-600 font-medium">
              Stop manually checking your bank app. With SePay:
            </p>
            <ul className="space-y-3">
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700">
                  <strong>Instant Matching</strong>: We match transfers to
                  members by phone number or memo content.
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700">
                  <strong>Real-time Balance</strong>: As soon as the money hits
                  your bank, the member sees their debt cleared.
                </p>
              </li>
              <li className="flex gap-3">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 shrink-0" />
                <p className="text-sm text-slate-700">
                  <strong>Admin Peace of Mind</strong>: You only get involved if
                  the system can&apos;t confidently match a payment.
                </p>
              </li>
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Deep Dive Section */}
      <div className="pt-12 border-t border-slate-200/50">
        <div className="grid md:grid-cols-2 gap-12 items-center">
          <div className="space-y-6">
            <h2 className="text-3xl font-black tracking-tight text-slate-900">
              Need more help?
            </h2>
            <p className="text-slate-500 font-medium">
              Our AI Assistant is trained on every feature. Just ask it
              &quot;How do I split an expense?&quot; or &quot;How do I add a new
              member?&quot; and it will guide you in real-time.
            </p>
            <div className="flex gap-4">
              <Button className="magnetic-button rounded-full h-12 px-8 bg-slate-900 font-bold group">
                Open Assistant{" "}
                <ChevronRight className="w-4 h-4 ml-2 group-hover:translate-x-1 transition-transform" />
              </Button>
              <Button
                variant="outline"
                className="rounded-full h-12 px-8 font-bold"
              >
                View FAQ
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
            <div className="absolute -bottom-6 -right-6 bg-white p-4 rounded-2xl shadow-xl border border-slate-100 max-w-[200px] hidden sm:block">
              <div className="flex items-center gap-2 mb-2">
                <MessageSquare className="w-4 h-4 text-blue-500" />
                <span className="text-[10px] font-black uppercase tracking-wider">
                  Expert Tip
                </span>
              </div>
              <p className="text-[10px] font-bold text-slate-600 leading-tight">
                Connect SePay to skip manual verification entirely. Your members
                will love the instant updates!
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
