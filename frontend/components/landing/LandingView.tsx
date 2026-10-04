"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";
import Link from "next/link";
import { Playfair_Display } from "next/font/google";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { MotionPathPlugin } from "gsap/MotionPathPlugin";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { Button } from "@/components/ui/button";
import {
  ArrowRight,
  LogOut,
  User as UserIcon,
} from "lucide-react";
import { useLocale } from "@/lib/locale-context";
import { LocaleToggle } from "@/components/LocaleToggle";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,

} from "@/components/ui/dropdown-menu";
import type { UserResponse } from "@/lib/types";
import { ProofChapter, LandingChapters } from "./LandingChapters";
import { HeroSpeechBubble } from "./HeroSpeechBubble";
import { HandoffChatPanel } from "@/components/landing/HandoffChatPanel";
import { createConfettiCannon, type ConfettiCannonController } from "./ConfettiCannon";

// Parsed easings preserve the approved scroll/3D choreography.
const landingEase = {
  ease0: gsap.parseEase("back.out(1.5)"),
  ease1: gsap.parseEase("back.out(2.5)"),
  ease2: gsap.parseEase("expo.out"),
  ease3: gsap.parseEase("none"),
  ease4: (p: number) => p * p,
  ease5: (p: number) => p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2,
  ease6: (p: number) => 1 - (1 - p) ** 2,
  ease7: (p: number) => p ** 3,
  ease8: (p: number) => p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2,
  ease9: (p: number) => 1 - (1 - p) ** 3,
  ease10: (p: number) => 1 - (1 - p) ** 4,
  ease11: gsap.parseEase("sine.inOut"),
};

interface LandingViewProps {
  user?: UserResponse | null;
  onLogout?: () => void;
}

const playfair = Playfair_Display({ subsets: ["latin", "vietnamese"], weight: ["600", "700"] });

const topbarThemes = [
  { trigger: ".hero-stage", brand: "#F7E6D4", text: "rgba(247, 230, 212, 0.9)", surface: "rgba(247, 230, 212, 0.12)", ctaBg: "rgba(247, 230, 212, 0.92)", ctaText: "#170817", ring: "rgba(247, 230, 212, 0.28)" },
  { trigger: ".proof-slide", brand: "#52708E", text: "rgba(16, 35, 59, 0.7)", surface: "rgba(247, 250, 253, 0.72)", ctaBg: "#0A1A2E", ctaText: "#F2F8FD", ring: "rgba(31, 78, 121, 0.16)" },
  { trigger: ".handoff-section", brand: "#FFE3B3", text: "rgba(255, 227, 179, 0.8)", surface: "rgba(8, 21, 39, 0.72)", ctaBg: "#FFE3B3", ctaText: "#0A1A2E", ring: "rgba(255, 227, 179, 0.24)" },
];

// Theme topbar cho từng panel của khối scroll ngang (đổi theo zone tiến độ
// trong onUpdate của scrollTween thay vì ScrollTrigger dọc — các panel không
// còn là section dọc để bắt trigger kiểu cũ). Index = thứ tự panel.
// Palette navy (xanh đen) chủ đạo cho toàn bộ phần sau hero: ink #0E2238,
// navy #1F4E79, steel #3E6D9C, sky #7FB4D9, pale #DCEAF7, ice #F5F9FE;
// vàng cát #FFE3B3 giữ làm màu nhấn (quả cầu / badge) trên nền tối.
const iceTheme = { trigger: "", brand: "#1F4E79", text: "rgba(14, 34, 56, 0.74)", surface: "rgba(255, 255, 255, 0.72)", ctaBg: "#1F4E79", ctaText: "#FFFFFF", ring: "rgba(31, 78, 121, 0.18)" };
const paleTheme = { trigger: "", brand: "#0E2238", text: "rgba(14, 34, 56, 0.72)", surface: "rgba(255, 255, 255, 0.6)", ctaBg: "#1F4E79", ctaText: "#FFFFFF", ring: "rgba(31, 78, 121, 0.16)" };
const navyTheme = { trigger: "", brand: "#DCEAF7", text: "rgba(220, 234, 247, 0.85)", surface: "rgba(220, 234, 247, 0.12)", ctaBg: "#DCEAF7", ctaText: "#081527", ring: "rgba(220, 234, 247, 0.28)" };
const horizontalThemes = [iceTheme, iceTheme, paleTheme, navyTheme, iceTheme];

// Theme topbar cho phần vệt xanh phủ màn của section 3 — trắng trên xanh
// phẳng, khớp ngôn ngữ minh họa của beat chuyển tiền (thay cho theme vàng/navy
// cũ vốn lạc tông trên nền xanh dương).
const handoffBlueTheme = { trigger: "", brand: "#FFFFFF", text: "rgba(255, 255, 255, 0.85)", surface: "rgba(255, 255, 255, 0.16)", ctaBg: "#FFFFFF", ctaText: "#2C4E9E", ring: "rgba(255, 255, 255, 0.35)" };

/**
 * Quả cầu lông cách điệu — “chữ ký” của nhóm. Cork hướng xuống dưới ở trạng
 * thái gốc (rotation 0); khi bay, GSAP xoay để cork luôn dẫn hướng bay.
 * Màu lấy từ palette chung: lông kem giấy, băng dán đỏ #CA2851, đế cát.
 */
function Shuttlecock({ className }: { className?: string }) {
  return (
    // viewBox mở đầu -5: ellipse lông giữa (cy 11, ry 13, + nửa stroke) thò lên
    // y=-3.2 — viewBox bắt đầu từ 0 sẽ XÉN PHẲNG đỉnh lông ở mọi chỗ dùng SVG này.
    <svg viewBox="0 -5 100 137" className={className} fill="none" aria-hidden="true">
      <ellipse cx="17" cy="17" rx="9" ry="13" transform="rotate(-27 17 17)" fill="#FFFDF8" stroke="#E2C3B2" strokeWidth="2.4" />
      <ellipse cx="50" cy="11" rx="9" ry="13" fill="#FFFDF8" stroke="#E2C3B2" strokeWidth="2.4" />
      <ellipse cx="83" cy="17" rx="9" ry="13" transform="rotate(27 83 17)" fill="#FFFDF8" stroke="#E2C3B2" strokeWidth="2.4" />
      <path d="M50 92 L15 24 Q50 42 85 24 Z" fill="#FFF7EA" stroke="#E2C3B2" strokeWidth="2.6" strokeLinejoin="round" />
      <path d="M50 90 L28 30 M50 90 L50 36 M50 90 L72 30" stroke="#E2C3B2" strokeWidth="2.2" strokeLinecap="round" />
      <rect x="33" y="88" width="34" height="11" rx="5.5" fill="#CA2851" />
      <path d="M35 99 h30 v8 a15 15 0 0 1 -30 0 Z" fill="#FFE3B3" stroke="#E8B45A" strokeWidth="2.4" />
    </svg>
  );
}

