"use client";

import { useLocale } from "@/components/members/context/locale-context";

import React from "react";

interface HeroSpeechBubbleProps {
  className?: string;
}

/**
 * HeroSpeechBubble — Bong bóng thoại phong cách Pop-art/Editorial Classical
 * dành riêng cho nhân vật nữ thời Phục Hưng trong Hero Section.
 * Đuôi thoại được thiết kế vector trỏ chuẩn xác về đầu ngón tay trỏ.
 */
export function HeroSpeechBubble({ className = "" }: HeroSpeechBubbleProps) {
  const { t } = useLocale();
  return (
    <div
      className={`hero-speech-bubble pointer-events-auto absolute select-none z-30 ${className}`}
      role="region"
      aria-label={t("landing.speech.label")}
      style={{ transformOrigin: "bottom left" }}
    >
      <div className="relative">
        {/* Bong bóng chính */}
        <div className="relative flex flex-col gap-1 rounded-2xl border-2 border-[#13273A] bg-[#FFFDF7] px-3 py-2 shadow-[3px_4px_0px_#13273A,0_20px_40px_rgba(0,0,0,0.45)] transition-transform duration-300 hover:scale-[1.03] sm:px-3.5 sm:py-2.5 sm:shadow-[4px_5px_0px_#13273A]">
          {/* Header badge */}
          <div className="flex items-center gap-1.5">
            <span className="inline-flex items-center gap-1 rounded-full border border-[#CA2851]/25 bg-[#CA2851]/10 px-2 py-0.5 text-[9.5px] font-black uppercase tracking-wider text-[#CA2851] sm:text-[10px]">
              <span className="text-xs">🧾</span> {t("landing.speech.badge")} </span>
            <span className="ml-auto flex h-2 w-2 relative">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#E25C5C] opacity-75" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-[#CA2851]" />
            </span>
          </div>

          {/* Câu thoại chính theo đúng yêu cầu */}
          <p className="whitespace-nowrap text-[0.90rem] font-black leading-snug tracking-tight text-[#160B18] sm:text-[0.95rem]"> {t("landing.speech.quote")} </p>

          {/* Mini receipt detail - tăng tính chân thực và dí dỏm */}
          <div className="flex items-center justify-between border-t border-[#13273A]/15 pt-1 text-[10.5px] font-semibold text-[#5A433A] sm:pt-1.5 sm:text-[11px]">
            <span>{t("landing.speech.summary")}</span>
            <span className="font-bold text-[#CA2851]">{t("landing.speech.qr")}</span>
          </div>
        </div>

        {/* Đuôi bóng thoại trỏ xuống dưới sang trái về ngón tay */}
        <svg
          className="absolute -bottom-[22px] left-3 h-6 w-8 overflow-visible text-[#FFFDF7] drop-shadow-[2px_3px_0px_#13273A]"
          viewBox="0 0 32 26"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden="true"
        >
          <path d="M4 0 L30 0 L1 24 C0 25 -1 23 1 20 Z" fill="#FFFDF7" />
          <path
            d="M30 0 L1 24 C0 25 -1 23 1 20"
            stroke="#13273A"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>
    </div>
  );
}
