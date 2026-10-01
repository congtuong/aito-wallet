"use client";

import { useEffect, useRef } from "react";
import Image from "next/image";
import Link from "next/link";
import { Open_Sans, Playfair_Display } from "next/font/google";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { MotionPathPlugin } from "gsap/MotionPathPlugin";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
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
  Wallet,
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


const transferCards = [
  { name: "Phát", amount: "+320.000đ", note: "Thanh toán xong", initials: "Momo", startX: -1500, startY: -260, clusterX: -174, clusterY: -126, rotate: -7, gradient: "from-[#E9FFF3] via-[#F8FFF9] to-[#9BE3C6]", accent: "bg-[#0FA866]", text: "text-[#08734E]", icon: "check" },
  { name: "Tường", amount: "+490.000đ", note: "Sân + cầu", initials: "Techcombank", startX: -260, startY: -1050, clusterX: 0, clusterY: -132, rotate: 4, gradient: "from-[#FFF8E8] via-[#FFF1D7] to-[#FFB65E]", accent: "bg-[#D9154F]", text: "text-[#B45A0D]", icon: "crown" },
  { name: "Đạt", amount: "+490.000đ", note: "Đã quét QR", initials: "Cake", startX: 1500, startY: -260, clusterX: 174, clusterY: -126, rotate: 7, gradient: "from-[#EDF4FF] via-[#F7FAFF] to-[#9CB8F5]", accent: "bg-[#245CC8]", text: "text-[#2559B3]", icon: "qr" },
  { name: "Quân", amount: "+320.000đ", note: "Khách vãng lai", initials: "MBbank", startX: -1260, startY: 900, clusterX: -88, clusterY: 130, rotate: -5, gradient: "from-[#FFF0F4] via-[#FFF7F5] to-[#FF9EB4]", accent: "bg-[#FF4D55]", text: "text-[#C93458]", icon: "heart" },
  { name: "Thư", amount: "+250.000đ", note: "Chuyển khoản", initials: "VPbank", startX: 1260, startY: 900, clusterX: 88, clusterY: 130, rotate: 5, gradient: "from-[#F5EDFF] via-[#FCF8FF] to-[#B996F0]", accent: "bg-[#7135C8]", text: "text-[#6430A8]", icon: "shield" },
];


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
const dawnTheme = { trigger: "", brand: "#F2F8FD", text: "rgba(242, 248, 253, 0.82)", surface: "rgba(255, 255, 255, 0.14)", ctaBg: "#F2F8FD", ctaText: "#0A1A2E", ring: "rgba(242, 248, 253, 0.24)" };
const horizontalThemes = [iceTheme, iceTheme, paleTheme, navyTheme, dawnTheme];

// Theme topbar cho phần vệt xanh phủ màn của section 3 — trắng trên xanh
// phẳng, khớp ngôn ngữ minh họa của beat chuyển tiền (thay cho theme vàng/navy
// cũ vốn lạc tông trên nền xanh dương).
const handoffBlueTheme = { trigger: "", brand: "#FFFFFF", text: "rgba(255, 255, 255, 0.85)", surface: "rgba(255, 255, 255, 0.16)", ctaBg: "#FFFFFF", ctaText: "#2C4E9E", ring: "rgba(255, 255, 255, 0.35)" };

