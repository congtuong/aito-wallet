"use client";

import { useEffect, useRef } from "react";
import { ChevronDown, LucideIcon } from "lucide-react";
import { Card, CardContent, CardDescription, CardTitle } from "@/components/cash-out/ui/card";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";

interface CollapsibleSettingCardProps {
  id: string;
  isOpen: boolean;
  onToggle: () => void;
  title: string;
  description: string;
  icon: LucideIcon;
  summary?: React.ReactNode;
  children: React.ReactNode;
  isDestructive?: boolean;
  /**
   * Visual tone for non-destructive cards. Each tone maps to a unique
   * border/icon container colour so adjacent cards read as distinct
   * surfaces (group identity, access keys, AI, Telegram, etc.).
   */
  tone?: "primary" | "accent" | "amber" | "violet" | "rose";
}

export function CollapsibleSettingCard({
  id,
  isOpen,
  onToggle,
  title,
  description,
  icon: Icon,
  summary,
  children,
  isDestructive = false,
  tone = "primary",
}: CollapsibleSettingCardProps) {
  const contentRef = useRef<HTMLDivElement>(null);
  const isFirstRender = useRef(true);

  useEffect(() => {
    if (!contentRef.current) return;

    if (isFirstRender.current) {
      isFirstRender.current = false;
      // Set initial state without animation
      if (!isOpen) {
        gsap.set(contentRef.current, { height: 0, opacity: 0 });
      } else {
        gsap.set(contentRef.current, { height: "auto", opacity: 1 });
      }
      return;
    }

    if (isOpen) {
      gsap.fromTo(
        contentRef.current,
        { height: 0, opacity: 0 },
        {
          height: "auto",
          opacity: 1,
          duration: 0.4,
          ease: E.quart,
          overwrite: "auto",
        }
      );
    } else {
      gsap.to(contentRef.current, {
        height: 0,
        opacity: 0,
        duration: 0.3,
        ease: E.quint,
        overwrite: "auto",
      });
    }
  }, [isOpen]);

  // Tone → utility class tables. The default `primary` keeps the previous
  // brand-emerald look; other tones draw from the Tailwind palette so each
  // settings card reads as its own domain.
  const TONE_OPEN_BORDER: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "ring-1 ring-primary/20 border-primary/30 shadow-lg shadow-primary/5 bg-card/95",
    accent: "ring-1 ring-accent/20 border-accent/30 shadow-lg shadow-accent/5 bg-card/95",
    amber: "ring-1 ring-amber-500/20 border-amber-500/30 shadow-lg shadow-amber-500/5 bg-card/95",
    violet: "ring-1 ring-violet-500/20 border-violet-500/30 shadow-lg shadow-violet-500/5 bg-card/95",
    rose: "ring-1 ring-rose-500/20 border-rose-500/30 shadow-lg shadow-rose-500/5 bg-card/95",
  };
  const TONE_OPEN_ICON: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "bg-primary/20 text-primary",
    accent: "bg-accent/20 text-accent",
    amber: "bg-amber-500/20 text-amber-600 dark:text-amber-400",
    violet: "bg-violet-500/20 text-violet-600 dark:text-violet-400",
    rose: "bg-rose-500/20 text-rose-600 dark:text-rose-400",
  };
  const TONE_HOVER_BORDER: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "hover:border-primary/30",
    accent: "hover:border-accent/30",
    amber: "hover:border-amber-500/30",
    violet: "hover:border-violet-500/30",
    rose: "hover:border-rose-500/30",
  };
  const TONE_CHEVRON: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "text-primary",
    accent: "text-accent",
    amber: "text-amber-600 dark:text-amber-400",
    violet: "text-violet-600 dark:text-violet-400",
    rose: "text-rose-600 dark:text-rose-400",
  };

  const borderClass = isDestructive
    ? isOpen
      ? "ring-1 ring-rose-500/20 border-destructive/30 shadow-lg shadow-rose-500/5 bg-card/95"
      : "border-border shadow-sm hover:border-rose-500/20 bg-card hover:bg-card/90"
    : isOpen
    ? TONE_OPEN_BORDER[tone]
    : `border-border shadow-sm ${TONE_HOVER_BORDER[tone]} bg-card hover:bg-card/90`;

  const iconContainerClass = isDestructive
    ? isOpen
      ? "bg-rose-500/20 text-destructive"
      : "bg-muted text-muted-foreground"
    : isOpen
    ? TONE_OPEN_ICON[tone]
    : "bg-muted text-muted-foreground";

  const titleClass = isDestructive && isOpen ? "text-destructive" : "text-foreground";

  return (
    <Card className={`transition-all duration-300 border ${borderClass}`}>
      <div
        onClick={onToggle}
        className="flex items-center justify-between p-6 cursor-pointer select-none rounded-t-xl"
        data-testid={`${id}-header`}
      >
        <div className="flex items-center gap-4">
          <div className={`p-2 rounded-lg transition-colors duration-300 ${iconContainerClass}`}>
            <Icon className="h-5 w-5" />
          </div>
          <div className="space-y-0.5">
            <CardTitle className={`text-lg font-semibold ${titleClass}`}>{title}</CardTitle>
            <CardDescription className="text-xs text-muted-foreground">{description}</CardDescription>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {!isOpen && summary}
          <ChevronDown
            className={`h-5 w-5 text-muted-foreground transition-transform duration-300 ${
              isOpen ? `rotate-180 ${TONE_CHEVRON[tone]}` : ""
            }`}
          />
        </div>
      </div>

      <div ref={contentRef} className="overflow-hidden">
        <CardContent className="space-y-4 pt-0">{children}</CardContent>
      </div>
    </Card>
  );
}
