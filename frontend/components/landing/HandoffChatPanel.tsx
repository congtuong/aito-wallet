"use client";

import { useLocale } from "@/components/members/context/locale-context";

import { Bot, Check, CheckCircle2 } from "lucide-react";
import { formatVnd } from "@/lib/api/index";
import styles from "./HandoffChatPanel.module.css";

interface HandoffChatPanelProps {
  className?: string;
}

export const handoffBill = { total: 1620000, memberCount: 8, share: 202500 };
export const handoffMembers = ["Phát", "Tường", "Đạt", "Quân", "Thư", "Linh", "An", "Minh"];
const { total, share } = handoffBill;

const rowStyles = [
  {
    bg: "bg-[#D4F6E5]",
    border: "border-[#B8EED4]",
    text: "text-[#0B4A2C]",
    avatarBg: "bg-[#A7E8C8]",
    avatarText: "text-[#0B4A2C]",
    check: "text-[#059669]",
  },
  {
    bg: "bg-[#D7EEFC]",
    border: "border-[#BEDDFB]",
    text: "text-[#094368]",
    avatarBg: "bg-[#B4DCF8]",
    avatarText: "text-[#094368]",
    check: "text-[#0284C7]",
  },
  {
    bg: "bg-[#EDE5FF]",
    border: "border-[#DDD0FE]",
    text: "text-[#3F227A]",
    avatarBg: "bg-[#D8C7FD]",
    avatarText: "text-[#3F227A]",
    check: "text-[#7C3AED]",
  },
  {
    bg: "bg-[#FEEAD8]",
    border: "border-[#FBD4B4]",
    text: "text-[#6E3406]",
    avatarBg: "bg-[#FCD4B2]",
    avatarText: "text-[#6E3406]",
    check: "text-[#D97706]",
  },
];

