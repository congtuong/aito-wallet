"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";
import Link from "next/link";
import { Open_Sans, Playfair_Display } from "next/font/google";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { Button } from "@/components/ui/button";
import {
  ArrowRight,
  FileScan,
  Gauge,
  LogOut,
  QrCode,
  ReceiptText,
  ShieldCheck,
  Smartphone,
  User as UserIcon,
  Zap,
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

interface LandingViewProps {
  user?: UserResponse | null;
  onLogout?: () => void;
}

const openSans = Open_Sans({ subsets: ["latin", "vietnamese"], weight: ["700"] });
const playfair = Playfair_Display({ subsets: ["latin", "vietnamese"], weight: ["600", "700"] });

const flowSteps = [
  { number: "01", icon: ReceiptText, title: "Ghi lại khoản chi", desc: "Chụp hóa đơn hoặc nhập tay trong vài giây, ngay lúc vừa trả tiền — chưa kịp quên là đã có trong sổ." },
  { number: "02", icon: Gauge, title: "Chia cho cả hội", desc: "CourtPay tự tính phần của từng người: chia đều, theo món hay theo tỉ lệ — đúng cách nhóm bạn vẫn quen." },
  { number: "03", icon: QrCode, title: "Thu về một chạm", desc: "Gửi mã QR đúng số tiền cho từng người, theo dõi ai đã trả và nhắc khéo ai còn thiếu." },
];

const featureCards = [
  { icon: Gauge, title: "Chia đúng phần từng người", desc: "Chia đều, chia theo món hay theo tỉ lệ. Ai vắng mặt hôm đó không phải gánh phần người khác." },
  { icon: QrCode, title: "Thu tiền qua mã QR", desc: "Mỗi người một mã QR đúng số tiền của mình. Quét là xong — tiền về ví nhóm ngay tại chỗ." },
  { icon: Smartphone, title: "Khách vãng lai không cần app", desc: "Bạn của bạn ghé chơi một hôm? Gửi link thanh toán riêng, không cần cài đặt hay đăng ký gì cả." },
  { icon: ShieldCheck, title: "Sổ quỹ minh bạch", desc: "Mọi khoản thu chi đều có dấu vết, ai trong nhóm cũng xem được. Không ai phải “tin nhau suông”." },
];

const caseExpenses = [
  { label: "Thuê sân", value: "1,200,000 ₫" },
  { label: "Cầu lông", value: "360,000 ₫" },
  { label: "Nước uống", value: "60,000 ₫" },
];

const playerChips = ["TN", "MH", "LA", "PQ", "HD", "VK", "AN", "BT"];

const handoffFeatures = [
  { icon: FileScan, label: "Quét hóa đơn" },
  { icon: Gauge, label: "Chia tự động" },
  { icon: QrCode, label: "Thu qua QR" },
  { icon: ShieldCheck, label: "Sổ minh bạch" },
  { icon: Zap, label: "Chốt công nợ" },
];

const transferCards = [
  { name: "Phát", amount: "+320.000đ", note: "Thanh toán xong", initials: "Momo", startX: -1500, startY: -260, clusterX: -174, clusterY: -126, rotate: -7, gradient: "from-[#E9FFF3] via-[#F8FFF9] to-[#9BE3C6]", accent: "bg-[#0FA866]", text: "text-[#08734E]", icon: "check" },
  { name: "Tường", amount: "+490.000đ", note: "Sân + cầu", initials: "Techcombank", startX: -260, startY: -1050, clusterX: 0, clusterY: -132, rotate: 4, gradient: "from-[#FFF8E8] via-[#FFF1D7] to-[#FFB65E]", accent: "bg-[#D9154F]", text: "text-[#B45A0D]", icon: "crown" },
  { name: "Đạt", amount: "+490.000đ", note: "Đã quét QR", initials: "Cake", startX: 1500, startY: -260, clusterX: 174, clusterY: -126, rotate: 7, gradient: "from-[#EDF4FF] via-[#F7FAFF] to-[#9CB8F5]", accent: "bg-[#245CC8]", text: "text-[#2559B3]", icon: "qr" },
  { name: "Quân", amount: "+320.000đ", note: "Khách vãng lai", initials: "MBbank", startX: -1260, startY: 900, clusterX: -88, clusterY: 130, rotate: -5, gradient: "from-[#FFF0F4] via-[#FFF7F5] to-[#FF9EB4]", accent: "bg-[#FF4D55]", text: "text-[#C93458]", icon: "heart" },
  { name: "Thư", amount: "+250.000đ", note: "Chuyển khoản", initials: "VPbank", startX: 1260, startY: 900, clusterX: 88, clusterY: 130, rotate: 5, gradient: "from-[#F5EDFF] via-[#FCF8FF] to-[#B996F0]", accent: "bg-[#7135C8]", text: "text-[#6430A8]", icon: "shield" },
];


const topbarThemes = [
  { trigger: ".hero-stage", brand: "#F7E6D4", text: "rgba(247, 230, 212, 0.9)", surface: "rgba(247, 230, 212, 0.12)", ctaBg: "rgba(247, 230, 212, 0.92)", ctaText: "#170817", ring: "rgba(247, 230, 212, 0.28)" },
  { trigger: ".proof-slide", brand: "#8E7A76", text: "rgba(42, 18, 24, 0.68)", surface: "rgba(255, 253, 248, 0.72)", ctaBg: "#160B10", ctaText: "#FFF7EA", ring: "rgba(202, 40, 81, 0.16)" },
  { trigger: ".handoff-section", brand: "#FFE3B3", text: "rgba(255, 227, 179, 0.8)", surface: "rgba(43, 16, 72, 0.7)", ctaBg: "#FFE3B3", ctaText: "#2B1048", ring: "rgba(255, 227, 179, 0.24)" },
  { trigger: ".features-section", brand: "#CA2851", text: "rgba(42, 18, 24, 0.74)", surface: "rgba(255, 255, 255, 0.72)", ctaBg: "#CA2851", ctaText: "#FFFFFF", ring: "rgba(202, 40, 81, 0.18)" },
  { trigger: ".flow-section", brand: "#2A1218", text: "rgba(42, 18, 24, 0.72)", surface: "rgba(255, 255, 255, 0.6)", ctaBg: "#CA2851", ctaText: "#FFFFFF", ring: "rgba(202, 40, 81, 0.16)" },
  { trigger: ".origin-section", brand: "#F7E6D4", text: "rgba(247, 230, 212, 0.85)", surface: "rgba(247, 230, 212, 0.12)", ctaBg: "#F7E6D4", ctaText: "#170817", ring: "rgba(247, 230, 212, 0.28)" },
  { trigger: ".final-section", brand: "#FFF7EA", text: "rgba(255, 247, 234, 0.82)", surface: "rgba(255, 255, 255, 0.14)", ctaBg: "#FFF7EA", ctaText: "#2A1218", ring: "rgba(255, 247, 234, 0.24)" },
];

/**
 * Quả cầu lông cách điệu — “chữ ký” của nhóm. Cork hướng xuống dưới ở trạng
 * thái gốc (rotation 0); khi bay, GSAP xoay để cork luôn dẫn hướng bay.
 * Màu lấy từ palette chung: lông kem giấy, băng dán đỏ #CA2851, đế cát.
 */
function Shuttlecock({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 100 130" className={className} fill="none" aria-hidden="true">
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
  const featuresRef = useRef<HTMLElement>(null);
  const flowRef = useRef<HTMLElement>(null);
  const originRef = useRef<HTMLElement>(null);
  const finalCtaRef = useRef<HTMLElement>(null);
  const halftoneCanvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger);

    if (!containerRef.current) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let removeHalftoneResizeListener: (() => void) | undefined;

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
          ease: "power2.out",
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
        gsap.set(".hero-title-line, .hero-copy, .hero-cta, .hero-dashboard, .hero-halftone-wrap, .handoff-column, .handoff-orb, .handoff-feature, .feature-card, .flow-card, .origin-reveal, .final-reveal", {
          opacity: 1,
          y: 0,
          x: 0,
          scale: 1,
          rotateX: 0,
          rotateY: 0,
          filter: "blur(0px)",
        });
        gsap.set(".handoff-column", { height: "100vh", width: "100%", borderRadius: "0px" });
        gsap.set(".handoff-orb-shadow", { opacity: 0 });
        // Cầu lông rơi là hiệu ứng thuần trang trí — tắt hẳn khi reduce motion.
        gsap.set(".shuttle-drop", { opacity: 0 });
        gsap.set(".case-court-line", { strokeDashoffset: 0 });
        return;
      }

      const renderHalftone = () => {
        const canvas = halftoneCanvasRef.current;
        if (!canvas) return;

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
      window.addEventListener("resize", renderHalftone);
      removeHalftoneResizeListener = () => window.removeEventListener("resize", renderHalftone);

      const heroTl = gsap.timeline({ defaults: { ease: "expo.out" } });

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
        .fromTo(".hero-orbit", { opacity: 0, x: -18, y: 12 }, { opacity: 1, x: 0, y: 0, duration: 0.9 }, "-=0.75")
        .fromTo(".hero-orbit-line", { strokeDashoffset: 260 }, { strokeDashoffset: 0, duration: 1.2, ease: "power2.out", stagger: 0.08 }, "-=0.7");

      gsap.to(".hero-halftone-layer", {
        x: 22,
        y: -18,
        backgroundPosition: "18px -26px",
        ease: "none",
        scrollTrigger: {
          trigger: heroRef.current,
          start: "top top",
          end: "+=340%",
          scrub: 0.35,
          invalidateOnRefresh: true,
        },
      });

      gsap.to(".hero-orbit", {
        x: 34,
        y: -22,
        ease: "none",
        scrollTrigger: {
          trigger: heroRef.current,
          start: "top top",
          end: "+=340%",
          scrub: 0.45,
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
                "--hero-blur": "18px",
                "--hero-brightness": 1,
                "--hero-contrast": 1.08,
                scale: 1.025,
                ease: "power2.in",
                scrollTrigger: {
                  trigger: nextSection,
                  start: "top bottom",
                  end: "top top",
                  scrub: 0.3,
                  invalidateOnRefresh: true,
                },
              }
            );
            return;
          }

          gsap.to(section, {
            opacity: 0.82,
            scale: 0.992,
            ease: "none",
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
          scrub: 0.25,
          invalidateOnRefresh: true,
        },
      });

      proofTl
        .fromTo(
          ".proof-cutout-text",
          { fill: "#111111" },
          { fill: "#050505", duration: 0.18, ease: "none" },
          0
        )
        .to(".proof-bg-wash", { opacity: 0, duration: 0.7, ease: "none" }, 0);

      gsap.set(".transfer-card-stage", { opacity: 1, scale: 1, y: 0, force3D: true, willChange: "transform, opacity" });
      gsap.set(".transfer-card", { opacity: 1, visibility: "visible", scale: 1, z: 0.01, force3D: true, willChange: "transform" });
      gsap.set(".hero-darken", { opacity: 0 });

      proofTl.to(".hero-darken", { opacity: 0.42, duration: 0.58, ease: "power1.inOut" }, 0.02);

      gsap.utils.toArray<HTMLElement>(".transfer-card").forEach((card) => {
        proofTl.fromTo(
          card,
          {
            x: Number(card.dataset.startX),
            y: Number(card.dataset.startY),
            rotation: 0,
            scale: 0.98,
            opacity: 1,
          },
          {
            keyframes: [
              {
                x: Number(card.dataset.clusterX),
                y: Number(card.dataset.clusterY),
                rotation: 0,
                scale: 1,
                duration: 0.3,
                ease: "none",
              },
              {
                x: 0,
                y: 0,
                rotation: 0,
                scale: 1,
                duration: 0.16,
                ease: "none",
              },
            ],
          },
          0.04
        );
      });

      proofTl
        .to(".transfer-card", { opacity: 0, duration: 0.16, ease: "power2.in" }, 0.54)
        .to(".transfer-card-stage", { opacity: 0, duration: 0.16, ease: "power2.in" }, 0.54)
        .to(".proof-cutout-text", { fill: "#ffffff", duration: 0.2, ease: "power2.in" }, 0.44)
        .to(".proof-bg-wash", { opacity: 0, duration: 0.18, ease: "none" }, 0.78)
        .to(".hero-darken", { opacity: 0, duration: 0.18, ease: "none" }, 0.8);

      // Fade-to-white timing over the proof pin (+=300%): hold through the card/text
      // sequence (0-240vh -> 0.8), then fade over the ENTIRE remaining pin — it
      // completes exactly at the pin end, which is also the handoff pin start, so
      // there is zero dead-white scroll between sections 2 and 3. Keep in sync with
      // the proof pin end above.
      if (proofRef.current) {
        gsap.to(proofRef.current, {
          keyframes: [
            { opacity: 1, duration: 0.8 },
            { opacity: 0, duration: 0.2, ease: "power1.in" },
          ],
          scrollTrigger: {
            trigger: proofRef.current,
            start: "top top",
            end: "+=300%",
            scrub: 0.3,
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
            { autoAlpha: 0, duration: 0.1, ease: "power1.in" },
            { autoAlpha: 0, duration: 0.34 },
          ],
          scrollTrigger: {
            trigger: proofRef.current,
            start: "top top",
            end: "+=300%",
            scrub: 0.3,
            invalidateOnRefresh: true,
          },
        });
      }

      const handoffLightTheme = topbarThemes[1];
      const handoffColorTheme = topbarThemes[2];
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
      // y:-20rem puts the ball's bottom edge exactly flush with the viewport top —
      // still invisible at rest, but it enters the frame the moment scrolling starts
      // (no dead scroll waiting for it to travel down from higher up).
      gsap.set(".handoff-orb", {
        autoAlpha: 1,
        xPercent: -50,
        y: "-20rem",
        scale: 0.96,
        filter: "hue-rotate(-42deg) saturate(1.35)",
      });
      gsap.set(".handoff-orb-shadow", { autoAlpha: 0, xPercent: -50, y: "-20rem" });
      gsap.set(".handoff-feature", { autoAlpha: 0, y: 18, filter: "blur(8px)" });

      const handoffTl = gsap.timeline({
        scrollTrigger: {
          trigger: handoffRef.current,
          start: "top top",
          end: "+=240%",
          scrub: 0.45,
          pin: true,
          anticipatePin: 1,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const zone = self.progress < 0.2 ? "light" : "color";
            if (zone !== handoffThemeZone) {
              handoffThemeZone = zone;
              setTopbarTheme(zone === "light" ? handoffLightTheme : handoffColorTheme);
            }
          },
        },
      });

      // "Push" choreography: ball and trail BOTH accelerate (power1.in) from a near
      // standstill. At the start the ball sits nested in the trail's rounded head;
      // because the ball's total travel (-20rem -> 108vh) is longer than the trail's
      // (0 -> 100vh) over a similar duration, it accelerates harder, overtakes the
      // tip mid-fall (reads as the ball punching/pushing out of the color), and
      // fully clears the bottom of the viewport (y 108vh > 100vh + its own height)
      // BEFORE the side-spread starts at 0.6. The blurred .handoff-orb-shadow rides
      // the exact same motion, slightly offset, as the ball's shadow cast on the
      // trail behind it.
      handoffTl
        .to(
          ".handoff-column",
          { height: "100vh", duration: 0.48, ease: "power1.in" },
          0.02
        )
        .to(
          ".handoff-orb",
          { xPercent: -50, y: "108vh", scale: 1, filter: "hue-rotate(0deg) saturate(1)", duration: 0.55, ease: "power1.in" },
          0.02
        )
        .to(
          ".handoff-orb-shadow",
          { autoAlpha: 0.55, duration: 0.12, ease: "none" },
          0.06
        )
        .to(
          ".handoff-orb-shadow",
          { y: "108vh", duration: 0.55, ease: "power1.in" },
          0.02
        )
        .fromTo(
          ".handoff-feature",
          { autoAlpha: 0, y: 18, filter: "blur(8px)" },
          { autoAlpha: 1, y: 0, filter: "blur(0px)", stagger: 0.035, duration: 0.3, ease: "none" },
          0.3
        )
        // The rounded tip flattens out as soon as the trail finishes reaching the
        // bottom (height tween ends at 0.5) — by the time the spread starts the
        // trail is a clean straight-edged column, no rounding left.
        .to(
          ".handoff-column",
          { borderBottomLeftRadius: "0rem", borderBottomRightRadius: "0rem", duration: 0.09, ease: "power1.out" },
          0.5
        )
        // Spread finale — the featured beat of this section: only AFTER the ball has
        // fully escaped past the bottom edge (~0.56) does the trail ITSELF stretch
        // out to both sides (width, so the gradient doesn't distort like scaleX).
        .to(
          ".handoff-column",
          { width: "100%", duration: 0.38, ease: "power2.inOut" },
          0.6
        );

      // ===== Quả cầu lông đồng hành (rơi xuyên trang sau section 3) =====
      // MỘT quả duy nhất, position:fixed, gắn scrub vào toàn bộ quãng cuộn từ
      // section 4 tới hết footer: tiến độ cuộn được ánh xạ thành hành trình rơi
      // từ mép trên xuống mép dưới viewport. Cork chĩa xuống (rotation 0 của
      // SVG) đúng tư thế khí động học của cầu lông khi rơi; thân lắc nhẹ qua
      // lại (sway) và .shuttle-drop-inner nghiêng NGƯỢC hướng dạt ngang để vệt
      // khí động học phía trên đổ chéo như bị gió kéo lại.
      if (featuresRef.current && finalCtaRef.current && document.querySelector(".shuttle-drop")) {
        gsap.set(".shuttle-drop", { autoAlpha: 0, y: "-45vh", x: "10vw" });
        // transformOrigin đặt gần đế cork để trail xoay quanh quả cầu, không
        // phải quanh tâm hình học của cả cụm (trail dài làm tâm lệch lên trên).
        gsap.set(".shuttle-drop-inner", { rotation: 0, transformOrigin: "50% 85%" });

        const dropTl = gsap.timeline({
          scrollTrigger: {
            trigger: featuresRef.current,
            start: "top 92%",
            endTrigger: finalCtaRef.current,
            end: "bottom bottom",
            scrub: 0.6,
            invalidateOnRefresh: true,
          },
        });

        dropTl
          .to(".shuttle-drop", { autoAlpha: 1, duration: 0.04, ease: "none" }, 0)
          // y tuyến tính theo scroll; -45vh để cả vệt trail (kéo dài phía trên)
          // cũng xuất phát ngoài màn hình, 112vh để thoát hẳn mép dưới ở footer.
          .fromTo(".shuttle-drop", { y: "-45vh" }, { y: "112vh", duration: 1, ease: "none" }, 0)
          // Lượn trong "làn" BÊN TRÁI màn hình (7-19vw), nhịp lắc không đều
          // nhau (duration lệch nhau từng đoạn) cho tự nhiên, tránh cảm giác
          // con lắc máy.
          .to(
            ".shuttle-drop",
            {
              keyframes: [
                { x: "17vw", duration: 0.16, ease: "sine.inOut" },
                { x: "7vw", duration: 0.2, ease: "sine.inOut" },
                { x: "19vw", duration: 0.17, ease: "sine.inOut" },
                { x: "9vw", duration: 0.23, ease: "sine.inOut" },
                { x: "15vw", duration: 0.24, ease: "sine.inOut" },
              ],
            },
            0
          )
          // Nghiêng theo đà dạt ngang (âm khi sang phải), biên độ nhỏ — phần
          // "sống động" chính nằm ở tween flutter theo thời gian bên dưới.
          .to(
            ".shuttle-drop-inner",
            {
              keyframes: [
                { rotation: -6, duration: 0.16, ease: "sine.inOut" },
                { rotation: 6, duration: 0.2, ease: "sine.inOut" },
                { rotation: -6, duration: 0.17, ease: "sine.inOut" },
                { rotation: 5, duration: 0.23, ease: "sine.inOut" },
                { rotation: -4, duration: 0.24, ease: "sine.inOut" },
              ],
            },
            0
          );

        // Chao lắc THEO THỜI GIAN (không gắn scroll) — đây là thứ khiến quả cầu
        // "sống": kể cả khi dừng cuộn nó vẫn đung đưa + dập dềnh nhẹ như đang
        // treo trong dòng khí. Tách ra wrapper .shuttle-drop-flutter riêng để
        // không giẫm lên rotation scroll-based của .shuttle-drop-inner.
        gsap.fromTo(
          ".shuttle-drop-flutter",
          { rotation: -4.5 },
          { rotation: 4.5, transformOrigin: "50% 80%", duration: 1.4, ease: "sine.inOut", yoyo: true, repeat: -1 }
        );
        gsap.fromTo(
          ".shuttle-drop-flutter",
          { y: -5 },
          { y: 5, duration: 1.05, ease: "sine.inOut", yoyo: true, repeat: -1 }
        );
      }

      const revealGroups = [
        { trigger: featuresRef.current, targets: ".feature-card" },
        { trigger: originRef.current, targets: ".origin-reveal" },
        { trigger: finalCtaRef.current, targets: ".final-reveal" },
      ];

      revealGroups.forEach(({ trigger, targets }) => {
        if (!trigger) return;
        gsap.fromTo(
          targets,
          { opacity: 0, y: 42, scale: 0.98, filter: "blur(10px)" },
          {
            opacity: 1,
            y: 0,
            scale: 1,
            // filter PHẢI có mặt ở trạng thái đích — thiếu nó GSAP giữ nguyên
            // blur(10px) của trạng thái xuất phát và card mờ vĩnh viễn.
            filter: "blur(0px)",
            duration: 0.75,
            stagger: 0.08,
            ease: "power3.out",
            scrollTrigger: {
              trigger,
              start: "top 72%",
            },
          }
        );
      });

      gsap.fromTo(
        ".flow-card",
        { opacity: 0, x: -28, scale: 0.98 },
        {
          opacity: 1,
          x: 0,
          scale: 1,
          duration: 0.65,
          stagger: 0.12,
          ease: "power3.out",
          scrollTrigger: {
            trigger: ".flow-section",
            start: "top 70%",
          },
        }
      );

      gsap.fromTo(
        ".case-court-line",
        { strokeDashoffset: 1100 },
        {
          strokeDashoffset: 0,
          duration: 1.2,
          ease: "power2.out",
          scrollTrigger: {
            trigger: originRef.current,
            start: "top 68%",
          },
        }
      );

      requestAnimationFrame(() => ScrollTrigger.refresh());

    }, containerRef);

    return () => {
      removeHalftoneResizeListener?.();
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
          {["Nhóm", "Chi phí", "AI", "FAQ"].map((item) => <span key={item} className="topbar-pill rounded-lg px-4 py-2 text-sm font-bold backdrop-blur-xl transition-colors duration-500">{item}</span>)}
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
              </div>
            </div>

            <div className="relative z-20 ml-auto flex h-dvh min-h-dvh w-full max-w-[58rem] flex-col justify-center px-6 pb-8 pt-28 sm:px-10 lg:mr-[3.6vw] lg:w-[51vw] lg:px-0 xl:mr-[3vw]">
              <p className="hero-copy mb-5 max-w-xl text-xs font-bold uppercase tracking-[0.36em] text-[#D6A5A3] xl:text-right">Ví chung của mọi hội nhóm</p>
              <h1 className={`${playfair.className} max-w-4xl text-[4.6rem] font-semibold leading-[0.9] tracking-[-0.045em] text-[#F7E6D4] drop-shadow-[0_20px_70px_rgba(0,0,0,0.38)] sm:text-[6.4rem] lg:text-[7.7rem] xl:text-[8.15rem] xl:text-right`}>
                <span className="hero-title-line block">Chốt sổ</span>
                <span className="hero-title-line block">trước khi</span>
                <span className="hero-title-line block italic text-[#F0CFC3]">tan cuộc.</span>
              </h1>

              <div className="hero-copy mt-9 max-w-lg border-t border-[#F7E6D4]/24 pt-7 text-left text-[#E8CFC5] xl:ml-auto xl:text-right">
                <p className="text-base font-semibold leading-8 sm:text-lg">CourtPay quét hóa đơn, chia đúng phần từng người và thu qua mã QR ngay tại chỗ. Buổi cầu lông, bữa lẩu hay chuyến đi chung — tan cuộc là hết công nợ, không ai phải nhắn &ldquo;mai chuyển nhé&rdquo;.</p>
                <Link href={user ? "/init" : "/register"} className="hero-cta mt-9 inline-flex h-16 w-full max-w-sm items-center justify-center gap-4 rounded-2xl border border-[#F7E6D4]/24 bg-gradient-to-r from-[#6C2C58] via-[#B35A78] to-[#F0CFC3] px-6 text-center text-sm font-black uppercase tracking-[0.1em] text-white shadow-[0_28px_80px_rgba(179,90,120,0.24)] xl:ml-auto">
                  <span>{t("landing.hero.ctaStart")}</span>
                  <ArrowRight className="h-5 w-5 shrink-0" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        <section ref={proofRef} className="proof-slide relative h-dvh min-h-dvh overflow-hidden shadow-[0_-40px_120px_rgba(42,18,24,0.14)]">
          <div className="relative flex h-dvh min-h-dvh w-full flex-col items-center justify-center overflow-hidden bg-transparent px-6 pb-8 pt-24 text-[#7D6661] sm:px-10 sm:pt-28 lg:px-16">
            <div className="absolute inset-0 bg-transparent" />
            <div className="proof-bg-wash absolute inset-0 opacity-0 mix-blend-multiply bg-[radial-gradient(circle_at_50%_46%,rgba(49,85,183,0.2),transparent_24%),radial-gradient(circle_at_40%_54%,rgba(202,40,81,0.2),transparent_30%),linear-gradient(135deg,rgba(255,227,179,0.32),rgba(247,216,202,0.28),rgba(255,177,115,0.26))]" />
            <div className="transfer-card-stage pointer-events-none absolute inset-0 z-30 hidden xl:block">
              {transferCards.map((card) => (
                <div
                  key={card.name}
                  data-start-x={card.startX}
                  data-start-y={card.startY}
                  data-cluster-x={card.clusterX}
                  data-cluster-y={card.clusterY}
                  data-rotate={card.rotate}
                  className={`transfer-card absolute left-1/2 top-1/2 aspect-[4/5] w-[17rem] -translate-x-1/2 -translate-y-1/2 overflow-hidden rounded-[10px] border border-white/80 bg-gradient-to-br ${card.gradient} p-6 text-left 2xl:w-[18.5rem]`}
                >
                  <div className="absolute right-5 top-5 opacity-70">
                    <QrCode className={`h-8 w-8 ${card.text}`} />
                  </div>
                  <div className={`absolute -bottom-10 -left-8 h-32 w-40 rounded-[55%] ${card.accent} opacity-16`} />
                  <div className={`absolute -bottom-7 right-[-18%] h-28 w-40 rounded-[55%] ${card.accent} opacity-14`} />
                  <div className={`absolute right-7 top-24 text-3xl ${card.text} opacity-18`}>{card.icon === "heart" ? "♥" : card.icon === "crown" ? "♛" : "✦"}</div>

                  <div className="relative flex h-full flex-col">
                    <div className={`inline-flex min-h-12 w-fit max-w-full items-center justify-center rounded-[10px] ${card.accent} px-4 py-3 text-sm font-black uppercase tracking-[-0.02em] text-white 2xl:px-5`}>{card.initials}</div>
                    <div className="mt-6">
                      <p className="text-2xl font-black tracking-[-0.04em] text-[#3F2A2A]">{card.name}</p>
                      <p className={`mt-2 text-lg font-black ${card.text}`}>{card.note}</p>
                    </div>
                    <div className="mt-10 rounded-[1.7rem] bg-[#FFFDF5]/90 px-6 py-5">
                      <p className="text-[0.72rem] font-black uppercase tracking-[0.24em] text-[#7C635F]/78">Tiền về ví nhóm</p>
                      <p className="mt-3 text-3xl font-black tracking-[-0.04em] text-[#CA2851]">{card.amount}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Mobile fallback: the SVG cutout below uses preserveAspectRatio="slice",
                which on tall/narrow screens scales by HEIGHT and crops most of the
                text width away — unreadable. Under sm we show plain text on the same
                paper color instead (the section-level fade still applies to both). */}
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-[#FFFAF0] px-7 text-center sm:hidden">
              <p className={`${openSans.className} text-[1.35rem] font-bold leading-9 text-[#2A1218]`}>
                Hết cảnh nhắn nhóm đòi tiền từng người. Mỗi khoản chi chung đều minh bạch — tiền về đủ trước khi cả hội giải tán.
              </p>
            </div>
            <svg className={`proof-copy pointer-events-none absolute inset-0 z-20 hidden h-full w-full sm:block ${openSans.className}`} viewBox="0 0 200 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
              <defs>
                <mask id="proofTextCutout" maskUnits="userSpaceOnUse" x="0" y="0" width="200" height="100">
                  <rect width="200" height="100" fill="white" />
                  <text className="proof-cutout-text" x="100" y="59" textAnchor="middle" dominantBaseline="middle" fill="black">
                    <tspan x="100" dy="-14">Hết cảnh nhắn nhóm đòi tiền từng người.</tspan>
                    <tspan x="100" dy="9">Mỗi khoản chi chung đều minh bạch —</tspan>
                    <tspan x="100" dy="9">tiền về đủ trước khi cả hội giải tán.</tspan>
                  </text>
                </mask>
              </defs>
              <rect className="proof-paper" width="200" height="100" fill="#FFFAF0" mask="url(#proofTextCutout)" />
            </svg>
          </div>
        </section>

        <div className="proof-scroll-spacer h-[300dvh]" aria-hidden="true" />

        {/* z-[1] keeps handoff BELOW the pinned proof section (zIndex 2, set in JS):
            while scrolling toward its pin point it slides up hidden underneath proof
            and is only revealed by proof's fade-to-white — with a higher z-index its
            white sheet visibly sweeps up over the end of proof's card sequence. */}
        <section ref={handoffRef} className="handoff-section relative z-[1] -mt-[100dvh] h-dvh min-h-dvh bg-[#FFFDF8]">
          <div className="relative h-dvh min-h-dvh w-full overflow-hidden bg-[#FFFDF8]">
            <div style={{ height: "100vh" }} className="handoff-column pointer-events-none absolute left-1/2 top-0 z-20 w-[17rem] -translate-x-1/2 overflow-hidden bg-[linear-gradient(180deg,#7478B9_0%,#B477A0_54%,#F6D69A_100%)] sm:w-[20rem]">
              <div className="absolute -bottom-14 left-[-18%] h-40 w-40 rounded-full bg-[#F6D69A]/56 blur-xl" />
              <div className="absolute -bottom-20 right-[-24%] h-52 w-52 rounded-full bg-[#D18AA0]/42 blur-2xl" />
              <div className="absolute bottom-[-4.8rem] left-1/2 h-52 w-72 -translate-x-1/2 rounded-[50%] bg-[#F6D69A]/48 blur-xl" />
            </div>
            <div className="handoff-feature-list absolute left-1/2 top-[29%] z-40 w-[17rem] -translate-x-1/2 space-y-4 px-6 text-white sm:w-[20rem]">
              {handoffFeatures.map(({ icon: Icon, label }) => (
                <div key={label} className="handoff-feature flex items-center gap-4 text-2xl font-semibold tracking-[-0.04em] sm:text-3xl">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] bg-white/92 text-[#8E7A76]">
                    <Icon className="h-4 w-4" />
                  </span>
                  <span>{label}</span>
                </div>
              ))}
            </div>
            <div className="handoff-orb-shadow pointer-events-none absolute left-1/2 top-8 z-30 h-[15rem] w-[15rem] rounded-full bg-[#2B1048]/40 blur-2xl sm:h-[19rem] sm:w-[19rem]" />
            <div className="handoff-orb pointer-events-none absolute left-1/2 top-0 z-50 h-[16rem] w-[16rem] rounded-full bg-[radial-gradient(circle_at_30%_28%,#FFF8D6_0%,#FFE39A_34%,#FFC15A_68%,#F0A040_100%)] shadow-[inset_-22px_-26px_42px_rgba(222,132,35,0.2),inset_18px_16px_32px_rgba(255,255,255,0.36)] sm:h-[20rem] sm:w-[20rem]" />
          </div>
        </section>

        {/* ============ SECTION 4 — TÍNH NĂNG (bento trên nền giấy) ============
            Dải gradient trên cùng nối tiếp màu cát #F6D69A ở đáy section 3 để
            đường ghép giữa hai section liền mạch, không lộ vạch cắt. */}
        <section ref={featuresRef} className="features-section relative z-10 overflow-hidden bg-[#FFFDF8]">
          <div className="pointer-events-none absolute inset-x-0 top-0 h-48 bg-[linear-gradient(180deg,#F6D69A_0%,rgba(246,214,154,0)_100%)]" aria-hidden="true" />
          <div className="relative z-10 mx-auto max-w-[1200px] px-6 pb-24 pt-32 sm:px-10 lg:pb-32 lg:pt-40">
            <p className="feature-card text-xs font-black uppercase tracking-[0.36em] text-[#CA2851]">Một ví chung, mọi cuộc vui</p>
            <h2 className={`${playfair.className} feature-card mt-5 max-w-3xl text-5xl font-semibold leading-[1.04] tracking-[-0.03em] sm:text-6xl lg:text-7xl`}>
              Đi ăn, đi chơi, đi đánh cầu — <span className="italic text-[#B477A0]">một ví là đủ.</span>
            </h2>
            <p className="feature-card mt-6 max-w-2xl text-lg font-semibold leading-8 text-[#7D6661]">
              Sinh ra từ những buổi cầu lông, CourtPay giờ gánh mọi khoản chi chung: bữa lẩu cuối tuần, chuyến đi xa hay tiền trọ mỗi tháng.
            </p>

            <div className="mt-14 grid gap-4 md:grid-cols-6">
              <div className="feature-card relative overflow-hidden rounded-[1.6rem] border border-[#2A1218]/10 bg-white p-8 md:col-span-4 lg:p-10">
                <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-center">
                  <div>
                    <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-[#FFE3B3] text-[#CA2851]"><FileScan className="h-5 w-5" /></span>
                    <h3 className="mt-6 text-2xl font-black tracking-[-0.03em] sm:text-3xl">AI đọc hóa đơn thay bạn</h3>
                    <p className="mt-3 text-base font-semibold leading-7 text-[#7D6661]">Chụp một tấm bill nhàu nát, AI bóc từng dòng — món gì, bao nhiêu, của ai — rồi điền sẵn vào sổ. Không còn ngồi gõ tay từng con số.</p>
                  </div>
                  <div className="relative overflow-hidden rounded-2xl border border-[#2A1218]/10 bg-[#FFFAF0] p-5">
                    <div className="absolute left-[-8%] right-[-8%] top-8 h-[3px] animate-[scan_3.6s_infinite] bg-[#FF6766] shadow-[0_0_24px_6px_rgba(255,103,102,0.35)]" />
                    <p className="border-b border-[#2A1218]/10 pb-3 text-center text-sm font-black">Hóa đơn tối Thứ 7</p>
                    <div className="mt-3 space-y-2 text-sm font-bold text-[#5B4540]">
                      {[["Thuê sân 2 giờ", "1.200.000 ₫"], ["Ống cầu lông", "360.000 ₫"], ["Nước + khăn lạnh", "60.000 ₫"]].map(([label, value]) => (
                        <div key={label} className="flex justify-between rounded-xl bg-white px-4 py-2.5"><span>{label}</span><span>{value}</span></div>
                      ))}
                    </div>
                    <div className="mt-3 flex justify-between border-t border-[#2A1218]/10 pt-3 text-base font-black"><span>Tổng cộng</span><span className="text-[#CA2851]">1.620.000 ₫</span></div>
                  </div>
                </div>
              </div>

              {featureCards.map(({ icon: Icon, title, desc }) => (
                <div key={title} className="feature-card rounded-[1.6rem] border border-[#2A1218]/10 bg-white p-8 md:col-span-2">
                  <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-[#FFE3B3] text-[#CA2851]"><Icon className="h-5 w-5" /></span>
                  <h3 className="mt-6 text-2xl font-black tracking-[-0.03em]">{title}</h3>
                  <p className="mt-3 text-base font-semibold leading-7 text-[#7D6661]">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ============ SECTION 5 — BA BƯỚC (dải cát) ============ */}
        <section ref={flowRef} className="flow-section relative z-10 overflow-hidden bg-[#FFF3DC]">
          <div className="relative z-10 mx-auto max-w-[1200px] px-6 py-24 sm:px-10 lg:py-32">
            <div className="flex flex-wrap items-end justify-between gap-6">
              <h2 className={`${playfair.className} text-5xl font-semibold leading-[1.04] tracking-[-0.03em] sm:text-6xl`}>
                Ba bước, <span className="italic text-[#CA2851]">sạch công nợ.</span>
              </h2>
              <p className="max-w-sm text-base font-semibold leading-7 text-[#8A6F55]">Từ lúc trả tiền đến lúc thu đủ — tất cả gói gọn trong lúc cả hội còn đang dọn đồ.</p>
            </div>
            <div className="mt-14 grid gap-10 md:grid-cols-3">
              {flowSteps.map(({ number, icon: Icon, title, desc }) => (
                <div key={number} className="flow-card border-t-2 border-[#2A1218]/15 pt-7">
                  <div className="flex items-center justify-between">
                    <span className={`${playfair.className} text-6xl italic leading-none text-[#CA2851]`}>{number}</span>
                    <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-white text-[#CA2851] shadow-[0_10px_30px_rgba(202,40,81,0.14)]"><Icon className="h-5 w-5" /></span>
                  </div>
                  <h3 className="mt-6 text-2xl font-black tracking-[-0.03em]">{title}</h3>
                  <p className="mt-3 text-base font-semibold leading-7 text-[#8A6F55]">{desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ============ SECTION 6 — CHUYỆN XUẤT PHÁT (mận tối, chất cầu lông) ============
            Đây là chỗ duy nhất giữ trọn "chất cầu lông" của nhóm sau khi copy toàn
            trang đã tổng quát hóa: câu chuyện ra đời + sân cầu vẽ nét + đội hình. */}
        <section ref={originRef} className="origin-section relative z-10 overflow-hidden bg-[#120817] text-[#F7E6D4]">
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_78%_18%,rgba(177,94,119,0.3),transparent_30%),radial-gradient(circle_at_10%_82%,rgba(116,120,185,0.22),transparent_34%)]" aria-hidden="true" />
          <div className="relative z-10 mx-auto grid max-w-[1200px] gap-14 px-6 py-24 sm:px-10 lg:grid-cols-2 lg:items-center lg:py-32">
            <div>
              <p className="origin-reveal text-xs font-black uppercase tracking-[0.36em] text-[#D6A5A3]">Chuyện bắt đầu từ một hội cầu lông</p>
              <h2 className={`${playfair.className} origin-reveal mt-5 text-5xl font-semibold leading-[1.05] tracking-[-0.03em] sm:text-6xl`}>
                Sinh ra ở sân cầu, <span className="italic text-[#F0CFC3]">lớn lên cùng mọi hội nhóm.</span>
              </h2>
              <p className="origin-reveal mt-6 max-w-xl text-lg font-semibold leading-8 text-[#E8CFC5]/85">
                CourtPay ra đời vì một hội cầu Thứ 7 quá mệt với việc chia tiền sân, tiền cầu, tiền nước sau mỗi buổi chơi. Hóa ra cách chốt sổ ấy hợp với mọi cuộc vui có hóa đơn — từ bàn lẩu tới căn trọ chung.
              </p>
              <div className="origin-reveal mt-9 grid gap-3 sm:grid-cols-3">
                {caseExpenses.map((expense) => (
                  <div key={expense.label} className="rounded-2xl border border-[#F7E6D4]/16 bg-[#F7E6D4]/[0.06] p-4">
                    <p className="text-[0.68rem] font-black uppercase tracking-[0.18em] text-[#D6A5A3]">{expense.label}</p>
                    <p className="mt-2 text-lg font-black text-[#FFE3B3]">{expense.value}</p>
                  </div>
                ))}
              </div>
            </div>
            <div className="origin-reveal relative">
              <svg viewBox="0 0 620 420" className="h-auto w-full" aria-hidden="true">
                <rect x="50" y="34" width="520" height="352" rx="24" fill="rgba(247,230,212,0.05)" stroke="rgba(247,230,212,0.22)" strokeWidth="2" />
                <path className="case-court-line" d="M310 34V386 M50 210H570 M124 84H496 M124 336H496 M124 84V336 M496 84V336" stroke="rgba(255,227,179,0.65)" strokeWidth="2.5" strokeDasharray="1100" strokeDashoffset="1100" strokeLinecap="round" />
              </svg>
              <div className="absolute inset-0 p-10 sm:p-14">
                <div className="grid h-full grid-cols-4 content-around justify-items-center gap-4">
                  {playerChips.map((chip) => (
                    <div key={chip} className="flex h-11 w-11 items-center justify-center rounded-full border border-[#F7E6D4]/20 bg-[#F7E6D4]/10 text-xs font-black text-[#F7E6D4] backdrop-blur-sm sm:h-12 sm:w-12 sm:text-sm">{chip}</div>
                  ))}
                </div>
                <div className="absolute bottom-6 right-6 rounded-2xl bg-[#FFE3B3] px-4 py-3 text-sm font-black text-[#2A1218] shadow-[0_18px_50px_rgba(0,0,0,0.35)] sm:bottom-10 sm:right-10">Buổi Thứ 7 đã chốt sổ</div>
              </div>
            </div>
          </div>
        </section>

        {/* ============ SECTION 7 — CTA CUỐI + FOOTER ============
            Gradient hoàng hôn: mận tối -> tím than -> tím violet -> hồng orchid
            -> hồng đào -> kem. Các nấc chuyển gần nhau hơn để không lộ khoảng
            "xám bẩn" giữa tối và tím như bản trước. */}
        <footer ref={finalCtaRef} className="final-section relative z-10 overflow-hidden bg-[linear-gradient(180deg,#160A1E_0%,#2E1650_24%,#55307F_44%,#8E4E8B_62%,#C86B7B_78%,#F2B189_90%,#FFE9C4_100%)] text-[#FFF7EA]">
          <div className="relative z-10 mx-auto flex min-h-[92vh] max-w-[1000px] flex-col items-center justify-center px-6 py-28 text-center sm:px-10">
            <p className="final-reveal text-xs font-black uppercase tracking-[0.36em] text-[#FFE3B3]">CourtPay — ví chung của cả hội</p>
            <h2 className={`${playfair.className} final-reveal mt-6 text-5xl font-semibold leading-[1.06] tracking-[-0.03em] sm:text-7xl`}>
              Cuộc vui nào rồi cũng tàn.<br />
              <span className="italic">Công nợ thì đừng để tồn.</span>
            </h2>
            <p className="final-reveal mt-7 max-w-xl text-lg font-semibold leading-8 text-[#FFF7EA]/85">Tạo ví nhóm miễn phí trong một phút. Buổi sau gặp lại, chỉ còn chuyện vui để nhắc.</p>
            <Link href={user ? "/init" : "/register"} className="final-reveal mt-10 inline-flex h-16 items-center justify-center gap-3 rounded-2xl bg-[#FFF7EA] px-10 text-sm font-black uppercase tracking-[0.1em] text-[#2A1218] shadow-[0_28px_80px_rgba(18,8,23,0.35)]">
              <span>Tạo ví nhóm miễn phí</span>
              <ArrowRight className="h-5 w-5" />
            </Link>
          </div>
          <p className="relative z-10 pb-10 text-center text-xs font-black uppercase tracking-[0.24em] text-[#3A2418]/75">© 2026 CourtPay — Chia đúng, thu đủ, chơi vui.</p>
        </footer>

        {/* Quả cầu lông "đồng hành": rơi xuyên suốt mọi section sau section 3,
            lượn trong làn bên trái màn hình. position:fixed, GSAP điều khiển
            x/y qua scrub (dropTl) + flutter theo thời gian.
            Vệt khí động học: các sợi gió RẤT mảnh và nhạt, tự lướt ngược lên
            bằng CSS animation (windGlide) như không khí đang trượt qua thân
            cầu — không phải khối trail tĩnh. Palette tím->cát của section 3
            để đọc được trên cả nền giấy sáng lẫn nền mận tối. */}
        <div className="shuttle-drop pointer-events-none fixed left-0 top-0 z-[60] opacity-0" aria-hidden="true">
          <div className="shuttle-drop-inner relative">
            {/* côn khí rất mờ giữ chiều sâu phía sau các sợi gió */}
            <div className="absolute bottom-[70%] left-1/2 h-[15vh] w-6 -translate-x-1/2 rounded-full bg-[linear-gradient(180deg,rgba(116,120,185,0)_0%,rgba(180,119,160,0.12)_70%,rgba(246,214,154,0.2)_100%)] blur-md sm:w-8" />
            {/* sợi gió: mỗi sợi một nhịp (duration/delay lệch nhau) để không đồng pha */}
            <div className="wind-line absolute bottom-[80%] left-[16%] h-[8vh] w-[1.5px] rounded-full bg-[linear-gradient(180deg,rgba(180,119,160,0)_0%,rgba(180,119,160,0.42)_100%)]" style={{ animationDuration: "1.5s", animationDelay: "0s" }} />
            <div className="wind-line absolute bottom-[86%] left-[38%] h-[11vh] w-[1.5px] rounded-full bg-[linear-gradient(180deg,rgba(116,120,185,0)_0%,rgba(116,120,185,0.38)_100%)]" style={{ animationDuration: "2.1s", animationDelay: "0.4s" }} />
            <div className="wind-line absolute bottom-[76%] left-[56%] h-[7vh] w-[1.5px] rounded-full bg-[linear-gradient(180deg,rgba(246,214,154,0)_0%,rgba(246,214,154,0.55)_100%)]" style={{ animationDuration: "1.3s", animationDelay: "0.8s" }} />
            <div className="wind-line absolute bottom-[84%] left-[74%] h-[10vh] w-[1.5px] rounded-full bg-[linear-gradient(180deg,rgba(116,120,185,0)_0%,rgba(116,120,185,0.34)_100%)]" style={{ animationDuration: "1.9s", animationDelay: "0.2s" }} />
            <div className="wind-line absolute bottom-[78%] left-[88%] h-[6vh] w-[1.5px] rounded-full bg-[linear-gradient(180deg,rgba(180,119,160,0)_0%,rgba(180,119,160,0.3)_100%)]" style={{ animationDuration: "1.7s", animationDelay: "1.1s" }} />
            <div className="shuttle-drop-flutter relative">
              <Shuttlecock className="relative w-11 drop-shadow-[0_16px_28px_rgba(42,18,24,0.24)] sm:w-16" />
            </div>
          </div>
        </div>
      </main>

      <style jsx global>{`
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
          backdrop-filter: blur(18px);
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

        .transfer-card-stage,
        .transfer-card,
        .proof-copy {
          will-change: transform, opacity;
          transform: translateZ(0);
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

        @keyframes scan {
          0%, 100% { top: 8%; opacity: 0.22; }
          50% { top: 82%; opacity: 1; }
        }

        /* Sợi gió lướt ngược lên (quả cầu rơi xuống -> không khí trượt lên):
           mỗi sợi mọc dài ra từ phía quả cầu, trôi lên rồi tan. duration/delay
           đặt inline từng sợi để các sợi lệch pha nhau. */
        .wind-line {
          animation-name: windGlide;
          animation-timing-function: linear;
          animation-iteration-count: infinite;
          transform-origin: bottom center;
          opacity: 0;
        }

        @keyframes windGlide {
          0% { transform: translateY(40%) scaleY(0.35); opacity: 0; }
          22% { opacity: 0.75; }
          100% { transform: translateY(-130%) scaleY(1); opacity: 0; }
        }

        @media (prefers-reduced-motion: reduce) {
          .wind-line { animation: none; }
        }
      `}</style>
    </div>
  );
}