// Các khoản tiền bay vào khối vuông ở beat chuyển tiền (khớp hóa đơn demo:
// sân + cầu + nước = 1.620.000 ₫). Đường bay là ĐƯỜNG THẲNG trùng khít với
// .handoff-line cùng index: line vẽ trong viewBox 100x100 kéo giãn full màn
// (1 đơn vị = 1vw/1vh) nên điểm xuất phát (fromX vw, fromY vh tính từ tâm)
// nằm đúng trên line — chip tween x/y tuyến tính là chạy dọc line, không cần
// MotionPath (từng gây kẹt chip khi scrub nhảy/cuộn ngược vì init dở dang).
const transferChips = [
  { tag: "SÂN", amount: "1.200.000 ₫", fromX: -56, fromY: -20 },
  { tag: "CẦU", amount: "360.000 ₫", fromX: 56, fromY: -26 },
  { tag: "NƯỚC", amount: "60.000 ₫", fromX: -56, fromY: 22 },
];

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

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    let lenis: Lenis | undefined;
    const tick = (time: number) => lenis?.raf(time * 1000);
    const syncPreference = () => {
      gsap.ticker.remove(tick);
      lenis?.destroy();
      lenis = undefined;
      if (preference.matches) return;
      lenis = new Lenis({
        lerp: 0.085,
        smoothWheel: true,
        syncTouch: false,
        anchors: true,
        stopInertiaOnNavigate: true,
        prevent: (node) => node.closest('[role="dialog"], [role="menu"]') !== null,
      });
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
    };
  }, []);

  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger, MotionPathPlugin);

    if (!containerRef.current) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let removeHalftoneResizeListener: (() => void) | undefined;
    let horizontalMM: ReturnType<typeof gsap.matchMedia> | undefined;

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
        // Khối ngang: không thêm class .landing-horizontal nên CSS mặc định
        // giữ các panel xếp DỌC như section thường — nội dung vẫn cuộn tới
        // được, chỉ mất hiệu ứng. Trail + cầu lông ẩn sẵn theo CSS.
        gsap.set(".hero-title-line, .hero-copy, .hero-cta, .hero-dashboard, .hero-halftone-wrap, .handoff-column, .handoff-orb, .h-reveal", {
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
        // Reduce-motion: hiển thị thẳng trạng thái KẾT của beat chuyển tiền
        // (khối vuông đã lật sang mặt success, check vẽ sẵn); chips + đường
        // đứt nét ẩn theo class opacity-0 mặc định trong JSX.
        gsap.set(".handoff-cube-inner", { rotationY: 180 });
        gsap.set(".handoff-check", { strokeDashoffset: 0 });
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

      // Chỉ tween transform (composite-only). backgroundPosition từng nằm ở đây
      // là thừa: canvas không có background — nhưng vẫn ép recalc style mỗi frame.
      gsap.to(".hero-halftone-layer", {
        x: 22,
        y: -18,
        ease: "none",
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
        ease: "none",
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
                ease: "power2.in",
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
          scrub: true,
          invalidateOnRefresh: true,
        },
      });

      // LƯU Ý PERF: .proof-bg-wash luôn ở opacity 0 (các tween cũ chỉ tween
      // 0 -> 0, vô nghĩa) — đã bỏ tween để khỏi giữ một layer mix-blend-multiply
      // toàn màn hình sống suốt proof pin.
      proofTl.fromTo(
        ".proof-cutout-text",
        { fill: "#111111" },
        { fill: "#ffffff", duration: 0.32, ease: "power1.inOut" },
        0.04
      );

      gsap.set(".transfer-card-stage", { opacity: 1, scale: 1, y: 0, force3D: true, willChange: "transform, opacity" });
      gsap.set(".transfer-card", { opacity: 1, visibility: "visible", scale: 1, z: 0.01, force3D: true, willChange: "transform" });
      gsap.set(".hero-darken", { opacity: 0 });

      proofTl.to(".hero-darken", { opacity: 0.42, duration: 0.58, ease: "power1.inOut" }, 0.02);

      gsap.utils.toArray<HTMLElement>(".transfer-card").forEach((card, index) => {
        const startX = Number(card.dataset.startX);
        const startY = Number(card.dataset.startY);
        // Elliptical spiral: orbit clockwise while the radius contracts into the wallet.
        // Sampled points let MotionPath interpolate smoothly in either scroll direction.
        const spiralPath = () => {
          const radiusX = window.innerWidth * 0.72;
          const radiusY = window.innerHeight * 0.85;
          const x = startX * window.innerWidth / 1920;
          const y = startY * window.innerHeight / 900;
          const angle = Math.atan2(y / radiusY, x / radiusX);
          const radius = Math.hypot(x / radiusX, y / radiusY);
          return Array.from({ length: 73 }, (_, step) => {
            const progress = step / 72;
            const turn = angle + progress * Math.PI * 3;
            const remaining = radius * Math.pow(1 - progress, 1.25);
            return { x: Math.cos(turn) * radiusX * remaining, y: Math.sin(turn) * radiusY * remaining };
          });
        };
        const entrance = 0.04 + index * 0.018;
        proofTl.fromTo(
          card,
          {
            x: () => spiralPath()[0].x,
            y: () => spiralPath()[0].y,
            rotation: 0,
            scale: 0.98,
            opacity: 1,
          },
          {
            motionPath: () => MotionPathPlugin.rawPathToString(MotionPathPlugin.arrayToRawPath(spiralPath(), { curviness: 1 })),
            rotation: 0,
            duration: 0.6,
            ease: "power1.out",
          },
          entrance
        )
          .to(card, { scale: 0.06, duration: 0.18, ease: "power2.in" }, entrance + 0.42)
          .to(card, { opacity: 0, duration: 0.12, ease: "power1.in" }, entrance + 0.48);
      });

      proofTl
        .to(".transfer-card-stage", { opacity: 0, duration: 0.08, ease: "none" }, 0.74)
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
            { autoAlpha: 0, duration: 0.1, ease: "power1.in" },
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
      // Cảnh chuyển tiền: chip/shockwave/orbit căn tâm bằng xPercent/yPercent
      // của GSAP (không dùng -translate Tailwind vì gsap đè transform khi
      // tween). LƯU Ý: .handoff-transfer KHÔNG bị ẩn — sân khấu nằm bên trong
      // mask của vệt, hiện dần theo vệt rơi/bung.
      gsap.set(".handoff-chip", { xPercent: -50, yPercent: -50 });
      gsap.set(".handoff-shockwave", { xPercent: -50, yPercent: -50, autoAlpha: 0 });
      gsap.set(".handoff-orbit, .handoff-orbit2", { xPercent: -50, yPercent: -50 });

      // Pin 400% (thay vì 240% cũ): +160vh chứa beat "chuyển tiền" cuối —
      // các beat cũ được nén về 0-0.56 nhưng độ dài cuộn TUYỆT ĐỐI gần như
      // giữ nguyên (0.56 × 400% ≈ hệ số cũ × 240%).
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
            // 0.45 (KHÔNG sớm hơn): trước đó vệt chỉ là cột hẹp giữa màn,
            // hai bên topbar vẫn nằm trên nền TRẮNG — bật theme màu sớm làm
            // logo/Sign In kem trắng-trên-trắng không đọc được.
            const zone = self.progress < 0.45 ? "light" : "color";
            if (zone !== handoffThemeZone) {
              handoffThemeZone = zone;
              setTopbarTheme(zone === "light" ? handoffLightTheme : handoffColorTheme);
            }
          },
        },
      });

      // "Push" choreography: ball and trail BOTH accelerate (power1.in) from a near
      // standstill. At the start the ball sits nested in the trail's rounded head;
      // because the ball's total travel (-18rem -> 108vh) is longer than the trail's
      // (0 -> 100vh) over a similar duration, it accelerates harder, overtakes the
      // tip mid-fall (reads as the ball punching/pushing out of the color), and
      // fully clears the bottom of the viewport BEFORE the side-spread at 0.35.
      handoffTl
        .to(".handoff-column", { height: "100vh", duration: 0.28, ease: "power1.in" }, 0.01)
        .to(".handoff-orb", { xPercent: -50, y: "108vh", scale: 1, duration: 0.32, ease: "power1.in" }, 0.01)
        .to(".handoff-orb-shadow", { autoAlpha: 0.55, duration: 0.07, ease: "none" }, 0.035)
        .to(".handoff-orb-shadow", { y: "108vh", duration: 0.32, ease: "power1.in" }, 0.01)
        // Đầu bo tròn duỗi thẳng ngay khi vệt chạm đáy (height xong ở 0.29).
        .to(".handoff-column", { borderBottomLeftRadius: "0rem", borderBottomRightRadius: "0rem", duration: 0.05, ease: "power1.out" }, 0.29)
        // Bung ra hai bên nhanh gọn — cùng một màu xanh phẳng, không đổi màu.
        // (Bung sớm + beat chuyển tiền vào ngay sau: không còn khoảng cuộn
        // "màn xanh trống rỗng" như bản trước.)
        .to(".handoff-column", { width: "100%", duration: 0.16, ease: "power2.inOut" }, 0.32);

      // ===== Beat CHUYỂN TIỀN (0.5 -> 1.0) =====
      // Minh họa phẳng trên nền xanh: sân khấu vào đủ một lượt (orbit đứt nét
      // + coin trang trí + 3 đường thẳng đứt + khối glass), rồi 3 chip tiền
      // trượt DỌC đường của mình vào khối (đường thẳng nên tween x/y tuyến
      // tính là trùng khít line — ổn định cả khi cuộn ngược), số tiền đếm
      // tăng + progress đầy dần; đủ 1.620.000 ₫ thì khối lật 3D sang mặt
      // success với flash trắng + vòng sóng. Toàn beat chỉ xanh + trắng.
      const amountValue = { v: 0 };
      const amountEl = handoffRef.current?.querySelector(".handoff-amount") ?? null;

      // Sân khấu KHÔNG cần beat "vào sân khấu" nữa — mọi thứ đã nằm trong
      // mask của vệt từ đầu, vệt rơi/bung tới đâu thì lộ tới đó.
      handoffTl
        .to(amountValue, {
          v: 1620000,
          duration: 0.28,
          ease: "none",
          onUpdate: () => {
            if (amountEl) amountEl.textContent = `${Math.round(amountValue.v).toLocaleString("vi-VN")} ₫`;
          },
        }, 0.58)
        .fromTo(".handoff-progress", { scaleX: 0 }, { scaleX: 1, duration: 0.28, ease: "none" }, 0.58);

      gsap.utils.toArray<HTMLElement>(".handoff-chip").forEach((chip, index) => {
        const config = transferChips[index] ?? transferChips[0];
        const startAt = 0.56 + index * 0.1;
        handoffTl
          // Hiện nhanh ở đầu đường rồi trượt thẳng vào tâm (trùng line).
          .fromTo(chip, { autoAlpha: 0, scale: 0.9 }, { autoAlpha: 1, scale: 1, duration: 0.02, ease: "none" }, startAt)
          .fromTo(chip, { x: `${config.fromX}vw`, y: `${config.fromY}vh` }, { x: 0, y: 0, duration: 0.09, ease: "power1.inOut" }, startAt)
          // "Hút" vào khối: thu nhỏ + tan ngay tại tâm.
          .to(chip, { scale: 0.2, autoAlpha: 0, duration: 0.02, ease: "power2.in" }, startAt + 0.09)
          // Khối vuông nảy nhẹ mỗi lần nuốt một khoản.
          .fromTo(".handoff-cube", { scale: 1 }, { scale: 1.04, duration: 0.015, yoyo: true, repeat: 1, ease: "power1.inOut" }, startAt + 0.092);
      });

      handoffTl
        // Đường đứt nét + node thành viên mờ đi trước khi khối lật (đã gom đủ
        // tiền — orbit + coin giữ lại).
        .to(".handoff-lines, .handoff-nodes", { autoAlpha: 0, duration: 0.03, ease: "none" }, 0.88)
        .to(".handoff-cube-inner", { rotationY: 180, duration: 0.07, ease: "power2.inOut" }, 0.9)
        .to(".handoff-flash", { keyframes: [{ opacity: 0.35, duration: 0.02 }, { opacity: 0, duration: 0.06 }], ease: "none" }, 0.915)
        // immediateRender:false — fromTo mặc định render trạng thái from
        // (autoAlpha 0.9) NGAY khi dựng timeline, làm vòng sóng hiện mờ mờ
        // từ trước cả khi flip.
        .fromTo(".handoff-shockwave", { scale: 0.5, autoAlpha: 0.9 }, { scale: 2.8, autoAlpha: 0, duration: 0.08, ease: "power1.out", immediateRender: false }, 0.915)
        .to(".handoff-check", { strokeDashoffset: 0, duration: 0.05, ease: "power1.out" }, 0.95);

      // Decor sống theo thời gian thực (không gắn scroll), chỉ chạy khi
      // section 3 trên màn hình: orbit đứt nét xoay chậm, coin dập dềnh.
      gsap.to(".handoff-orbit", {
        rotation: 360,
        duration: 46,
        ease: "none",
        repeat: -1,
        scrollTrigger: { trigger: handoffRef.current, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
      });
      // Orbit trong xoay NGƯỢC chiều, chậm hơn — hai vành lệch nhịp cho chiều sâu.
      gsap.to(".handoff-orbit2", {
        rotation: -360,
        duration: 64,
        ease: "none",
        repeat: -1,
        scrollTrigger: { trigger: handoffRef.current, start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
      });
      gsap.to(".handoff-coin", {
        y: 9,
        duration: 1.9,
        ease: "sine.inOut",
        yoyo: true,
        repeat: -1,
        stagger: 0.4,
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
          ease: "sine.inOut",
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
          trailTween = gsap.to(trailPaths, { strokeDashoffset: 0, ease: "none", duration: 1, paused: true });
          // autoRotate -90: cork của SVG chĩa xuống ở trạng thái gốc, trừ 90°
          // để cork luôn dẫn đầu theo tiếp tuyến đường bay (bay sang phải).
          shuttleTween = gsap.to(".h-shuttle", {
            motionPath: { path: trailPath, align: trailPath, alignOrigin: [0.5, 0.42], autoRotate: -90 },
            ease: "none",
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
          ease: "none",
          onUpdate: () => {
            if (!sync.tween) return;
            // progress() của chính tween x = giá trị ĐÃ qua scrub smoothing.
            const p = sync.tween.progress();
            trailTween?.progress(p);
            shuttleTween?.progress(p);
          },
          scrollTrigger: {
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
              ease: "power3.out",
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
            ease: "power2.out",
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
              ease: "sine.inOut",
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
        gsap.utils.toArray<HTMLElement>(".h-panel").forEach((panel) => {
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
              ease: "power3.out",
              scrollTrigger: { trigger: panel, start: "top 75%" },
            }
          );
        });

        gsap.fromTo(
          ".case-court-line",
          { strokeDashoffset: 1100 },
          { strokeDashoffset: 0, duration: 1.2, ease: "power2.out", scrollTrigger: { trigger: ".origin-panel", start: "top 68%" } }
        );
      });

      requestAnimationFrame(() => ScrollTrigger.refresh());

    }, containerRef);

    return () => {
      removeHalftoneResizeListener?.();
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
          {["Nhóm", "Chi phí", "AI", "FAQ"].map((item) => <span key={item} className="topbar-pill rounded-lg px-4 py-2 text-sm font-bold backdrop-blur-md transition-colors duration-500">{item}</span>)}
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
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-[#F7FAFD] px-7 text-center sm:hidden">
              {/* Copy S2 kể phần ĐẦU câu chuyện (ứng trước -> ghi & chia -> minh
                  bạch); màn "tiền về + chốt sổ" nhường trọn cho animation chuyển
                  tiền của section 3 — hai section không trùng nội dung. */}
              <p className={`${openSans.className} text-[1.35rem] font-bold leading-9 text-[#10233B]`}>
                Một người ứng trước, cả hội cùng chia. CourtPay ghi từng khoản, chia đúng phần — minh bạch đến từng chai nước.
              </p>
            </div>
            <svg className={`proof-copy pointer-events-none absolute inset-0 z-20 hidden h-full w-full sm:block ${openSans.className}`} viewBox="0 0 200 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
              <defs>
                <mask id="proofTextCutout" maskUnits="userSpaceOnUse" x="0" y="0" width="200" height="100">
                  <rect width="200" height="100" fill="white" />
                  <text className="proof-cutout-text" x="100" y="59" textAnchor="middle" dominantBaseline="middle" fill="black">
                    <tspan x="100" dy="-14">Một người ứng trước, cả hội cùng chia.</tspan>
                    <tspan x="100" dy="9">CourtPay ghi từng khoản, chia đúng phần —</tspan>
                    <tspan x="100" dy="9">minh bạch đến từng chai nước.</tspan>
                  </text>
                </mask>
              </defs>
              <rect className="proof-paper" width="200" height="100" fill="#F7FAFD" mask="url(#proofTextCutout)" />
            </svg>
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
                đối) — ngay khi vệt rơi xuống đã thấy mọi thứ qua dải hẹp, vệt
                bung ra tới đâu lộ sân khấu tới đó. */}
            <div style={{ height: "100vh" }} className="handoff-column pointer-events-none absolute left-1/2 top-0 z-20 w-[17rem] -translate-x-1/2 overflow-hidden bg-[#2C4E9E] sm:w-[20rem]">
              <div className="handoff-transfer pointer-events-none absolute left-1/2 top-0 flex h-dvh w-screen -translate-x-1/2 items-center justify-center">
                {/* Nền chấm bi mờ — texture phẳng hiện đại, neo theo màn hình */}
                <div className="absolute inset-0 [background-image:radial-gradient(rgba(255,255,255,0.08)_1.5px,transparent_1.5px)] [background-size:26px_26px]" aria-hidden="true" />
                {/* Decor minh họa phẳng: orbit kép ngược chiều + coin nổi + dấu cộng */}
                <div className="handoff-decor absolute inset-0">
                  <div className="handoff-orbit absolute left-1/2 top-1/2 h-[30rem] w-[30rem] rounded-full border-2 border-dashed border-white/20 sm:h-[34rem] sm:w-[34rem]" />
                  <div className="handoff-orbit2 absolute left-1/2 top-1/2 h-[21rem] w-[21rem] rounded-full border border-dashed border-white/15 sm:h-[24rem] sm:w-[24rem]" />
                  <div className="handoff-coin absolute left-[16%] top-[24%] flex h-11 w-11 items-center justify-center rounded-full border-2 border-white/40 text-sm font-black text-white/65">₫</div>
                  <div className="handoff-coin absolute right-[15%] top-[20%] flex h-9 w-9 items-center justify-center rounded-full border-2 border-white/30 text-xs font-black text-white/55">₫</div>
                  <div className="handoff-coin absolute left-[13%] bottom-[22%] flex h-8 w-8 items-center justify-center rounded-full border-2 border-white/25 text-xs font-black text-white/50">₫</div>
                  <div className="handoff-coin absolute right-[18%] bottom-[26%] flex h-12 w-12 items-center justify-center rounded-full border-2 border-white/35 text-base font-black text-white/60">₫</div>
                  <span className="absolute left-[27%] top-[64%] text-2xl font-black text-white/25">+</span>
                  <span className="absolute right-[28%] top-[34%] text-3xl font-black text-white/20">+</span>
                  <span className="absolute left-[70%] top-[72%] text-xl font-black text-white/25">+</span>
                </div>
                {/* Mạng đường thẳng đứt nét hội tụ về khối — 3 đường CHÍNH (có
                    chip bay + node thành viên ở gốc) + 4 đường phụ mảnh mờ.
                    non-scaling-stroke giữ nét + nhịp dash đồng nhất; không có
                    draw-sync getTotalLength nên dùng được ở đây. */}
                <svg className="handoff-lines absolute inset-0 h-full w-full" viewBox="0 0 100 100" preserveAspectRatio="none" fill="none" aria-hidden="true">
                  <path className="handoff-line" d="M -6 30 L 50 50" stroke="rgba(255,255,255,0.7)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
                  <path className="handoff-line" d="M 106 24 L 50 50" stroke="rgba(255,255,255,0.7)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
                  <path className="handoff-line" d="M -6 72 L 50 50" stroke="rgba(255,255,255,0.7)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
                  <path className="handoff-line" d="M 22 -6 L 50 50" stroke="rgba(255,255,255,0.32)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
                  <path className="handoff-line" d="M -6 50 L 50 50" stroke="rgba(255,255,255,0.28)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
                  <path className="handoff-line" d="M 106 62 L 50 50" stroke="rgba(255,255,255,0.32)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
                  <path className="handoff-line" d="M 80 106 L 50 50" stroke="rgba(255,255,255,0.28)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
                </svg>
                {/* Node thành viên ở gốc 3 đường chính (tọa độ nội suy nằm ĐÚNG
                    trên line). Dùng -translate được vì gsap không tween transform
                    của node. */}
                <div className="handoff-nodes absolute inset-0">
                  <div className="absolute left-[8%] top-[35%] flex h-12 w-12 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white/50 bg-white/10 text-sm font-black text-white backdrop-blur-sm">TN</div>
                  <div className="absolute right-[8%] top-[30%] flex h-12 w-12 -translate-y-1/2 translate-x-1/2 items-center justify-center rounded-full border-2 border-white/50 bg-white/10 text-sm font-black text-white backdrop-blur-sm">MH</div>
                  <div className="absolute left-[8%] top-[66%] flex h-12 w-12 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-white/50 bg-white/10 text-sm font-black text-white backdrop-blur-sm">LA</div>
                </div>
                {/* Tiêu đề beat — sans đậm pha serif nghiêng cho chất editorial */}
                <div className="handoff-head absolute inset-x-0 top-[9%] z-10 px-6 text-center">
                  <p className="text-[0.68rem] font-black uppercase tracking-[0.34em] text-white/60">Bước cuối của mỗi cuộc vui</p>
                  <p className="mt-2 text-3xl font-black tracking-[-0.02em] text-white sm:text-4xl">
                    Gom tiền cả hội <span className={`${playfair.className} font-semibold italic text-white/90`}>về một ví.</span>
                  </p>
                </div>
                <div className="handoff-flash absolute inset-0 bg-white opacity-0" />
                <div className="handoff-shockwave absolute left-1/2 top-1/2 h-80 w-80 rounded-full border-2 border-white/70 opacity-0" />
                {transferChips.map((chip) => (
                  <div key={chip.tag} className="handoff-chip absolute left-1/2 top-1/2 z-50 flex items-center gap-2 rounded-full border border-white/55 bg-white/10 py-2 pl-2 pr-4 text-sm font-black text-white opacity-0 backdrop-blur-md">
                    <span className="rounded-full bg-white/25 px-2 py-0.5 text-[0.6rem] font-black tracking-[0.08em] text-white">{chip.tag}</span>
                    <span>{chip.amount}</span>
                  </div>
                ))}
                {/* Khối glass TRONG SUỐT: chỉ viền + backdrop-blur, fill ~0 */}
                <div className="handoff-cube relative h-64 w-64 [perspective:1200px] sm:h-72 sm:w-72">
                  <div className="handoff-cube-inner relative h-full w-full [transform-style:preserve-3d]">
                    {/* Mặt trước (glass): đang nhận tiền */}
                    <div className="absolute inset-0 flex flex-col justify-between rounded-3xl border-2 border-white/55 bg-white/[0.06] p-7 backdrop-blur-xl [backface-visibility:hidden]">
                      <div>
                        <div className="flex items-start justify-between">
                          <div>
                            <p className="text-[0.65rem] font-black uppercase tracking-[0.22em] text-white/70">Đang chuyển về</p>
                            <p className="mt-1.5 text-xl font-black tracking-[-0.02em] text-white">Ví nhóm CourtPay</p>
                          </div>
                          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/45 bg-white/10 text-white"><Wallet className="h-5 w-5" /></span>
                        </div>
                        {/* Cụm avatar nhóm — chi tiết fintech hiện đại */}
                        <div className="mt-3 flex items-center">
                          {["TN", "MH", "LA"].map((initials, index) => (
                            <span key={initials} className={`flex h-7 w-7 items-center justify-center rounded-full border border-white/50 bg-white/15 text-[0.55rem] font-black text-white ${index > 0 ? "-ml-2" : ""}`}>{initials}</span>
                          ))}
                          <span className="-ml-2 flex h-7 w-7 items-center justify-center rounded-full border border-white/50 bg-white/25 text-[0.55rem] font-black text-white">+5</span>
                        </div>
                      </div>
                      <div>
                        <p className="handoff-amount text-4xl font-black tracking-[-0.03em] text-white">0 ₫</p>
                        <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/20">
                          <div className="handoff-progress h-full w-full origin-left scale-x-0 rounded-full bg-white" />
                        </div>
                        <p className="mt-2.5 text-[0.72rem] font-bold text-white/70">3 khoản · sân, cầu, nước</p>
                      </div>
                    </div>
                    {/* Mặt sau (glass, lộ ra khi rotateY 180): success */}
                    <div className="absolute inset-0 flex flex-col items-center justify-center rounded-3xl border-2 border-white/65 bg-white/[0.08] p-7 text-center text-white backdrop-blur-xl [backface-visibility:hidden] [transform:rotateY(180deg)]">
                      <svg viewBox="0 0 56 56" className="h-20 w-20" aria-hidden="true">
                        <circle cx="28" cy="28" r="25" fill="none" stroke="rgba(255,255,255,0.5)" strokeWidth="3" />
                        {/* dasharray 34 = đúng tổng độ dài 2 nét check để vẽ nét */}
                        <path className="handoff-check" d="M17 29 L25 37 L40 20" fill="none" stroke="#FFFFFF" strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round" strokeDasharray="34" strokeDashoffset="34" />
                      </svg>
                      <p className="mt-5 text-2xl font-black tracking-[-0.02em]">Đã chốt sổ!</p>
                      <p className="mt-2 rounded-full border border-white/40 bg-white/15 px-4 py-1.5 text-sm font-black">1.620.000 ₫ về ví nhóm</p>
                    </div>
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

            {/* -------- PANEL 1: headline + AI đọc hóa đơn -------- */}
            <div className="h-panel features-panel bg-[#F5F9FE]">
              {/* Section 3 (xanh royal) và khối ngang (nền băng) CẮT PHẲNG tại
                  ranh giới — chủ ý không có dải màu lan xuống để hai chương
                  tách bạch rõ ràng. */}
              <div className="relative z-10 mx-auto flex min-h-dvh max-w-[1200px] flex-col justify-center gap-12 px-6 py-24 sm:px-10 lg:flex-row lg:items-center lg:gap-16 lg:py-0">
                <div className="max-w-xl">
                  <p className="h-reveal text-xs font-black uppercase tracking-[0.36em] text-[#1F4E79]">Một ví chung, mọi cuộc vui</p>
                  <h2 className={`${playfair.className} h-reveal mt-5 text-5xl font-semibold leading-[1.04] tracking-[-0.03em] sm:text-6xl xl:text-7xl`}>
                    Đi ăn, đi chơi, đi đánh cầu — <span className="italic text-[#3E6D9C]">một ví là đủ.</span>
                  </h2>
                  <p className="h-reveal mt-6 text-lg font-semibold leading-8 text-[#5A7184]">
                    Sinh ra từ những buổi cầu lông, CourtPay giờ gánh mọi khoản chi chung: bữa lẩu cuối tuần, chuyến đi xa hay tiền trọ mỗi tháng.
                  </p>
                </div>
                <div className="h-reveal w-full max-w-md shrink-0">
                  <div className="rounded-[1.6rem] border border-[#0E2238]/10 bg-white p-7">
                    <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-[#DCEAF7] text-[#1F4E79]"><FileScan className="h-5 w-5" /></span>
                    <h3 className="mt-5 text-2xl font-black tracking-[-0.03em]">AI đọc hóa đơn thay bạn</h3>
                    <div className="relative mt-5 overflow-hidden rounded-2xl border border-[#0E2238]/10 bg-[#F3F8FD] p-5">
                      <div className="absolute left-[-8%] right-[-8%] top-8 h-[3px] animate-[scan_3.6s_infinite] bg-[#58A6FF] shadow-[0_0_24px_6px_rgba(88,166,255,0.35)]" />
                      <p className="border-b border-[#0E2238]/10 pb-3 text-center text-sm font-black">Hóa đơn tối Thứ 7</p>
                      <div className="mt-3 space-y-2 text-sm font-bold text-[#3D5A78]">
                        {[["Thuê sân 2 giờ", "1.200.000 ₫"], ["Ống cầu lông", "360.000 ₫"], ["Nước + khăn lạnh", "60.000 ₫"]].map(([label, value]) => (
                          <div key={label} className="flex justify-between rounded-xl bg-white px-4 py-2.5"><span>{label}</span><span>{value}</span></div>
                        ))}
                      </div>
                      <div className="mt-3 flex justify-between border-t border-[#0E2238]/10 pt-3 text-base font-black"><span>Tổng cộng</span><span className="text-[#1F4E79]">1.620.000 ₫</span></div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* -------- PANEL 2: 4 tính năng -------- */}
            <div className="h-panel bg-[#F5F9FE]">
              <div className="relative z-10 mx-auto flex min-h-dvh max-w-[1200px] flex-col justify-center px-6 py-24 sm:px-10 lg:py-0">
                <h2 className={`${playfair.className} h-reveal max-w-2xl text-4xl font-semibold leading-[1.06] tracking-[-0.03em] sm:text-5xl`}>
                  Đủ đồ nghề cho <span className="italic text-[#1F4E79]">mọi cuộc vui.</span>
                </h2>
                <div className="mt-10 grid gap-4 sm:grid-cols-2">
                  {featureCards.map(({ icon: Icon, title, desc }) => (
                    <div key={title} className="h-reveal rounded-[1.6rem] border border-[#0E2238]/10 bg-white p-7">
                      <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-[#DCEAF7] text-[#1F4E79]"><Icon className="h-5 w-5" /></span>
                      <h3 className="mt-5 text-xl font-black tracking-[-0.03em] sm:text-2xl">{title}</h3>
                      <p className="mt-3 text-base font-semibold leading-7 text-[#5A7184]">{desc}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* -------- PANEL 3: ba bước (xanh nhạt) -------- */}
            <div className="h-panel bg-[#DCEAF7]">
              <div className="relative z-10 mx-auto flex min-h-dvh max-w-[1200px] flex-col justify-center px-6 py-24 sm:px-10 lg:py-0">
                <div className="flex flex-wrap items-end justify-between gap-6">
                  <h2 className={`${playfair.className} h-reveal text-5xl font-semibold leading-[1.04] tracking-[-0.03em] sm:text-6xl`}>
                    Ba bước, <span className="italic text-[#1F4E79]">sạch công nợ.</span>
                  </h2>
                  <p className="h-reveal max-w-sm text-base font-semibold leading-7 text-[#52708E]">Từ lúc trả tiền đến lúc thu đủ — tất cả gói gọn trong lúc cả hội còn đang dọn đồ.</p>
                </div>
                <div className="mt-14 grid gap-10 md:grid-cols-3">
                  {flowSteps.map(({ number, icon: Icon, title, desc }) => (
                    <div key={number} className="h-reveal border-t-2 border-[#0E2238]/15 pt-7">
                      <div className="flex items-center justify-between">
                        <span className={`${playfair.className} text-6xl italic leading-none text-[#1F4E79]`}>{number}</span>
                        <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-white text-[#1F4E79] shadow-[0_10px_30px_rgba(31,78,121,0.14)]"><Icon className="h-5 w-5" /></span>
                      </div>
                      <h3 className="mt-6 text-2xl font-black tracking-[-0.03em]">{title}</h3>
                      <p className="mt-3 text-base font-semibold leading-7 text-[#52708E]">{desc}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* -------- PANEL 4: chuyện xuất phát (navy đậm, chất cầu lông) -------- */}
            <div className="h-panel origin-panel bg-[#081527] text-[#E8F1FA]">
              <div className="absolute inset-0 bg-[radial-gradient(circle_at_78%_18%,rgba(62,109,156,0.32),transparent_30%),radial-gradient(circle_at_10%_82%,rgba(127,180,217,0.2),transparent_34%)]" aria-hidden="true" />
              <div className="relative z-10 mx-auto grid min-h-dvh max-w-[1200px] content-center gap-12 px-6 py-24 sm:px-10 lg:grid-cols-2 lg:items-center lg:gap-14 lg:py-0">
                <div>
                  <p className="h-reveal text-xs font-black uppercase tracking-[0.36em] text-[#9FC3E4]">Chuyện bắt đầu từ một hội cầu lông</p>
                  <h2 className={`${playfair.className} h-reveal mt-5 text-4xl font-semibold leading-[1.05] tracking-[-0.03em] sm:text-5xl xl:text-6xl`}>
                    Sinh ra ở sân cầu, <span className="italic text-[#BFDCF2]">lớn lên cùng mọi hội nhóm.</span>
                  </h2>
                  <p className="h-reveal mt-6 max-w-xl text-lg font-semibold leading-8 text-[#C7DCEF]/85">
                    CourtPay ra đời vì một hội cầu Thứ 7 quá mệt với việc chia tiền sân, tiền cầu, tiền nước sau mỗi buổi chơi. Hóa ra cách chốt sổ ấy hợp với mọi cuộc vui có hóa đơn — từ bàn lẩu tới căn trọ chung.
                  </p>
                  <div className="h-reveal mt-9 grid gap-3 sm:grid-cols-3">
                    {caseExpenses.map((expense) => (
                      <div key={expense.label} className="rounded-2xl border border-[#DCEAF7]/16 bg-[#DCEAF7]/[0.06] p-4">
                        <p className="text-[0.68rem] font-black uppercase tracking-[0.18em] text-[#9FC3E4]">{expense.label}</p>
                        <p className="mt-2 text-lg font-black text-[#FFE3B3]">{expense.value}</p>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="h-reveal relative">
                  <svg viewBox="0 0 620 420" className="h-auto w-full" aria-hidden="true">
                    <rect x="50" y="34" width="520" height="352" rx="24" fill="rgba(220,234,247,0.05)" stroke="rgba(220,234,247,0.22)" strokeWidth="2" />
                    <path className="case-court-line" d="M310 34V386 M50 210H570 M124 84H496 M124 336H496 M124 84V336 M496 84V336" stroke="rgba(255,227,179,0.65)" strokeWidth="2.5" strokeDasharray="1100" strokeDashoffset="1100" strokeLinecap="round" />
                  </svg>
                  <div className="absolute inset-0 p-10 sm:p-14">
                    <div className="grid h-full grid-cols-4 content-around justify-items-center gap-4">
                      {playerChips.map((chip) => (
                        <div key={chip} className="flex h-11 w-11 items-center justify-center rounded-full border border-[#DCEAF7]/20 bg-[#DCEAF7]/10 text-xs font-black text-[#E8F1FA] backdrop-blur-sm sm:h-12 sm:w-12 sm:text-sm">{chip}</div>
                      ))}
                    </div>
                    <div className="absolute bottom-6 right-6 rounded-2xl bg-[#FFE3B3] px-4 py-3 text-sm font-black text-[#0A1A2E] shadow-[0_18px_50px_rgba(0,0,0,0.35)] sm:bottom-10 sm:right-10">Buổi Thứ 7 đã chốt sổ</div>
                  </div>
                </div>
              </div>
            </div>

            {/* -------- PANEL 5: CTA cuối + footer (navy đêm -> rạng đông xanh) -------- */}
            <div className="h-panel bg-[linear-gradient(180deg,#081527_0%,#0F2440_24%,#1F4E79_48%,#3E6D9C_68%,#7FB4D9_84%,#DCEAF7_100%)] text-[#F2F8FD]">
              <div className="relative z-10 mx-auto flex min-h-dvh max-w-[1000px] flex-col items-center justify-center px-6 py-24 text-center sm:px-10 lg:py-0">
                <p className="h-reveal text-xs font-black uppercase tracking-[0.36em] text-[#FFE3B3]">CourtPay — ví chung của cả hội</p>
                <h2 className={`${playfair.className} h-reveal mt-6 text-5xl font-semibold leading-[1.06] tracking-[-0.03em] sm:text-7xl`}>
                  Cuộc vui nào rồi cũng tàn.<br />
                  <span className="italic">Công nợ thì đừng để tồn.</span>
                </h2>
                <p className="h-reveal mt-7 max-w-xl text-lg font-semibold leading-8 text-[#EAF3FB]/85">Tạo ví nhóm miễn phí trong một phút. Buổi sau gặp lại, chỉ còn chuyện vui để nhắc.</p>
                <Link href={user ? "/init" : "/register"} className="h-reveal mt-10 inline-flex h-16 items-center justify-center gap-3 rounded-2xl bg-[#F2F8FD] px-10 text-sm font-black uppercase tracking-[0.1em] text-[#0A1A2E] shadow-[0_28px_80px_rgba(8,21,39,0.35)]">
                  <span>Tạo ví nhóm miễn phí</span>
                  <ArrowRight className="h-5 w-5" />
                </Link>
              </div>
              <p className="absolute inset-x-0 bottom-8 z-10 text-center text-xs font-black uppercase tracking-[0.24em] text-[#0E2238]/70">© 2026 CourtPay — Chia đúng, thu đủ, chơi vui.</p>
            </div>
          </div>
        </section>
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

        /* .proof-copy (SVG cutout toàn màn hình) từng nằm trong danh sách này —
           nó gần như tĩnh, giữ will-change chỉ tốn VRAM vô ích. */
        .transfer-card-stage,
        .transfer-card {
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

        /* Chỉ animate transform + opacity (compositor xử lý, không layout):
           bản cũ animate "top" khiến trình duyệt phải re-layout LIÊN TỤC
           (animation infinite) kể cả khi card nằm ngoài màn hình. */
        @keyframes scan {
          0%, 100% { transform: translateY(0); opacity: 0.22; }
          50% { transform: translateY(16rem); opacity: 1; }
        }

        /* Đường đứt nét "dòng tiền đi vào" (section 3): dash trôi VỀ PHÍA
           cuối path (khối vuông) — offset âm đúng một chu kỳ 4+8 nên loop
           liền mạch. Chỉ animate stroke-dashoffset, không layout. */
        .handoff-line {
          stroke-dasharray: 4 8;
          animation: dashFlow 1.4s linear infinite;
        }

        @keyframes dashFlow {
          to { stroke-dashoffset: -12; }
        }

        @media (prefers-reduced-motion: reduce) {
          .handoff-line { animation: none; }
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