export function HandoffChatPanel({ className = "" }: HandoffChatPanelProps) {
  const { t } = useLocale();
  return (
    <div className={`handoff-card-wrap ${styles.panel} ${className}`}>
      {/* Only the faces clip their contents; the rotor must preserve its 3D children. */}
      <div className="handoff-rotor relative h-full w-full [transform-style:preserve-3d]">
        {/* ==================== MẶT TRƯỚC: GIAO DIỆN CHAT VÍ NHÓM ==================== */}
        <div className={`handoff-face-front ${styles.front} absolute inset-0 overflow-hidden rounded-[26px] bg-[#F8FAFD] text-[#10233B] shadow-[0_30px_70px_-20px_rgba(8,21,39,0.45)] [backface-visibility:hidden]`}>
          <div className={`${styles.phoneBar} ${styles.frontPhoneBar}`} aria-hidden="true">
            <span>9:41</span>
            <span className={styles.camera} />
            <span>▮▮▮ ▰</span>
          </div>

          <div className={styles.header}>
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#1F4E79] text-white shadow-sm">
              <Bot className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-bold sm:text-base text-[#10233B]">CourtPay Bot</p>
              <p className="truncate text-xs font-medium text-[#52667D]">{t("landing.chat.group")}</p>
            </div>
            <span className="h-2.5 w-2.5 rounded-full bg-[#10B981] shadow-[0_0_8px_#10B981]" aria-label={t("landing.chat.online")} />
          </div>

          <div className={styles.billSummary}>
            <span>{t("landing.chat.hostAmount", { amount: formatVnd(total) })}</span>
            <strong>{t("landing.chat.split")}</strong>
          </div>

          <div className={styles.messages}>
            <div className={`handoff-chat-bot ${styles.request} opacity-0`}>
              <div className="min-w-0 flex-1">
                <p className={styles.messageCopy}>{t("landing.chat.request")}</p>
                <p className={styles.amount}>{formatVnd(share)}</p>
                <p className={styles.requestNote}>{t("landing.chat.requestNote")}</p>
              </div>
              <div className={`handoff-qr-box ${styles.qrBox}`}>
                <div className={styles.qr}>
                  <svg role="img" aria-label={t("landing.chat.qrLabel", { name: "Minh", amount: formatVnd(share) })} viewBox="-2 -2 27 27" className="h-full w-full" shapeRendering="crispEdges">
                    <path fill="#ffffff" d="M-2-2h27v27H-2z" />
                    <path stroke="#10233B" strokeWidth="1" d="M1 1.5h7m5 0h1m1 0h7M1 2.5h1m5 0h1m3 0h3m1 0h1m5 0h1M1 3.5h1m1 0h3m1 0h1m1 0h1m2 0h1m2 0h1m1 0h3m1 0h1M1 4.5h1m1 0h3m1 0h1m1 0h3m1 0h1m1 0h1m1 0h3m1 0h1M1 5.5h1m1 0h3m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h1m1 0h3m1 0h1M1 6.5h1m5 0h1m1 0h2m2 0h1m1 0h1m5 0h1M1 7.5h7m1 0h1m1 0h1m1 0h1m1 0h7M9 8.5h1m3 0h1M1 9.5h1m1 0h5m2 0h1m2 0h1m1 0h5M2 10.5h2m2 0h1m1 0h4m1 0h1M1 11.5h4m2 0h5m1 0h2m5 0h1M3 12.5h1m4 0h2m1 0h1m1 0h1m1 0h4m1 0h2M2 13.5h2m1 0h3m6 0h1m1 0h1m2 0h1M9 14.5h1m1 0h1m1 0h1m2 0h1m2 0h1m1 0h1M1 15.5h7m2 0h1m3 0h1m3 0h1M1 16.5h1m5 0h1m1 0h1m5 0h1m1 0h5M1 17.5h1m1 0h3m1 0h1m1 0h2m2 0h1m5 0h2M1 18.5h1m1 0h3m1 0h1m1 0h2m1 0h1m1 0h1m1 0h3M1 19.5h1m1 0h3m1 0h1m1 0h1m1 0h3m2 0h1m2 0h1M1 20.5h1m5 0h1m3 0h1m1 0h2m2 0h1m3 0h1M1 21.5h7m1 0h2m2 0h1m3 0h1m1 0h1" />
                  </svg>
                  <div className="handoff-qr-scanner pointer-events-none absolute inset-x-0 top-0 h-0.5 bg-[#3B82F6] opacity-0 shadow-[0_0_12px_#3B82F6]" />
                </div>
                <span className="text-xs font-semibold text-[#48617F]">{t("landing.chat.scan")}</span>
              </div>
            </div>

            <div className={`handoff-chat-user ${styles.reply} opacity-0`}>
              <p className={styles.messageCopy}>{t("landing.chat.reply")}</p>
              <span className="mt-1 flex items-center justify-end gap-1 text-xs text-blue-100 font-medium">
                <Check className="h-3.5 w-3.5" />{t("landing.chat.sent")} </span>
            </div>

            <div className={`handoff-chat-confirm ${styles.confirm} opacity-0`}>
              <CheckCircle2 className="h-5 w-5 shrink-0 text-[#059669]" />
              <div>
                <p className={styles.messageCopy}>{t("landing.chat.receivedAmount", { amount: formatVnd(share), name: "Minh" })}</p>
                <p className="mt-1 text-xs font-medium text-[#0B4A2C] sm:text-sm">{t("landing.chat.allPaid")}</p>
              </div>
            </div>
          </div>
          <div className={styles.homeBar} aria-hidden="true" />
        </div>

        {/* ==================== MẶT SAU: KHỐI MÀU & ĐÃ CHỐT SỔ ==================== */}
        <div className={`handoff-face-back ${styles.back} absolute inset-0 overflow-hidden rounded-[26px] bg-[#FFFDF7] text-[#162338] shadow-[0_30px_70px_-20px_rgba(8,21,39,0.45)] [backface-visibility:hidden] [transform:rotateY(180deg)]`}>
          <div className={`${styles.phoneBar} ${styles.backPhoneBar}`} aria-hidden="true">
            <span>9:41</span>
            <span className={styles.camera} />
            <span>▮▮▮ ▰</span>
          </div>

          <div className={`handoff-back-block ${styles.success}`}>
            <div className="relative z-10">
              <span className="inline-block rounded-full bg-[#162338] px-2.5 py-0.5 text-[10px] sm:text-xs font-bold uppercase tracking-wider text-[#FFDE59] shadow-xs whitespace-nowrap"> {t("landing.chat.paidCount")} </span>
              <h3 className={styles.successTitle}>{t("landing.chat.settled")}</h3>
              <p className={styles.successAmount}>{formatVnd(total)}</p>
              <p className="mt-2 text-xs font-semibold text-[#162338]/80 sm:text-sm">{t("landing.chat.nextTime")}</p>
            </div>
            <div className={`${styles.stamp} handoff-stamp`} aria-hidden="true">
              <svg viewBox="0 0 120 120" className="h-full w-full" fill="none">
                <path d="M60 5 72 14 87 11 94 25 108 32 106 47 115 60 106 73 108 88 94 95 87 109 72 106 60 115 48 106 33 109 26 95 12 88 14 73 5 60 14 47 12 32 26 25 33 11 48 14Z" fill="#D4F6E5" stroke="#162338" strokeWidth="3" />
                <circle cx="60" cy="60" r="34" stroke="#162338" strokeWidth="2" strokeDasharray="3 5" />
                <path className="handoff-success-check" d="m42 60 12 12 25-26" stroke="#162338" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </div>
          </div>

          <ul className={styles.members} aria-label={t("landing.chat.paidMembers")}>
            {handoffMembers.map((name, index) => {
              const style = rowStyles[index % rowStyles.length];
              return (
                <li
                  key={name}
                  className={`handoff-member-row ${styles.member} ${style.bg} ${style.text} border ${style.border}`}
                >
                  <span className={`${styles.avatar} ${style.avatarBg} ${style.avatarText}`}>
                    {name.slice(0, 1)}
                  </span>
                  <span className={styles.memberName}>
                    {name}
                    {name === "Minh" && <small className="text-[#6E3406] font-bold">{t("landing.chat.justPaid")}</small>}
                  </span>
                  <strong>{formatVnd(share)}</strong>
                  <CheckCircle2
                    className={`handoff-member-check h-5 w-5 shrink-0 ${style.check}`}
                    aria-label={t("landing.chat.memberPaid", { name })}
                  />
                </li>
              );
            })}
          </ul>

          <div className={styles.homeBar} aria-hidden="true" />
        </div>
      </div>
    </div>
  );
}