export function LandingView({ user, onLogout }: LandingViewProps) {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);
  const headerRef = useRef<HTMLElement>(null);
  const heroRef = useRef<HTMLElement>(null);
  const proofRef = useRef<HTMLElement>(null);
  const handoffRef = useRef<HTMLElement>(null);
  const horizontalRef = useRef<HTMLElement>(null);
  const halftoneCanvasRef = useRef<HTMLCanvasElement>(null);
  const confettiCanvasRef = useRef<HTMLCanvasElement>(null);
  const lenisRef = useRef<Lenis | null>(null);
  const navigateSection = (id: string) => {
    const target = document.getElementById(id);
    if (!target) return;
    const trigger = ScrollTrigger.getById("landing-horizontal");
    const panel = target.closest<HTMLElement>(".h-panel");
    const y = trigger && panel && window.innerWidth >= 1024
      ? trigger.start + (panel.offsetLeft / Math.max(1, (panel.parentElement?.scrollWidth ?? 0) - window.innerWidth)) * (trigger.end - trigger.start)
      : target.getBoundingClientRect().top + window.scrollY - 88;
    if (lenisRef.current) lenisRef.current.scrollTo(y, { duration: 1.1, force: true });
    else window.scrollTo({ top: y, behavior: "smooth" });
  };

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    let lenis: Lenis | undefined;
    const tick = (time: number) => lenis?.raf(time * 1000);
    const syncPreference = () => {
      gsap.ticker.remove(tick);
      lenis?.destroy();
      lenis = undefined;
      lenisRef.current = null;
      if (preference.matches) return;
      lenis = new Lenis({
        lerp: 0.085,
        smoothWheel: true,
        syncTouch: false,
        anchors: false,
        stopInertiaOnNavigate: true,
        prevent: (node) => node.closest('[role="dialog"], [role="menu"]') !== null,
      });
      lenisRef.current = lenis;
      lenis.on("scroll", ScrollTrigger.update);
      // Run scrolling before GSAP renders so all scenes share the same position.
      gsap.ticker.add(tick, false, true);
    };
    syncPreference();
    preference.addEventListener("change", syncPreference);
    return () => {
      preference.removeEventListener("change", syncPreference);
      gsap.ticker.remove(tick);
      lenis?.destroy();
      lenisRef.current = null;
    };
  }, []);

  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger, MotionPathPlugin);

    if (!containerRef.current) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let removeHalftoneResizeListener: (() => void) | undefined;
    let horizontalMM: ReturnType<typeof gsap.matchMedia> | undefined;
    let confettiCannon: ConfettiCannonController | undefined;
    const resizeConfetti = () => confettiCannon?.resize();

    const ctx = gsap.context(() => {
      const setTopbarTheme = (theme: (typeof topbarThemes)[number], immediate = false) => {
        if (!headerRef.current) return;

        const method = immediate ? gsap.set : gsap.to;

        method(headerRef.current, {
          "--topbar-brand": theme.brand,
          "--topbar-text": theme.text,
          "--topbar-surface": theme.surface,
          "--topbar-cta-bg": theme.ctaBg,
          "--topbar-cta-text": theme.ctaText,
          "--topbar-ring": theme.ring,
          duration: reduceMotion ? 0 : 0.55,
          ease: landingEase.ease9,
          overwrite: "auto",
        });
      };

      setTopbarTheme(topbarThemes[0], true);

      topbarThemes.forEach((theme) => {
        if (theme.trigger === ".handoff-section") return;

        const trigger = document.querySelector(theme.trigger);
        if (!trigger) return;

        ScrollTrigger.create({
          trigger,
          start: "top 18%",
          end: "bottom 18%",
          onEnter: () => setTopbarTheme(theme),
          onEnterBack: () => setTopbarTheme(theme),
        });
      });

      if (reduceMotion) {
        // Khối ngang: không thêm class .landing-horizontal nên CSS mặc định
        // giữ các panel xếp DỌC như section thường — nội dung vẫn cuộn tới
        // được, chỉ mất hiệu ứng. Trail + cầu lông ẩn sẵn theo CSS.
        gsap.set(".hero-title-line, .hero-copy, .hero-cta, .hero-dashboard, .hero-halftone-wrap, .hero-speech-bubble, .handoff-column, .handoff-orb, .h-reveal", {
          opacity: 1,
          y: 0,
          x: 0,
          scale: 1,
          rotateX: 0,
          rotateY: 0,
          filter: "blur(0px)",
        });
        gsap.set(".handoff-column", { height: "100vh", width: "100%", borderRadius: "0px" });
        gsap.set(".handoff-orb, .handoff-orb-shadow", { autoAlpha: 0 });
        ScrollTrigger.create({
          trigger: handoffRef.current,
          start: "top 18%",
          end: "bottom 18%",
          onEnter: () => setTopbarTheme(handoffBlueTheme),
          onEnterBack: () => setTopbarTheme(handoffBlueTheme),
        });
        gsap.set(".handoff-stage", { autoAlpha: 1 });
        // Reduce-motion: hiển thị thẳng trạng thái KẾT của beat chốt sổ
        // (panel đã lật sang mặt sau với các khối màu chốt sổ và confetti)
        gsap.set(".handoff-card-wrap", { autoAlpha: 1, scale: 1, y: 0 });
        gsap.set(".handoff-rotor", { rotationY: 180, rotateZ: 0, rotateX: 0 });
        gsap.set(".handoff-chat-bot, .handoff-chat-user, .handoff-chat-confirm, .handoff-back-block, .handoff-member-check, .handoff-stamp", {
          autoAlpha: 1,
          scale: 1,
          y: 0,
        });
        gsap.set(".handoff-success-check", { strokeDashoffset: 0 });
        gsap.set(".case-court-line", { strokeDashoffset: 0 });
        return;
      }

      // Halftone chỉ phụ thuộc ảnh gốc + devicePixelRatio (KHÔNG phụ thuộc
      // kích thước viewport) — nên resize chỉ cần render lại khi DPR đổi
      // (kéo cửa sổ sang màn hình khác), và debounce để không vẽ hàng nghìn
      // chấm liên tục trong lúc người dùng đang kéo resize.
      let lastHalftoneDpr = 0;

      const renderHalftone = () => {
        const canvas = halftoneCanvasRef.current;
        if (!canvas) return;

        const currentDpr = Math.min(window.devicePixelRatio || 1, 2);
        if (currentDpr === lastHalftoneDpr) return;
        lastHalftoneDpr = currentDpr;

        const image = new window.Image();
        image.src = "/renaissance-women.png";

        image.onload = () => {
          const width = image.naturalWidth;
          const height = image.naturalHeight;
          const dpr = Math.min(window.devicePixelRatio || 1, 2);
          const sourceCanvas = document.createElement("canvas");
          const sourceContext = sourceCanvas.getContext("2d", { willReadFrequently: true });
          const targetContext = canvas.getContext("2d");

          if (!sourceContext || !targetContext) return;

          sourceCanvas.width = width;
          sourceCanvas.height = height;
          sourceContext.drawImage(image, 0, 0, width, height);

          canvas.width = width * dpr;
          canvas.height = height * dpr;
          canvas.style.aspectRatio = `${width} / ${height}`;
          targetContext.setTransform(dpr, 0, 0, dpr, 0, 0);
          targetContext.clearRect(0, 0, width, height);

          const pixelData = sourceContext.getImageData(0, 0, width, height).data;
          const spacing = 5;

          for (let y = 2; y < height; y += spacing) {
            for (let x = 2; x < width; x += spacing) {
              const pixelIndex = (Math.floor(y) * width + Math.floor(x)) * 4;
              const red = pixelData[pixelIndex];
              const green = pixelData[pixelIndex + 1];
              const blue = pixelData[pixelIndex + 2];
              const alpha = pixelData[pixelIndex + 3];

              if (alpha < 24) continue;

              const brightness = (red * 0.299 + green * 0.587 + blue * 0.114) / 255;
              const shapeSeed = (x * 13 + y * 29) % 9;
              const radius = Math.max(1.15, 2.65 - brightness * 1.05 + (shapeSeed % 3) * 0.12);
              const opacity = Math.min(0.96, Math.max(0.52, alpha / 255 + (1 - brightness) * 0.18));

              targetContext.save();
              targetContext.globalAlpha = opacity;
              targetContext.fillStyle = `rgb(${red}, ${green}, ${blue})`;
              targetContext.translate(x, y);

              if (shapeSeed < 6) {
                targetContext.beginPath();
                targetContext.arc(0, 0, radius, 0, Math.PI * 2);
                targetContext.fill();
              } else if (shapeSeed < 8) {
                targetContext.beginPath();
                targetContext.ellipse(0, 0, radius * 1.18, radius * 0.9, 0, 0, Math.PI * 2);
                targetContext.fill();
              } else {
                targetContext.fillRect(-radius * 0.72, -radius * 0.72, radius * 1.44, radius * 1.44);
              }

              targetContext.restore();
            }
          }
        };
      };

      renderHalftone();
      let halftoneResizeTimer: number | undefined;
      const onHalftoneResize = () => {
        window.clearTimeout(halftoneResizeTimer);
        halftoneResizeTimer = window.setTimeout(renderHalftone, 200);
      };
      window.addEventListener("resize", onHalftoneResize);
      removeHalftoneResizeListener = () => {
        window.clearTimeout(halftoneResizeTimer);
        window.removeEventListener("resize", onHalftoneResize);
      };

      const heroTl = gsap.timeline({ defaults: { ease: landingEase.ease2 } });

      heroTl
        .fromTo(
          ".hero-title-line",
          { opacity: 0, y: 56, rotateX: -28, filter: "blur(18px)" },
          { opacity: 1, y: 0, rotateX: 0, filter: "blur(0px)", duration: 0.9, stagger: 0.1 }
        )
        .fromTo(".hero-copy", { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.7 }, "-=0.45")
        .fromTo(".hero-cta", { opacity: 0, y: 22, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.55, stagger: 0.08 }, "-=0.35")
        .fromTo(
          ".hero-dashboard",
          { opacity: 0, y: 42, scale: 0.94, rotateX: 16, rotateY: -12, filter: "blur(10px)" },
          { opacity: 1, y: 0, scale: 1, rotateX: 0, rotateY: -5, filter: "blur(0px)", duration: 1 },
          "-=0.8"
        )
        .fromTo(
          ".hero-halftone-wrap",
          { opacity: 0, x: -28, y: 24, scale: 0.96 },
          { opacity: 1, x: 0, y: 0, scale: 1, duration: 0.95 },
          "-=0.9"
        )
        .fromTo(
          ".hero-speech-bubble",
          { opacity: 0, scale: 0.72, y: 14, rotate: -3 },
          { opacity: 1, scale: 1, y: 0, rotate: 0, duration: 0.65, ease: landingEase.ease1 },
          "-=0.45"
        )
        .fromTo(".hero-orbit", { opacity: 0, x: -18, y: 12 }, { opacity: 1, x: 0, y: 0, duration: 0.9 }, "-=0.75")
        .fromTo(".hero-orbit-line", { strokeDashoffset: 260 }, { strokeDashoffset: 0, duration: 1.2, ease: landingEase.ease9, stagger: 0.08 }, "-=0.7");

      // Chỉ tween transform (composite-only). backgroundPosition từng nằm ở đây
      // là thừa: canvas không có background — nhưng vẫn ép recalc style mỗi frame.
      gsap.to(".hero-halftone-layer", {
        x: 22,
        y: -18,
        ease: landingEase.ease3,
        scrollTrigger: {
          trigger: heroRef.current,
          start: "top top",
          end: "+=340%",
          scrub: true,
          invalidateOnRefresh: true,
        },
      });

      gsap.to(".hero-orbit", {
        x: 34,
        y: -22,
        ease: landingEase.ease3,
        scrollTrigger: {
          trigger: heroRef.current,
          start: "top top",
          end: "+=340%",
          scrub: true,
          invalidateOnRefresh: true,
        },
      });

      // NOTE: pinSpacing:true (GSAP's auto-spacer) was tried here to fix the hero/proof
      // double-pin overlap (proof's pin engaging while hero's pin was still active).
      // It broke the section-2 SVG text-cutout reveal and roughly doubled total scroll
      // length, so it was reverted. Keep pinSpacing:false.
      //
      // hero -> proof is INTENTIONALLY left with no scroll-spacer / negative margin:
      // proof's SVG text-cutout has no background of its own, so its visible contrast
      // comes from hero (".hero-darken") still being pinned underneath while proof's
      // pin engages. Do not "fix" that overlap the way proof -> handoff is fixed below
      // (see ".proof-scroll-spacer") or the section-2 text loses its contrast source.
      //
      // Hero pin length = solo hero scroll (100vh, before proof arrives) + the overlap
      // window that hosts proof's whole card/text sequence (proofTl end must equal
      // hero-pin-end minus 100%). Currently +=340% -> a 240vh overlap. To retime the
      // proof slide, change BOTH numbers together, not the hero's solo 100vh feel.
      // Chỉ hero + proof dùng cơ chế pin thủ công (xem NOTE trên). Các section
      // 4-7 phía sau cuộn bình thường — không pin — để trang nhẹ và dễ đọc.
      const pinnedSections = [heroRef.current, proofRef.current].filter(Boolean) as HTMLElement[];

      pinnedSections.forEach((section, index) => {
        section.style.zIndex = String(index + 1);

        ScrollTrigger.create({
          trigger: section,
          start: "top top",
          end: section === heroRef.current ? "+=340%" : section === proofRef.current ? "+=300%" : "+=100%",
          pin: true,
          pinSpacing: false,
          anticipatePin: 1,
          invalidateOnRefresh: true,
        });

        const nextSection = pinnedSections[index + 1];

        if (nextSection) {
          const isHeroBehindProof = section === heroRef.current && nextSection === proofRef.current;

          if (isHeroBehindProof) {
            const heroStage = section.querySelector(".hero-stage");

            gsap.fromTo(
              heroStage,
              {
                "--hero-blur": "0px",
                "--hero-brightness": 1,
                "--hero-contrast": 1,
                scale: 1,
              },
              {
                // 10px thay vì 18px: blur là filter đắt nhất trang (áp lên CẢ
                // viewport gồm canvas halftone, chi phí ~ tuyến tính theo bán
                // kính). 10px nhìn qua lớp giấy/chữ cutout của proof gần như
                // không phân biệt được với 18px nhưng rẻ hơn hẳn.
                "--hero-blur": "10px",
                "--hero-brightness": 1,
                "--hero-contrast": 1.08,
                scale: 1.025,
                ease: landingEase.ease7,
                scrollTrigger: {
                  trigger: nextSection,
                  start: "top bottom",
                  end: "top top",
                  scrub: true,
                  invalidateOnRefresh: true,
                },
              }
            );
            return;
          }

          gsap.to(section, {
            opacity: 0.82,
            scale: 0.992,
            ease: landingEase.ease3,
            scrollTrigger: {
              trigger: nextSection,
              start: "top bottom",
              end: "top top",
              scrub: true,
              invalidateOnRefresh: true,
            },
          });
        }
      });

      // Tied directly to proof's own pin start (not a later spacer) so the card/text
      // sequence starts immediately. Its 240% length must exactly fill the hero/proof
      // overlap window (hero pin +=340% minus proof's 100vh natural gap): that overlap
      // is proof's only source of contrast for its text cutout, so the whole sequence
      // must finish before hero unpins. Keep this end in sync with the hero pin above.
      const proofTl = gsap.timeline({
        scrollTrigger: {
          trigger: proofRef.current,
          start: "top top",
          end: "+=240%",
          scrub: true,
          invalidateOnRefresh: true,
        },
      });

      // Explicit initial states for beer clink scene & proof copy
      // Text block starts hidden, emerges only after clink
      gsap.set(".proof-beer-stage", { opacity: 1, visibility: "visible" });
      gsap.set(".beer-arm-left", { x: 0, y: 10, rotate: -6 });
      gsap.set(".beer-mug-left", { rotate: -4 });
      gsap.set(".beer-liquid-left", { rotate: 5 });
      gsap.set(".beer-foam-left", { rotate: 4, x: 0, y: 0 });

      gsap.set(".beer-arm-right", { x: 0, y: 12, rotate: 6 });
      gsap.set(".beer-mug-right", { rotate: 4 });
      gsap.set(".beer-liquid-right", { rotate: -5 });
      gsap.set(".beer-foam-right", { rotate: -4, x: 0, y: 0 });

      gsap.set(".beer-spark", { opacity: 0, scale: 0.2, transformOrigin: "center center" });
      gsap.set(".beer-droplet", { opacity: 0, scale: 0.2, transformOrigin: "center center" });
      gsap.set(".beer-pop-explosion", { opacity: 0, scale: 0.1, rotate: -8, transformOrigin: "center center" });
      gsap.set(".beer-pop-lines", { opacity: 0, scale: 0.3, transformOrigin: "center center" });
      gsap.set(".beer-pop-splash", { opacity: 0, scale: 0.3, transformOrigin: "300px 108px" });

      gsap.set(".proof-copy", { opacity: 0, y: 35, scale: 0.96 });
      gsap.set(".hero-darken", { opacity: 0 });

      proofTl
        .to(".hero-darken", { opacity: 0.42, duration: 0.58, ease: landingEase.ease5 }, 0.02)
        .to(".hero-darken", { opacity: 0, duration: 0.18, ease: landingEase.ease3 }, 0.8)

        // 0-0.12: Prep motion (tay hơi ngửa ly ra lấy đà cụng)
        .to(".beer-arm-left", { x: -8, y: 6, rotate: -8, duration: 0.12, ease: landingEase.ease2 }, 0)
        .to(".beer-arm-right", { x: 8, y: 8, rotate: 8, duration: 0.12, ease: landingEase.ease2 }, 0)
        .to(".beer-liquid-left", { rotate: 6, duration: 0.12, ease: landingEase.ease2 }, 0)
        .to(".beer-liquid-right", { rotate: -6, duration: 0.12, ease: landingEase.ease2 }, 0)

        // 0.12-0.278: Approach arc to center with acceleration ease4 (organic offset reach timing)
        .to(".beer-arm-left", { x: 50.5, y: 0, rotate: 0, duration: 0.158, ease: landingEase.ease4 }, 0.12)
        .to(".beer-mug-left", { rotate: 0, duration: 0.158, ease: landingEase.ease4 }, 0.12)
        .to(".beer-liquid-left", { rotate: -4, duration: 0.158, ease: landingEase.ease3 }, 0.12)
        .to(".beer-foam-left", { rotate: -3, duration: 0.158, ease: landingEase.ease3 }, 0.12)

        .to(".beer-arm-right", { x: -50.5, y: 0, rotate: 0, duration: 0.143, ease: landingEase.ease4 }, 0.135)
        .to(".beer-mug-right", { rotate: 0, duration: 0.143, ease: landingEase.ease4 }, 0.135)
        .to(".beer-liquid-right", { rotate: 4, duration: 0.143, ease: landingEase.ease3 }, 0.135)
        .to(".beer-foam-right", { rotate: 3, duration: 0.143, ease: landingEase.ease3 }, 0.135)

        // 0.278: CONTACT CLINK! Spark flash & comic shockwave lines
        .fromTo(".beer-spark", { opacity: 0, scale: 0.2 }, { opacity: 1, scale: 1.4, duration: 0.02, ease: landingEase.ease2 }, 0.275)
        .to(".beer-spark", { opacity: 0, scale: 0.4, duration: 0.045, ease: landingEase.ease3 }, 0.295)

        .fromTo(
          ".beer-pop-lines",
          { opacity: 0, scale: 0.4 },
          { opacity: 1, scale: 1.25, duration: 0.03, ease: landingEase.ease2 },
          0.278
        )
        .to(".beer-pop-lines", { opacity: 0, scale: 1.45, duration: 0.07, ease: landingEase.ease4 }, 0.31)

        // Comic Pop-art "DZÔ!!!!!" explosion bubble:
        // Explosive burst on clink -> settles to an iconic celebratory badge floating proudly
        // It stays alive and lively as copy text appears and throughout the reading time!
        .fromTo(
          ".beer-pop-explosion",
          { opacity: 0, scale: 0.15, rotate: -10 },
          { opacity: 1, scale: 1.2, rotate: 2.5, duration: 0.035, ease: landingEase.ease1 },
          0.278
        )
        .to(".beer-pop-explosion", { scale: 0.96, rotate: -1, duration: 0.065, ease: landingEase.ease3 }, 0.313)
        // Gentle celebratory floating sway above mugs while text emerges & user reads:
        .to(".beer-pop-explosion", { scale: 1.02, y: -8, rotate: 1.5, duration: 0.22, ease: landingEase.ease6 }, 0.40)
        .to(".beer-pop-explosion", { scale: 0.98, y: -4, rotate: -0.5, duration: 0.24, ease: landingEase.ease3 }, 0.62)
        // Soft exit near end of proof chapter before transition to handoff:
        .to(".beer-pop-explosion", { opacity: 0, scale: 0.85, duration: 0.10, ease: landingEase.ease4 }, 0.86)

        // DRAMATIC "BAY NẮP" BEER SPLASH WAVES (Vệt bia văng cực đại bùng nổ sang hai bên)
        .fromTo(
          ".beer-pop-splash",
          { opacity: 0, scale: 0.25, transformOrigin: "300px 115px" },
          { opacity: 1, scale: 1.12, duration: 0.04, ease: landingEase.ease1 },
          0.278
        )
        .to(".beer-pop-splash", { scale: 1.22, y: -14, duration: 0.045, ease: landingEase.ease3 }, 0.318)
        .to(".beer-pop-splash", { opacity: 0, scale: 1.28, y: -22, duration: 0.035, ease: landingEase.ease4 }, 0.363)

        // 0.278-0.38: Explosive 16-droplet fountain arc across the sky
        .fromTo(".beer-droplet", { opacity: 0, scale: 0.2 }, { opacity: 1, scale: 1, duration: 0.02, ease: landingEase.ease1 }, 0.278)
        .to(".beer-droplet-1", { x: -95, y: -78, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-2", { x: 102, y: -84, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-3", { x: -125, y: -38, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-4", { x: 128, y: -42, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-5", { x: -24, y: -115, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-6", { x: 28, y: -120, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-7", { x: -75, y: -55, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-8", { x: 80, y: -58, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-9", { x: -60, y: -90, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-10", { x: 65, y: -92, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-11", { x: -110, y: -70, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-12", { x: 115, y: -72, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-13", { x: 0, y: -130, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-14", { x: -45, y: -105, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-15", { x: -35, y: -85, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet-16", { x: 45, y: -105, duration: 0.09, ease: landingEase.ease6 }, 0.278)
        .to(".beer-droplet", { opacity: 0, scale: 0.5, y: "+=16", duration: 0.045, ease: landingEase.ease4 }, 0.355)

        // 0.278-0.34: "BAY NẮP" FOAM ERUPTION (Chỏm bọt kem nảy tung vọt lên không trung!)
        .to(
          ".beer-foam-left",
          { y: -26, x: -6, rotate: -14, duration: 0.042, ease: landingEase.ease1 },
          0.278
        )
        .to(
          ".beer-foam-right",
          { y: -26, x: 6, rotate: 14, duration: 0.042, ease: landingEase.ease1 },
          0.278
        )
        // Nắp bọt lơ lửng ở đỉnh cao
        .to(".beer-foam-left", { y: -18, x: -3, rotate: -7, duration: 0.045, ease: landingEase.ease3 }, 0.320)
        .to(".beer-foam-right", { y: -18, x: 3, rotate: 7, duration: 0.045, ease: landingEase.ease3 }, 0.320)
        // Rơi đáp trở lại miệng vại, dập dềnh đàn hồi
        .to(".beer-foam-left", { y: 2, x: 0, rotate: 1, duration: 0.045, ease: landingEase.ease9 }, 0.365)
        .to(".beer-foam-right", { y: 2, x: 0, rotate: -1, duration: 0.045, ease: landingEase.ease9 }, 0.365)

        // 0.285-0.34: Recoil rebound (mugs bounce back from impact, beer sloshes)
        .to(".beer-arm-left", { x: 36, y: 3, rotate: -2.5, duration: 0.055, ease: landingEase.ease9 }, 0.285)
        .to(".beer-mug-left", { rotate: -1.5, duration: 0.055, ease: landingEase.ease9 }, 0.285)
        .to(".beer-arm-right", { x: -36, y: 3, rotate: 2.5, duration: 0.055, ease: landingEase.ease9 }, 0.285)
        .to(".beer-mug-right", { rotate: 1.5, duration: 0.055, ease: landingEase.ease9 }, 0.285)
        .to(".beer-liquid-left", { rotate: 8, y: -4, duration: 0.055, ease: landingEase.ease9 }, 0.285)
        .to(".beer-liquid-right", { rotate: -8, y: -4, duration: 0.055, ease: landingEase.ease9 }, 0.285)

        // 0.34-0.42: Secondary elastic bounce toward center (settle)
        .to(".beer-arm-left", { x: 44, y: 1, rotate: -0.8, duration: 0.08, ease: landingEase.ease3 }, 0.34)
        .to(".beer-mug-left", { rotate: -0.4, duration: 0.08, ease: landingEase.ease3 }, 0.34)
        .to(".beer-arm-right", { x: -44, y: 1, rotate: 0.8, duration: 0.08, ease: landingEase.ease3 }, 0.34)
        .to(".beer-mug-right", { rotate: 0.4, duration: 0.08, ease: landingEase.ease3 }, 0.34)
        .to(".beer-liquid-left", { rotate: -1, y: 0, duration: 0.08, ease: landingEase.ease3 }, 0.34)
        .to(".beer-liquid-right", { rotate: 1, y: 0, duration: 0.08, ease: landingEase.ease3 }, 0.34)

        // 0.38-0.52: TEXT REVEALS PROUDLY UNDER THE CLINKING MUGS!
        .fromTo(
          ".proof-copy",
          { opacity: 0, y: 34, scale: 0.96 },
          { opacity: 1, y: 0, scale: 1, duration: 0.14, ease: landingEase.ease9 },
          0.38
        )

        // 0.42-0.64: CONTINUOUS CELEBRATORY MOTION:
        // Hai tay cùng khẽ nâng cao ly chúc mừng khi dòng chữ hiện ra
        .to(".beer-arm-left", { x: 42, y: -7, rotate: -1.2, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-mug-left", { rotate: 0.8, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-arm-right", { x: -42, y: -7, rotate: 1.2, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-mug-right", { rotate: -0.8, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-liquid-left", { rotate: 2, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-liquid-right", { rotate: -2, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-foam-left", { rotate: 1.5, y: -1, duration: 0.22, ease: landingEase.ease6 }, 0.42)
        .to(".beer-foam-right", { rotate: -1.5, y: -1, duration: 0.22, ease: landingEase.ease6 }, 0.42)

        // 0.64-0.86: Gentle float & celebratory toast hold (đung đưa giữ ly vui vẻ trong khi người dùng đọc bài)
        .to(".beer-arm-left", { x: 43.5, y: -3, rotate: -0.5, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-mug-left", { rotate: 0, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-arm-right", { x: -43.5, y: -3, rotate: 0.5, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-mug-right", { rotate: 0, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-liquid-left", { rotate: 0, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-liquid-right", { rotate: 0, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-foam-left", { rotate: 0, y: 0, duration: 0.22, ease: landingEase.ease3 }, 0.64)
        .to(".beer-foam-right", { rotate: 0, y: 0, duration: 0.22, ease: landingEase.ease3 }, 0.64)

        // 0.86-1.00: Smooth transition window
        .to({}, { duration: 0.14 }, 0.86);

      // Fade-to-white timing over the proof pin (+=300%): hold through the card/text
      // sequence (0-240vh -> 0.8), then fade over the ENTIRE remaining pin — it
      // completes exactly at the pin end, which is also the handoff pin start, so
      // there is zero dead-white scroll between sections 2 and 3. Keep in sync with
      // the proof pin end above.
      if (proofRef.current) {
        gsap.to(proofRef.current, {
          keyframes: [
            { opacity: 1, duration: 0.8 },
            { opacity: 0, duration: 0.2, ease: landingEase.ease4 },
          ],
          scrollTrigger: {
            trigger: proofRef.current,
            start: "top top",
            end: "+=300%",
            scrub: true,
            invalidateOnRefresh: true,
          },
        });
      }

      // Hero must be fully faded out BEFORE proof's fade-to-white above: hero stays
      // pinned (as proof's contrast source), and with pinSpacing:false it lingers in
      // the viewport for another 100vh after unpinning — without this it shows back
      // through the now-transparent proof (section 1 flashing between sections 2/3).
      // The fade itself is invisible to the user: it runs while proof's opaque paper
      // fully covers the screen. Keep it ending before proof's fade starts (0.8).
      if (heroRef.current && proofRef.current) {
        gsap.to(heroRef.current, {
          keyframes: [
            { autoAlpha: 1, duration: 0.56 },
            { autoAlpha: 0, duration: 0.1, ease: landingEase.ease4 },
            { autoAlpha: 0, duration: 0.34 },
          ],
          scrollTrigger: {
            trigger: proofRef.current,
            start: "top top",
            end: "+=300%",
            scrub: true,
            invalidateOnRefresh: true,
          },
        });
      }

      const handoffLightTheme = topbarThemes[1];
      const handoffColorTheme = handoffBlueTheme;
      let handoffThemeZone: "light" | "color" | null = null;

      // Trail reveal is height-based (grow downward from 0) with static rounded
      // BOTTOM corners (half the column width, so the leading edge is a semicircle
      // hugging the ball's curvature), NOT a clip-path wipe: animating "inset(... round ...)"
      // strings breaks in GSAP (the browser re-serializes the clip-path into a
      // different shape, the numbers map to the wrong corners, and the TOP of the
      // trail ends up rounded). Height + borderRadius are plain number tweens.
      gsap.set(".handoff-column", {
        autoAlpha: 1,
        height: 0,
        borderBottomLeftRadius: "10rem",
        borderBottomRightRadius: "10rem",
      });
      // y:-18rem: đáy trái cầu lông (cao ~14-17rem tùy breakpoint) nằm sát mép
      // trên viewport — đứng yên thì vô hình, vừa cuộn là lao vào khung hình
      // ngay, không có quãng cuộn chết.
      gsap.set(".handoff-orb", { autoAlpha: 1, xPercent: -50, y: "-18rem", scale: 0.96 });
      gsap.set(".handoff-orb-shadow", { autoAlpha: 0, xPercent: -50, y: "-18rem" });
      // Sân khấu (.handoff-stage) ban đầu ẩn hoàn toàn — bên trong vệt rơi chỉ có
      // background phẳng + chấm bi; chỉ khi vệt bung rộng ra toàn màn hình mới hiện.
      gsap.set(".handoff-stage", { autoAlpha: 0 });
      gsap.set(".handoff-card-wrap", { autoAlpha: 0, scale: 0.94, y: 16 });
      gsap.set(".handoff-rotor", { rotationY: 0, rotateZ: 0, rotateX: 0 });
      gsap.set(".handoff-chat-bot, .handoff-chat-user, .handoff-chat-confirm", { autoAlpha: 0, y: 10 });
      gsap.set(".handoff-qr-scanner", { autoAlpha: 0, y: 0 });
      gsap.set(".handoff-ripple", { xPercent: -50, yPercent: -50, scale: 0, opacity: 0 });
      const rippleOrigin = (axis: "x" | "y") => {
        const card = handoffRef.current?.querySelector(".handoff-card-wrap")?.getBoundingClientRect();
        const scene = handoffRef.current?.querySelector(".handoff-transfer")?.getBoundingClientRect();
        if (!card || !scene) return 0;
        return axis === "x" ? card.left + card.width / 2 - scene.left - scene.width / 2 : card.top + card.height / 2 - scene.top - scene.height / 2;
      };
      const rippleScale = () => Math.hypot(window.innerWidth, window.innerHeight) / 90;
      gsap.set(".handoff-flash", { opacity: 0 });
      gsap.set(".handoff-member-check", { scale: 0 });
      gsap.set(".handoff-stamp", { scale: 1, rotate: 12, autoAlpha: 1 });
      gsap.set(".handoff-success-check", { strokeDasharray: 40, strokeDashoffset: 40 });
      gsap.set(".handoff-orbit, .handoff-orbit2", { xPercent: -50, yPercent: -50 });

      // Pin 400% (thay vì 240% cũ): +160vh chứa beat "chuyển tiền" cuối —
      // các beat cũ được nén về 0-0.56 nhưng độ dài cuộn TUYỆT ĐỐI gần như
      // giữ nguyên (0.56 × 400% ≈ hệ số cũ × 240%).
      if (confettiCanvasRef.current) {
        confettiCannon = createConfettiCannon(confettiCanvasRef.current);
        window.addEventListener("resize", resizeConfetti);
      }
      let celebrationPlayed = false;
      const handoffTl = gsap.timeline({
        scrollTrigger: {
          trigger: handoffRef.current,
          start: "top top",
          end: "+=400%",
          scrub: true,
          pin: true,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            // 0.48: vệt bung đủ 100% màn hình, chuyển sang theme color
            const zone = self.progress < 0.48 ? "light" : "color";
            if (zone !== handoffThemeZone) {
              handoffThemeZone = zone;
              setTopbarTheme(zone === "light" ? handoffLightTheme : handoffColorTheme);
            }
            if (self.progress < 0.85) {
              celebrationPlayed = false;
              confettiCannon?.clear();
            } else if (self.progress >= 0.92 && !celebrationPlayed && self.direction > 0) {
              celebrationPlayed = true;
              const card = handoffRef.current?.querySelector(".handoff-card-wrap")?.getBoundingClientRect();
              const canvas = confettiCanvasRef.current?.getBoundingClientRect();
              if (card && canvas) confettiCannon?.fire(card.left + card.width / 2 - canvas.left, card.top + card.height * 0.35 - canvas.top);
            }
          },
          onLeave: () => confettiCannon?.clear(),
          onLeaveBack: () => confettiCannon?.clear(),
        },
      });

      // "Push" choreography: ball and trail BOTH accelerate (power1.in) from a near
      // standstill. At the start the ball sits nested in the trail's rounded head;
      // because the ball's total travel (-18rem -> 108vh) is longer than the trail's
      // (0 -> 100vh) over a similar duration, it accelerates harder, overtakes the
      // tip mid-fall (reads as the ball punching/pushing out of the color), and
      // fully clears the bottom of the viewport BEFORE the side-spread at 0.35.
      handoffTl
        .to(".handoff-column", { height: "100vh", duration: 0.28, ease: landingEase.ease4 }, 0.01)
        .to(".handoff-orb", { xPercent: -50, y: "108vh", scale: 1, duration: 0.32, ease: landingEase.ease4 }, 0.01)
        .to(".handoff-orb-shadow", { autoAlpha: 0.55, duration: 0.07, ease: landingEase.ease3 }, 0.035)
        .to(".handoff-orb-shadow", { y: "108vh", duration: 0.32, ease: landingEase.ease4 }, 0.01)
        // Đầu bo tròn duỗi thẳng ngay khi vệt chạm đáy (height xong ở 0.29).
        .to(".handoff-column", { borderBottomLeftRadius: "0rem", borderBottomRightRadius: "0rem", duration: 0.05, ease: landingEase.ease6 }, 0.29)
        // Bung ra hai bên nhanh gọn — cùng một màu xanh phẳng, không đổi màu.
        // (Bung sớm + beat chuyển tiền vào ngay sau: không còn khoảng cuộn
        // "màn xanh trống rỗng" như bản trước.)
        .to(".handoff-column", { width: "100%", duration: 0.16, ease: landingEase.ease8 }, 0.32)
        // Sân khấu chuyển tiền: ban đầu ẩn (chỉ có background), chỉ xuất hiện khi vệt màu bung rộng ra toàn màn hình (>= 0.48)
        .fromTo(
          ".handoff-stage",
          { autoAlpha: 0 },
          { autoAlpha: 1, duration: 0.04, ease: landingEase.ease6 },
          0.48
        );

      // ===== Beat CHAT CHUYỂN TIỀN & LẬT 3D CHỐT SỔ (0.48 -> 1.0) =====
      // Sau khi vệt bung đủ 100% màn hình ở 0.48 và sân khấu hiện hoàn toàn:
      // 1. Chat panel trượt vào nhẹ nhàng (0.52 -> 0.58)
      // 2. Yêu cầu thanh toán kèm QR code từ CourtPay Bot (0.54 -> 0.62)
      // 3. Tia quét scanner duyệt qua QR code (0.62 -> 0.70)
      // 4. Tin nhắn người dùng "Mình chuyển rồi nhé" (0.70 -> 0.77)
      // 5. Bot xác nhận "Đã nhận 1.620.000 ₫" (0.77 -> 0.84)
      // 6. Dừng đọc xác nhận trước khi lật ở 0.85.
      // 7. Lật 3D và ổn định (0.85 -> 0.94), mặt sau giữ tới 1.0.
      handoffTl
        .fromTo(
          ".handoff-card-wrap",
          { autoAlpha: 0, scale: 0.94, y: 16 },
          { autoAlpha: 1, scale: 1, y: 0, duration: 0.06, ease: landingEase.ease9 },
          0.52
        )
        .fromTo(
          ".handoff-chat-bot",
          { autoAlpha: 0, y: 12 },
          { autoAlpha: 1, y: 0, duration: 0.06, ease: landingEase.ease9 },
          0.54
        )
        // Tia quét QR code
        .fromTo(
          ".handoff-qr-scanner",
          { autoAlpha: 0, y: 0 },
          {
            autoAlpha: 1,
            y: (_index: number, target: HTMLElement) => (target.parentElement?.clientHeight ?? 0) * 0.85,
            duration: 0.06,
            ease: landingEase.ease5,
          },
          0.62
        )
        .to(".handoff-qr-scanner", { autoAlpha: 0, duration: 0.02, ease: landingEase.ease6 }, 0.68)
        .fromTo(
          ".handoff-qr-box",
          { borderColor: "rgba(226,232,240,1)" },
          { borderColor: "rgba(59,130,246,0.85)", duration: 0.03, yoyo: true, repeat: 1, ease: landingEase.ease11 },
          0.63
        )
        // Tin nhắn người dùng
        .fromTo(
          ".handoff-chat-user",
          { autoAlpha: 0, y: 10, scale: 0.96 },
          { autoAlpha: 1, y: 0, scale: 1, duration: 0.05, ease: landingEase.ease9 },
          0.70
        )
        // Bot xác nhận đã nhận tiền
        .fromTo(
          ".handoff-chat-confirm",
          { autoAlpha: 0, y: 10 },
          { autoAlpha: 1, y: 0, duration: 0.05, ease: landingEase.ease9 },
          0.77
        )
        // Lật 3D sang mặt sau (stage đã đạt autoAlpha 1 từ 0.52, không có opacity < 1 trên preserve-3d)
        .to(
          ".handoff-rotor",
          { rotationY: 180, rotateZ: -2, rotateX: 4, duration: 0.07, ease: landingEase.ease8 },
          0.85
        )
        .to(
          ".handoff-rotor",
          { rotateZ: 0, rotateX: 0, duration: 0.02, ease: landingEase.ease6 },
          0.92
        )
        // Mặt sau: khối màu & confetti bung nở mừng chốt sổ
        .fromTo(
          ".handoff-back-block",
          { scale: 0.95 },
          { scale: 1, duration: 0.025, ease: landingEase.ease9, stagger: 0.005 },
          0.91
        )
        .fromTo(
          ".handoff-stamp",
          { scale: 2.5, rotate: -28, autoAlpha: 0 },
          { scale: 1, rotate: 12, autoAlpha: 1, duration: 0.04, ease: landingEase.ease1 },
          0.885
        )
        .fromTo(
          ".handoff-success-check",
          { strokeDashoffset: 40 },
          { strokeDashoffset: 0, duration: 0.03, ease: landingEase.ease9 },
          0.915
        )
        .set(".handoff-ripple", { x: () => rippleOrigin("x"), y: () => rippleOrigin("y") }, 0.84)
        .fromTo(
          ".handoff-ripple-outer",
          { scale: 0, opacity: 0.85 },
          { x: () => rippleOrigin("x"), y: () => rippleOrigin("y"), scale: rippleScale, opacity: 0, duration: 0.13, ease: landingEase.ease9, immediateRender: false },
          0.85
        )
        .fromTo(
          ".handoff-ripple-inner",
          { scale: 0, opacity: 0.9 },
          { x: () => rippleOrigin("x"), y: () => rippleOrigin("y"), scale: rippleScale, opacity: 0, duration: 0.12, ease: landingEase.ease9, immediateRender: false },
          0.87
        )
        .to(".handoff-flash", { opacity: 0.22, duration: 0.015, ease: landingEase.ease3 }, 0.885)
        .to(".handoff-flash", { opacity: 0, duration: 0.065, ease: landingEase.ease6 }, 0.9)
        .fromTo(".handoff-member-check", { scale: 0 }, { scale: 1, duration: 0.02, stagger: 0.004, ease: landingEase.ease0 }, 0.93)
        // Hold the result; keep the timeline exactly 1 so its beats match scroll progress.
        .to({}, { duration: 0.035 }, 0.965);

      // Decor sống theo thời gian thực (không gắn scroll), chỉ chạy khi
      // section 3 trên màn hình: orbit đứt nét xoay chậm.
      gsap.to(".handoff-orbit", {
        rotation: 360,
        duration: 46,
        ease: landingEase.ease3,
        repeat: -1,
        scrollTrigger: { trigger: handoffRef.current, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
      });
      // Orbit trong xoay NGƯỢC chiều, chậm hơn — hai vành lệch nhịp cho chiều sâu.
      gsap.to(".handoff-orbit2", {
        rotation: -360,
        duration: 64,
        ease: landingEase.ease3,
        repeat: -1,
        scrollTrigger: { trigger: handoffRef.current, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
      });

      // Floating items (đồng tiền, biểu tượng) dập dềnh nhẹ nhàng
      gsap.to(".handoff-float-item", {
        y: -14,
        duration: 3.4,
        yoyo: true,
        repeat: -1,
        ease: landingEase.ease11,
        stagger: 0.35,
        scrollTrigger: { trigger: handoffRef.current, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
      });

      // Trái cầu lông đung đưa nhẹ theo thời gian thực khi rơi (không gắn
      // scroll) — cùng thủ pháp flutter với trái cầu ở khối scroll ngang.
      // scrollTrigger toggleActions: tween vô hạn chỉ chạy khi section 3 đang
      // trên màn hình, không đốt CPU suốt cả trang.
      gsap.fromTo(
        ".handoff-orb-flutter",
        { rotation: -3.5 },
        {
          rotation: 3.5,
          transformOrigin: "50% 80%",
          duration: 1.2,
          ease: landingEase.ease11,
          yoyo: true,
          repeat: -1,
          scrollTrigger: { trigger: handoffRef.current, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
        }
      );

      // ===== Khối scroll NGANG (sections 4-7) =====
      // Pattern chuẩn từ các showcase GSAP (horizontal "fake scroll"):
      // - Pin cả .horizontal-section, tween .h-track sang trái đúng bằng
      //   (scrollWidth - innerWidth), ease none + scrub — cuộn dọc "giả" thành
      //   trượt ngang.
      // - Entrance animation bên trong panel dùng containerAnimation:
      //   scrollTween — API riêng của ScrollTrigger cho scroller ngang ảo
      //   (trigger "left 70%" = mép trái panel chạm 70% bề ngang viewport).
      // - Quả cầu lông bay NGANG dọc một path sóng (MotionPathPlugin); vệt
      //   trắng uốn lượn chính là path đó tự vẽ bằng strokeDashoffset cùng
      //   tiến độ scrub — đầu vệt vì thế luôn bám ngay sau quả cầu.
      // Chỉ bật từ >=1024px; dưới đó giữ scroll dọc + reveal thường (CSS mặc
      // định xếp panel dọc, class .landing-horizontal mới bật layout ngang).
      horizontalMM = gsap.matchMedia();

      horizontalMM.add("(min-width: 1024px)", () => {
        const container = horizontalRef.current;
        const track = container?.querySelector<HTMLElement>(".h-track");
        if (!container || !track) return;

        containerRef.current?.classList.add("landing-horizontal");

        const panels = gsap.utils.toArray<HTMLElement>(".h-panel", track);
        const distance = () => track.scrollWidth - window.innerWidth;

        // Vệt + trái cầu phải KHÓA CỨNG vào chuyển động của track. Trước đây
        // track / dash / motionPath là 3 tween với 3 ScrollTrigger scrub
        // riêng — mỗi cái tự nội suy lag scrub nên cuộn nhanh là trái cầu
        // trượt lệch khỏi đầu vệt. Giờ dash + motionPath là tween PAUSED,
        // được gán progress trực tiếp từ tween x của track (onUpdate bên
        // dưới) — cùng một con số sau scrub, không còn đường nào lệch pha.
        const trailPaths = gsap.utils.toArray<SVGPathElement>(".h-trail-draw", track);
        const trailPath = trailPaths[trailPaths.length - 1];
        let trailTween: gsap.core.Tween | null = null;
        let shuttleTween: gsap.core.Tween | null = null;

        if (trailPath) {
          const trailLength = trailPath.getTotalLength();
          gsap.set(trailPaths, { strokeDasharray: trailLength, strokeDashoffset: trailLength });
          trailTween = gsap.to(trailPaths, { strokeDashoffset: 0, ease: landingEase.ease3, duration: 1, paused: true });
          // autoRotate -90: cork của SVG chĩa xuống ở trạng thái gốc, trừ 90°
          // để cork luôn dẫn đầu theo tiếp tuyến đường bay (bay sang phải).
          shuttleTween = gsap.to(".h-shuttle", {
            motionPath: { path: trailPath, align: trailPath, alignOrigin: [0.5, 0.42], autoRotate: -90 },
            ease: landingEase.ease3,
            duration: 1,
            paused: true,
          });
        }

        let hZone = -1;
        // sync.tween = chính scrollTween, gán SAU khi tạo: onUpdate bị GSAP
        // gọi đồng bộ ngay trong gsap.to() (immediateRender của scrub) — lúc
        // đó const scrollTween chưa khởi tạo xong (TDZ). Không dùng this vì
        // React Compiler bỏ qua component có `this` trong function.
        const sync: { tween?: gsap.core.Tween } = {};
        const scrollTween = gsap.to(track, {
          x: () => -distance(),
          ease: landingEase.ease3,
          onUpdate: () => {
            if (!sync.tween) return;
            // progress() của chính tween x = giá trị ĐÃ qua scrub smoothing.
            const p = sync.tween.progress();
            trailTween?.progress(p);
            shuttleTween?.progress(p);
          },
          scrollTrigger: {
            id: "landing-horizontal",
            trigger: container,
            start: "top top",
            end: () => "+=" + distance(),
            pin: true,
            scrub: true,
            anticipatePin: 1,
            invalidateOnRefresh: true,
            // Lenis owns inertia; no snap while tuning the scrolling feel.
            onUpdate: (self) => {
              const zone = Math.min(panels.length - 1, Math.floor(self.progress * panels.length));
              if (zone !== hZone) {
                hZone = zone;
                setTopbarTheme(horizontalThemes[zone] ?? horizontalThemes[horizontalThemes.length - 1]);
              }
            },
            // Resize đổi scale svg -> ma trận align của motionPath phải đo lại
            // (invalidate) rồi trả về đúng progress hiện tại.
            onRefresh: () => {
              if (shuttleTween) {
                const p = shuttleTween.progress();
                shuttleTween.invalidate().progress(p);
              }
            },
          },
        });

        sync.tween = scrollTween;

        // Đặt trạng thái ban đầu (trái cầu nằm ở điểm xuất phát của path thay
        // vì góc 0,0 của track trước lần cuộn đầu tiên).
        trailTween?.progress(0);
        shuttleTween?.progress(0);

        panels.forEach((panel) => {
          const items = panel.querySelectorAll(".h-reveal");
          if (!items.length) return;
          gsap.fromTo(
            items,
            { autoAlpha: 0, y: 46, filter: "blur(8px)" },
            {
              autoAlpha: 1,
              y: 0,
              // filter PHẢI có ở trạng thái đích, thiếu là mờ vĩnh viễn.
              filter: "blur(0px)",
              duration: 0.7,
              stagger: 0.09,
              ease: landingEase.ease10,
              scrollTrigger: { trigger: panel, containerAnimation: scrollTween, start: "left 70%", toggleActions: "play none none reverse" },
            }
          );
        });

        gsap.fromTo(
          ".case-court-line",
          { strokeDashoffset: 1100 },
          {
            strokeDashoffset: 0,
            duration: 1.2,
            ease: landingEase.ease9,
            scrollTrigger: { trigger: ".origin-panel", containerAnimation: scrollTween, start: "left 62%" },
          }
        );

        // Chao lắc theo thời gian thực (không gắn scroll) để quả cầu vẫn
        // "sống" khi người dùng dừng cuộn giữa chừng. toggleActions: chỉ
        // chạy khi khối ngang đang trên màn hình.
        if (trailPath) {
          gsap.fromTo(
            ".h-shuttle-flutter",
            { rotation: -4 },
            {
              rotation: 4,
              transformOrigin: "50% 78%",
              duration: 1.3,
              ease: landingEase.ease11,
              yoyo: true,
              repeat: -1,
              scrollTrigger: { trigger: container, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
            }
          );
        }

        return () => {
          containerRef.current?.classList.remove("landing-horizontal");
        };
      });

      // Mobile / tablet: panel xếp dọc, reveal thường theo trục dọc.
      horizontalMM.add("(max-width: 1023.98px)", () => {
        gsap.utils.toArray<HTMLElement>(".h-panel").forEach((panel, index) => {
          ScrollTrigger.create({ trigger: panel, start: "top 18%", end: "bottom 18%", onEnter: () => setTopbarTheme(horizontalThemes[index]), onEnterBack: () => setTopbarTheme(horizontalThemes[index]), onToggle: (self) => { if (self.isActive) setTopbarTheme(horizontalThemes[index], true); } });
          const items = panel.querySelectorAll(".h-reveal");
          if (!items.length) return;
          gsap.fromTo(
            items,
            { autoAlpha: 0, y: 36 },
            {
              autoAlpha: 1,
              y: 0,
              duration: 0.65,
              stagger: 0.08,
              ease: landingEase.ease10,
              scrollTrigger: { trigger: panel, start: "top 75%" },
            }
          );
        });

        gsap.fromTo(
          ".case-court-line",
          { strokeDashoffset: 1100 },
          { strokeDashoffset: 0, duration: 1.2, ease: landingEase.ease9, scrollTrigger: { trigger: ".origin-panel", start: "top 68%" } }
        );
      });

      requestAnimationFrame(() => ScrollTrigger.refresh());

    }, containerRef);

    return () => {
      removeHalftoneResizeListener?.();
      window.removeEventListener("resize", resizeConfetti);
      confettiCannon?.destroy();
      // matchMedia tạo tween/trigger trong callback bất đồng bộ (khi media
      // khớp) nên nằm ngoài phạm vi ghi của gsap.context — phải revert riêng.
      horizontalMM?.revert();
      ctx.revert();
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className="relative min-h-screen overflow-hidden bg-[#FFFDF8] text-[#2A1218] selection:bg-[#FF6766]/30 selection:text-[#2A1218]"
    >
      <header ref={headerRef} className="landing-header fixed inset-x-0 top-0 z-[9999] isolate flex items-center justify-between px-6 py-6 transition-colors duration-500 sm:px-10">
        <div className="topbar-brand text-2xl font-black tracking-[-0.06em] transition-colors duration-500">CourtPay</div>
        <nav className="hidden items-center gap-2 sm:flex">
          {/* backdrop-blur-md thay vì xl: backdrop-filter trên header FIXED phải
              re-blur mỗi frame suốt cả trang khi cuộn; pill nhỏ nên md (12px)
              nhìn không khác xl (24px) mà rẻ một nửa. */}
          {[["Nhóm", "landing-groups"], ["Chi phí", "landing-proof"], ["AI", "landing-ai"], ["FAQ", "landing-faq"]].map(([label, id]) => <a key={id} href={`#${id}`} onClick={(event) => { event.preventDefault(); navigateSection(id); }} className="topbar-pill rounded-lg px-4 py-2 text-sm font-bold transition-colors duration-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2">{label}</a>)}
        </nav>
        <div className="topbar-actions flex items-center gap-2">
          <div className="topbar-locale">
            <LocaleToggle />
          </div>
          {user ? (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" className="topbar-user h-10 rounded-lg px-2 transition-colors duration-500 sm:px-4">
                  <div className="topbar-user-icon flex h-7 w-7 items-center justify-center rounded-full transition-colors duration-500">
                    <UserIcon className="h-4 w-4" />
                  </div>
                  <span className="topbar-user-name hidden max-w-28 truncate text-sm font-black transition-colors duration-500 sm:inline">{user.name}</span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-64 rounded-[2rem] border border-[#CA2851]/15 bg-white/95 p-2 shadow-2xl backdrop-blur-xl">
                <DropdownMenuLabel className="px-4 py-2 text-[10px] font-black uppercase tracking-[0.2em] text-[#9B6B62]">{t("app.nav.account")}</DropdownMenuLabel>
                <DropdownMenuSeparator className="opacity-50" />
                <DropdownMenuItem asChild className="cursor-pointer rounded-2xl p-3">
                  <Link href="/profile" className="flex items-center gap-3"><UserIcon className="h-4 w-4" /><span className="font-bold">{t("app.nav.profile")}</span></Link>
                </DropdownMenuItem>
                <DropdownMenuItem onClick={onLogout} className="cursor-pointer rounded-2xl p-3 font-bold text-[#CA2851] focus:bg-[#FFE3B3]/50 focus:text-[#CA2851]"><LogOut className="mr-2 h-4 w-4" /><span>{t("app.nav.signOut")}</span></DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          ) : (
            <>
              <Link href="/login" className="topbar-link hidden text-sm font-bold transition-colors duration-500 sm:block">{t("landing.nav.signIn")}</Link>
              <Link href="/register" className="topbar-cta inline-flex h-10 items-center justify-center rounded-lg px-5 text-xs font-black transition-colors duration-500 sm:text-sm">{t("landing.nav.getStarted")}</Link>
            </>
          )}
        </div>
      </header>


      <main className="relative z-10">
        <section ref={heroRef} className="relative h-dvh min-h-dvh overflow-hidden bg-[#120817] shadow-[0_-40px_120px_rgba(42,18,24,0.16)]">
          <div className="hero-stage relative h-dvh min-h-dvh w-full overflow-hidden bg-[#120817] text-[#F7E6D4]">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_72%_34%,rgba(177,94,119,0.36),transparent_25%),radial-gradient(circle_at_18%_18%,rgba(255,213,194,0.16),transparent_24%),linear-gradient(90deg,rgba(38,13,28,0.1)_0%,rgba(38,13,28,0.2)_44%,#120817_76%)]" />
            <div className="absolute inset-0 opacity-[0.12] [background-image:linear-gradient(rgba(255,255,255,0.08)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,0.06)_1px,transparent_1px)] [background-size:72px_72px]" />
            <div className={`${playfair.className} pointer-events-none absolute -left-8 top-[5.8rem] z-[1] select-none text-[8rem] font-bold uppercase leading-none tracking-[-0.08em] text-[#F7E6D4]/[0.04] sm:text-[11rem] lg:text-[14.5rem]`} aria-hidden="true">CourtPay</div>
            <svg className="hero-orbit pointer-events-none absolute left-[4%] top-[15%] z-[2] hidden h-56 w-[31rem] text-[#F7E6D4]/28 md:block" viewBox="0 0 520 240" fill="none" aria-hidden="true">
              <path className="hero-orbit-line" d="M18 158C96 40 228 28 318 92C399 149 447 141 500 59" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeDasharray="9 15" />
              <path className="hero-orbit-line" d="M62 203C142 121 240 111 326 150C399 183 451 168 489 121" stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeDasharray="4 13" opacity="0.55" />
              <circle cx="118" cy="74" r="5" fill="currentColor" opacity="0.75" />
              <circle cx="316" cy="92" r="8" fill="currentColor" opacity="0.42" />
              <circle cx="455" cy="73" r="4" fill="currentColor" opacity="0.82" />
              <circle cx="210" cy="159" r="3.5" fill="currentColor" opacity="0.65" />
            </svg>
            <div className="hero-darken pointer-events-none absolute inset-0 z-30 bg-[#07030A] opacity-0" />

            <div className="hero-dashboard pointer-events-none absolute inset-y-0 left-[-3%] z-10 hidden w-[61vw] max-w-[1120px] overflow-visible md:block">
              <div className="hero-halftone-wrap absolute bottom-[-2%] left-[-1%] h-[76vh] max-h-[760px] min-h-[560px] w-auto">
                <Image src="/renaissance-women.png" alt="" width={1060} height={718} priority className="hero-base-img h-full w-auto object-contain drop-shadow-[0_42px_90px_rgba(0,0,0,0.56)]" />
                <canvas ref={halftoneCanvasRef} className="hero-halftone-layer" aria-hidden="true" />
                <HeroSpeechBubble className="left-[93.5%] top-[-8%] w-[232px]" />
              </div>
            </div>

            <div className="relative z-20 ml-auto flex h-dvh min-h-dvh w-full max-w-[48rem] flex-col justify-center px-6 pb-8 pt-28 sm:px-10 lg:mr-[3.5vw] lg:w-[44vw] lg:px-0 xl:mr-[3.2vw] xl:w-[42vw]">
              <h1 className={`${playfair.className} max-w-4xl text-[4.6rem] font-semibold leading-[0.93] tracking-[-0.045em] text-[#F7E6D4] drop-shadow-[0_20px_70px_rgba(0,0,0,0.38)] sm:text-[5.6rem] lg:text-[5.8rem] xl:text-[6.2rem] 2xl:text-[6.8rem] xl:text-right`}>
                <span className="hero-title-line block">Chốt sổ</span>
                <span className="hero-title-line block">trước khi</span>
                <span className="hero-title-line block italic text-[#F0CFC3]">tan cuộc.</span>
              </h1>

              <div className="hero-copy mt-9 max-w-lg border-t border-[#F7E6D4]/24 pt-7 text-left text-[#E8CFC5] xl:ml-auto xl:text-right">
                <p className="text-base font-semibold leading-8 sm:text-lg">CourtPay quét hóa đơn, chia đúng phần từng người và thu qua mã QR ngay tại chỗ. Buổi cầu lông, bữa lẩu hay chuyến đi chung — tan cuộc là hết công nợ, không ai phải nhắn &ldquo;mai chuyển nhé&rdquo;.</p>
                <Link href={user ? "/init" : "/register"} className="hero-cta mt-9 inline-flex h-16 w-full max-w-sm items-center justify-center gap-4 rounded-2xl border border-[#F7E6D4]/24 bg-[#F7E6D4] px-6 text-center text-sm font-black uppercase tracking-[0.02em] text-[#28132B] shadow-[0_16px_45px_rgba(0,0,0,0.2)] transition-transform hover:-translate-y-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#F7E6D4] xl:ml-auto">
                  <span>{t("landing.hero.ctaStart")}</span>
                  <ArrowRight className="h-5 w-5 shrink-0" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        <section id="landing-proof" ref={proofRef} className="proof-slide relative h-dvh min-h-dvh overflow-hidden shadow-[0_-40px_120px_rgba(42,18,24,0.14)]">
          <div className="relative flex h-dvh min-h-dvh w-full flex-col items-center justify-center overflow-hidden bg-transparent px-6 pb-8 pt-24 text-[#7D6661] sm:px-10 sm:pt-28 lg:px-16">
            <div className="absolute inset-0 bg-transparent" />
            <div className="proof-bg-wash absolute inset-0 opacity-0 mix-blend-multiply bg-[radial-gradient(circle_at_50%_46%,rgba(49,85,183,0.2),transparent_24%),radial-gradient(circle_at_40%_54%,rgba(202,40,81,0.2),transparent_30%),linear-gradient(135deg,rgba(255,227,179,0.32),rgba(247,216,202,0.28),rgba(255,177,115,0.26))]" />
            <ProofChapter />
          </div>
        </section>

        <div className="proof-scroll-spacer h-[300dvh]" aria-hidden="true" />

        {/* z-[1] keeps handoff BELOW the pinned proof section (zIndex 2, set in JS):
            while scrolling toward its pin point it slides up hidden underneath proof
            and is only revealed by proof's fade-to-white — with a higher z-index its
            white sheet visibly sweeps up over the end of proof's card sequence. */}
        <section ref={handoffRef} className="handoff-section relative z-[1] -mt-[100dvh] h-dvh min-h-dvh bg-[#F5F9FE]">
          <div className="relative h-dvh min-h-dvh w-full overflow-hidden bg-[#F5F9FE]">
            {/* Vệt màu = CỬA SỔ MASK: một màu xanh royal trầm phẳng duy nhất,
                overflow-hidden; TOÀN BỘ sân khấu chuyển tiền nằm BÊN TRONG dưới
                dạng lớp .handoff-transfer rộng đúng 100vw căn theo màn hình
                (column luôn ở tâm màn nên left-1/2 -translate-x-1/2 khớp tuyệt
                đối). Trong lúc rơi chỉ lộ texture nền; sân khấu hiện sau khi
                vệt đã bung hết chiều ngang. */}
            <div style={{ height: "100vh" }} className="handoff-column pointer-events-none absolute left-1/2 top-0 z-20 w-[17rem] -translate-x-1/2 overflow-hidden bg-[#2C4E9E] sm:w-[20rem]">
              <div className="handoff-transfer pointer-events-none absolute left-1/2 top-0 flex h-dvh w-screen -translate-x-1/2 items-center justify-center">
                {/* Nền chấm bi mờ — texture phẳng hiện đại, neo theo màn hình */}
                <div className="absolute inset-0 [background-image:radial-gradient(rgba(255,255,255,0.08)_1.5px,transparent_1.5px)] [background-size:26px_26px]" aria-hidden="true" />

                {/* Ánh sáng không gian & chiều sâu sân đấu */}
                <div className="handoff-ambient-light pointer-events-none absolute inset-0" aria-hidden="true" />

                {/* Đường nét kiến trúc sân cầu lông tinh tế */}
                <svg className="handoff-court-lines pointer-events-none absolute inset-0 h-full w-full opacity-35" viewBox="0 0 1200 800" preserveAspectRatio="none" fill="none" aria-hidden="true">
                  <rect x="140" y="70" width="920" height="660" stroke="rgba(255,255,255,0.18)" strokeWidth="1.5" strokeDasharray="5 7" />
                  <line x1="220" y1="70" x2="220" y2="730" stroke="rgba(255,255,255,0.12)" strokeWidth="1.2" />
                  <line x1="980" y1="70" x2="980" y2="730" stroke="rgba(255,255,255,0.12)" strokeWidth="1.2" />
                  <line x1="140" y1="400" x2="1060" y2="400" stroke="rgba(255,255,255,0.22)" strokeWidth="2" />
                  <line x1="460" y1="70" x2="460" y2="730" stroke="rgba(255,255,255,0.14)" strokeWidth="1.5" />
                  <line x1="740" y1="70" x2="740" y2="730" stroke="rgba(255,255,255,0.14)" strokeWidth="1.5" />
                </svg>

                {/* Floating tokens biểu tượng đồng tiền & dấu cộng công nghệ */}
                <div className="handoff-decor-floating pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
                  <div className="handoff-float-item absolute left-[8%] top-[16%] flex h-11 w-11 items-center justify-center rounded-full border border-white/35 bg-white/10 text-sm font-black text-white/70 backdrop-blur-xs shadow-sm">₫</div>
                  <div className="handoff-float-item absolute left-[44%] top-[12%] flex h-9 w-9 items-center justify-center rounded-full border border-white/25 bg-white/10 text-xs font-black text-white/60 backdrop-blur-xs shadow-sm">₫</div>
                  <div className="handoff-float-item absolute right-[6%] top-[20%] flex h-12 w-12 items-center justify-center rounded-full border border-white/35 bg-white/10 text-base font-black text-white/70 backdrop-blur-xs shadow-sm">₫</div>
                  <div className="handoff-float-item absolute left-[16%] bottom-[12%] flex h-9 w-9 items-center justify-center rounded-full border border-white/25 bg-white/10 text-xs font-black text-white/55 backdrop-blur-xs shadow-sm">₫</div>
                  <div className="handoff-float-item absolute right-[8%] bottom-[14%] flex h-10 w-10 items-center justify-center rounded-full border border-white/30 bg-white/10 text-sm font-black text-white/65 backdrop-blur-xs shadow-sm">₫</div>
                  <span className="absolute left-[34%] top-[68%] text-2xl font-black text-white/20">+</span>
                  <span className="absolute right-[22%] top-[34%] text-3xl font-black text-white/20">+</span>
                  <span className="absolute left-[62%] bottom-[20%] text-xl font-black text-white/20">+</span>
                </div>

                <div className="handoff-ripple handoff-ripple-outer absolute left-1/2 top-1/2 z-[2] rounded-full opacity-0" aria-hidden="true" />
                <div className="handoff-ripple handoff-ripple-inner absolute left-1/2 top-1/2 z-[3] rounded-full opacity-0" aria-hidden="true" />
                <div className="handoff-flash absolute inset-0 z-[4] bg-white opacity-0" aria-hidden="true" />
                <canvas ref={confettiCanvasRef} className="handoff-confetti-canvas pointer-events-none absolute inset-0 z-30 h-full w-full" aria-hidden="true" />
                {/* Sân khấu chuyển tiền: ban đầu ẩn (chỉ có background), chỉ xuất hiện khi vệt màu bung rộng (>= 0.48) */}
                <div className="handoff-stage pointer-events-none absolute inset-0 flex items-center justify-center opacity-0">
                  <div className="handoff-head absolute z-10 text-white">
                    <p className="handoff-intro">Một bill chung. Mỗi người một phần.</p>
                    <h2 className="handoff-title">Bạn ứng trước. <br />CourtPay lo<br className="handoff-desktop-break" /> phần còn lại.</h2>
                    <p className="handoff-description"><span className="handoff-copy-desktop">Từ tiền sân, ống cầu đến chai nước — chia đúng phần, gửi QR riêng và theo dõi ai đã trả. Không còn nhẩm tiền hay lục lại từng tin nhắn.</span><span className="handoff-copy-mobile">Chia bill, gửi QR riêng. Ai đã trả, thấy ngay.</span></p>
                    <div className="handoff-story">
                      <p><span>01</span>Host ghi bill, CourtPay chia tiền.</p>
                      <p><span>02</span>Mỗi người nhận QR đúng phần mình.</p>
                      <p><span>03</span>Tiền về, danh sách tự cập nhật.</p>
                    </div>
                    <p className="handoff-tagline">Cả hội vui hết mình. Chốt tiền nhẹ tênh.</p>
                  </div>

                  {/* Panel Chat chuyển tiền 3D */}
                  <div className="handoff-panel-position relative z-20 flex items-center justify-center">
                    {/* Vòng hào quang quanh điện thoại */}
                    <div className="handoff-orbit absolute left-1/2 top-1/2 h-[38rem] w-[38rem] -translate-x-1/2 -translate-y-1/2 rounded-full border border-dashed border-white/20 pointer-events-none" />
                    <div className="handoff-orbit2 absolute left-1/2 top-1/2 h-[26rem] w-[26rem] -translate-x-1/2 -translate-y-1/2 rounded-full border border-dashed border-white/15 pointer-events-none" />

                    <HandoffChatPanel />
                  </div>
                </div>
              </div>
            </div>
            <div className="handoff-orb-shadow pointer-events-none absolute left-1/2 top-8 z-30 h-[13rem] w-[10rem] rounded-full bg-[#061426]/40 blur-2xl sm:h-[16rem] sm:w-[12rem]" />
            {/* Trái cầu lông thay cho quả cầu tròn: cork chúc xuống (rotation 0
                của SVG) — tư thế rơi thật; flutter đung đưa qua wrapper riêng. */}
            <div className="handoff-orb pointer-events-none absolute left-1/2 top-0 z-50 w-[11rem] sm:w-[13rem]">
              <div className="handoff-orb-flutter">
                <Shuttlecock className="w-full drop-shadow-[0_26px_44px_rgba(6,20,38,0.38)]" />
              </div>
            </div>

          </div>
        </section>

        {/* ============ KHỐI SCROLL NGANG — SECTIONS 4-7 ============
            Sau khi animation section 3 kết thúc, phần còn lại của trang chuyển
            sang trượt NGANG (pattern horizontal fake-scroll của GSAP): section
            này bị pin, .h-track tween x sang trái, mỗi .h-panel là một slide
            100vw. Nội dung panel xuất hiện bằng entrance animation gắn
            containerAnimation. Ở <1024px (không có class .landing-horizontal)
            CSS mặc định xếp các panel dọc như section thường. */}
        <section ref={horizontalRef} className="horizontal-section relative z-10 overflow-hidden bg-[#F5F9FE] text-[#0E2238]">
          <div className="h-track relative">
            {/* Vệt trắng uốn lượn — 3 điều BẮT BUỘC giữ khi sửa:
                1) viewBox cao 643 (= 5000 / (5 panel × tỉ lệ 1400:900)): khớp
                   tỉ lệ render thật nên scale x/y ĐỒNG NHẤT — bản cũ cao 1000
                   bị nén dọc 0.9 / kéo ngang 1.4 làm nét dọc dày hơn nét
                   ngang 55% (vệt "không đều"). Không dùng vector-effect:
                   non-scaling-stroke vì Chrome sẽ tính dash theo px màn hình
                   trong khi getTotalLength() trả đơn vị viewBox (lệch pha vẽ).
                2) Mọi khớp nối C đều có control point THẲNG HÀNG qua anchor
                   (liên tục tiếp tuyến G1) — lệch là vệt gãy khúc, hết mượt.
                3) Path lách qua KHOẢNG TRỐNG từng panel: đáy panel 1→3, túi
                   trống trên-phải panel 2 (loop tròn ~x1720), loop nhỏ ở dải
                   trống đáy panel 4 (~x3410), rồi lượn tiếp DỌC ĐÁY panel 5
                   (khe giữa CTA và dòng copyright) thoát ra mép phải — không
                   bay lên vùng trên nữa. Chỉnh layout panel thì soát lại các
                   hành lang này.
                Z-INDEX: vệt z-5 + trái cầu z-6 nằm DƯỚI nội dung (z-10) nhưng
                TRÊN nền panel — chữ/card luôn đè lên vệt. */}
            <svg className="h-trail pointer-events-none absolute inset-0 z-[5] h-full w-full" viewBox="0 0 5000 643" preserveAspectRatio="none" fill="none" aria-hidden="true">
              {/* PERF: halo giả glow bằng 2 lớp stroke mờ chồng nhau thay vì
                  filter: blur(5px) — SVG filter buộc re-rasterize vùng path
                  7000px mỗi frame khi strokeDashoffset chạy theo scrub. */}
              <path
                className="h-trail-draw"
                d="M-60 534 C 240 552 520 531 820 516 C 970 508 978 450 990 300 C 1000 170 1110 76 1290 76 C 1410 76 1500 75 1620 82 C 1710 87 1785 80 1785 130 C 1785 178 1768 192 1715 192 C 1665 192 1650 175 1650 130 C 1650 88 1667 78 1712 78 C 1802 78 1937 151 1950 240 C 1962 319 2030 395 2060 480 C 2080 537 2202 538 2350 560 C 2597 597 2900 545 3150 545 C 3280 545 3460 556 3460 588 C 3460 616 3438 630 3410 630 C 3382 630 3360 616 3360 588 C 3360 562 3382 548 3410 548 C 3502 548 3570 545 3700 545 C 3900 545 4100 570 4300 560 C 4500 550 4700 525 4900 540 C 5000 548 5040 552 5075 555"
                stroke="rgba(62,109,156,0.13)"
                strokeWidth="16"
                strokeLinecap="round"
              />
              <path
                className="h-trail-draw"
                d="M-60 534 C 240 552 520 531 820 516 C 970 508 978 450 990 300 C 1000 170 1110 76 1290 76 C 1410 76 1500 75 1620 82 C 1710 87 1785 80 1785 130 C 1785 178 1768 192 1715 192 C 1665 192 1650 175 1650 130 C 1650 88 1667 78 1712 78 C 1802 78 1937 151 1950 240 C 1962 319 2030 395 2060 480 C 2080 537 2202 538 2350 560 C 2597 597 2900 545 3150 545 C 3280 545 3460 556 3460 588 C 3460 616 3438 630 3410 630 C 3382 630 3360 616 3360 588 C 3360 562 3382 548 3410 548 C 3502 548 3570 545 3700 545 C 3900 545 4100 570 4300 560 C 4500 550 4700 525 4900 540 C 5000 548 5040 552 5075 555"
                stroke="rgba(62,109,156,0.22)"
                strokeWidth="9"
                strokeLinecap="round"
              />
              <path
                className="h-trail-draw"
                d="M-60 534 C 240 552 520 531 820 516 C 970 508 978 450 990 300 C 1000 170 1110 76 1290 76 C 1410 76 1500 75 1620 82 C 1710 87 1785 80 1785 130 C 1785 178 1768 192 1715 192 C 1665 192 1650 175 1650 130 C 1650 88 1667 78 1712 78 C 1802 78 1937 151 1950 240 C 1962 319 2030 395 2060 480 C 2080 537 2202 538 2350 560 C 2597 597 2900 545 3150 545 C 3280 545 3460 556 3460 588 C 3460 616 3438 630 3410 630 C 3382 630 3360 616 3360 588 C 3360 562 3382 548 3410 548 C 3502 548 3570 545 3700 545 C 3900 545 4100 570 4300 560 C 4500 550 4700 525 4900 540 C 5000 548 5040 552 5075 555"
                stroke="#FFFFFF"
                strokeWidth="4.5"
                strokeLinecap="round"
              />
            </svg>
            <div className="h-shuttle pointer-events-none absolute left-0 top-0 z-[6]">
              <div className="h-shuttle-flutter">
                <Shuttlecock className="w-12 drop-shadow-[0_14px_26px_rgba(42,18,24,0.28)] xl:w-16" />
              </div>
            </div>

            <LandingChapters user={user} />
          </div>
        </section>
      </main>

      <style jsx global>{`
        .hero-cta { text-transform: none; font-size: 16px; }
        @media (min-width: 1024px) and (max-height: 800px) {
          .hero-stage h1 { font-size: clamp(66px, 7.3vw, 104px); }
          .hero-copy { margin-top: 20px; padding-top: 16px; }
          .hero-copy p { font-size: 15px; line-height: 1.7; }
          .hero-cta { margin-top: 20px; height: 56px; }
        }
        @media (max-width: 639px) {
          .hero-stage h1 { font-size: clamp(58px, 16vw, 80px); }
          .hero-copy { margin-top: 20px; padding-top: 18px; }
          .hero-copy p { font-size: 14px; line-height: 1.6; }
          .hero-cta { height: 54px; margin-top: 22px; }
        }
        @media (max-height: 620px) and (max-width: 1023px) {
          .hero-stage h1 { font-size: 52px; }
          .hero-copy p { font-size: 12px; line-height: 1.5; }
          .hero-copy { margin-top: 12px; padding-top: 12px; }
          .hero-cta { height: 48px; margin-top: 12px; }
        }
        .landing-header {
          --topbar-brand: #1F43A3;
          --topbar-text: rgba(42, 18, 24, 0.88);
          --topbar-surface: rgba(255, 247, 234, 0.72);
          --topbar-cta-bg: #2A1218;
          --topbar-cta-text: #FFFFFF;
          --topbar-ring: rgba(255, 255, 255, 0.78);
          transform: translate3d(0, 0, 0);
          will-change: transform;
          contain: layout paint;
        }

        .topbar-brand,
        .topbar-link,
        .topbar-user-name {
          color: var(--topbar-brand);
        }

        .topbar-pill,
        .topbar-locale > div,
        .topbar-actions [data-slot="button"] {
          border-color: var(--topbar-ring);
          background-color: var(--topbar-surface);
          color: var(--topbar-text);
        }

        .topbar-locale > div {
          height: 2.5rem;
          border-radius: 9999px;
          padding: 0.25rem;
          backdrop-filter: blur(10px);
        }

        .topbar-locale [data-slot="button"] {
          height: 2rem;
          border-radius: 9999px;
          background: transparent;
          color: var(--topbar-text);
        }

        .topbar-locale .bg-primary {
          background-color: rgba(255, 255, 255, 0.7);
          color: var(--topbar-text);
        }

        .topbar-cta,
        .topbar-user-icon {
          background-color: var(--topbar-cta-bg);
          color: var(--topbar-cta-text);
        }

        .hero-stage {
          --hero-blur: 0px;
          --hero-brightness: 1;
          --hero-contrast: 1;
          filter: blur(var(--hero-blur)) brightness(var(--hero-brightness)) contrast(var(--hero-contrast));
          transform-origin: center;
          will-change: filter, transform;
        }

        .hero-halftone-wrap {
          position: absolute;
          display: inline-block;
          width: fit-content;
          transform-origin: center;
          will-change: transform;
        }

        .hero-base-img {
          display: block;
          filter: contrast(1.18) saturate(0.92);
        }

        .hero-halftone-layer {
          position: absolute;
          inset: 0;
          height: 100%;
          width: 100%;
          mix-blend-mode: normal;
          opacity: 0.92;
          will-change: transform;
        }

        .proof-cutout-text {
          font-family: inherit;
          font-size: 6.35px;
          font-weight: 700;
          letter-spacing: 0.035em;
        }

        .proof-paper {
          pointer-events: none;
        }

        /* Chỉ animate transform + opacity (compositor xử lý, không layout):
           bản cũ animate "top" khiến trình duyệt phải re-layout LIÊN TỤC
           (animation infinite) kể cả khi card nằm ngoài màn hình. */
        @keyframes scan {
          0%, 100% { transform: translateY(0); opacity: 0.22; }
          50% { transform: translateY(16rem); opacity: 1; }
        }

        .handoff-stage { z-index: 5; }
        .handoff-ambient-light {
          background:
            radial-gradient(circle at 75% 54%, rgba(56, 189, 248, 0.22) 0%, rgba(37, 99, 235, 0.15) 38%, transparent 70%),
            radial-gradient(circle at 25% 45%, rgba(66, 126, 234, 0.3) 0%, transparent 60%),
            radial-gradient(ellipse at 50% 100%, rgba(10, 25, 47, 0.55) 0%, transparent 75%);
        }
        .handoff-float-item {
          will-change: transform;
        }
        .handoff-head { left: max(6vw, calc((100vw - 1280px) / 2)); top: 50%; width: 45%; max-width: 580px; transform: translateY(-43%); }
        .handoff-intro { font-size: 15px; font-weight: 700; color: #D7E5FF; }
        .handoff-title { margin-top: 18px; font-size: clamp(44px, 4.9vw, 76px); line-height: 1.05; font-weight: 900; letter-spacing: -0.045em; }
        .handoff-description { max-width: 440px; margin-top: 24px; font-size: 17px; line-height: 1.7; color: #E3ECFF; }
        .handoff-story { margin-top: 28px; display: grid; gap: 14px; font-size: 15px; font-weight: 600; }
        .handoff-story p { display: flex; align-items: center; gap: 12px; }
        .handoff-story span { display: inline-flex; align-items: center; justify-content: center; width: 28px; height: 28px; border: 1px solid #FFFFFF55; border-radius: 50%; font-size: 11px; }
        .handoff-tagline { margin-top: 26px; color: #FFDE59; font-size: 15px; font-weight: 700; }
        .handoff-copy-mobile { display: none; }
        .handoff-panel-position { position: absolute; left: 73%; top: 54%; transform: translate(-50%, -50%); }
        .handoff-ripple { width: 256px; height: 256px; pointer-events: none; will-change: transform, opacity; border-radius: 9999px; }
        .handoff-ripple-outer { background: radial-gradient(circle, transparent 28%, rgba(255, 255, 255, 0.78) 33%, rgba(255, 255, 255, 0.3) 38%, transparent 45%); }
        .handoff-ripple-inner { background: radial-gradient(circle, transparent 22%, rgba(255, 255, 255, 0.95) 27%, rgba(255, 255, 255, 0.4) 33%, transparent 40%); }
        @media (max-width: 1023px) {
          .handoff-decor-floating { display: none; }
          .handoff-head { left: 16px; right: 16px; top: 92px; width: auto; max-width: none; transform: none; text-align: center; }
          .handoff-intro { font-size: 12px; }
          .handoff-title { margin-top: 7px; font-size: 26px; line-height: 1.08; }
          .handoff-title br { display: none; }
          .handoff-title br::after { content: ' '; }
          .handoff-description { max-width: 520px; margin: 10px auto 0; font-size: 13px; line-height: 1.45; }
          .handoff-story, .handoff-tagline, .handoff-copy-desktop { display: none; }
          .handoff-copy-mobile { display: inline; }
          .handoff-panel-position { left: 50%; top: auto; bottom: 16px; transform: translateX(-50%); }
        }
        @media (max-height: 620px) and (max-width: 1023px) {
          .handoff-head { top: 94px; }
          .handoff-title { font-size: 25px; }
          .handoff-intro { display: none; }
          .handoff-description { display: none; }
          .handoff-panel-position { bottom: 12px; }
        }
        @media (max-height: 450px) {
          .handoff-head { display: none; }
          .handoff-panel-position { left: 50%; top: auto; bottom: 12px; transform: translateX(-50%); }
        }

        /* ===== Khối scroll ngang =====
           Mặc định (mobile / tablet / reduce-motion) các .h-panel xếp DỌC như
           section thường — nội dung luôn cuộn tới được kể cả khi JS ngang
           không chạy. Class .landing-horizontal do GSAP matchMedia gắn ở
           >=1024px mới bật layout dải ngang để tween x. */
        .h-panel {
          position: relative;
          overflow: hidden;
        }

        .h-trail,
        .h-shuttle {
          display: none;
        }

        .landing-horizontal .h-track {
          display: flex;
          width: max-content;
          height: 100dvh;
        }

        .landing-horizontal .h-panel {
          width: 100vw;
          height: 100dvh;
          flex: none;
        }

        /* min-h-dvh của wrapper nội dung dùng cho chế độ dọc; trong dải ngang
           panel đã cao đúng 100dvh nên ép wrapper co lại theo panel. */
        .landing-horizontal .h-panel > .relative {
          min-height: 100%;
          height: 100%;
        }

        .landing-horizontal .h-trail,
        .landing-horizontal .h-shuttle {
          display: block;
        }
      `}</style>
    </div>
  );
}
