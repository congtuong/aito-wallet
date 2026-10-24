"use client";

import { useEffect, useRef } from "react";
import { ChevronDown, LucideIcon } from "lucide-react";
import { Card, CardContent, CardDescription, CardTitle } from "@/components/cash-out/ui/card";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";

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
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    const content = contentRef.current;
    if (!content) return;

    // The card's height is SET, never animated: a height tween re-lays out
    // the card on every frame. The open/close motion is a clip-path wipe
    // (plus opacity) on the content, which is compositor-only.
    if (isFirstRender.current) {
      isFirstRender.current = false;
      // Set initial state without animation
      if (!isOpen) {
        gsap.set(content, { height: 0, clipPath: "inset(0 0 100% 0)", opacity: 0 });
      } else {
        gsap.set(content, { height: "auto", clipPath: "inset(0 0 0% 0)", opacity: 1 });
      }
      return;
    }

    if (isOpen) {
      gsap.set(content, { height: "auto" });
      if (reduced) {
        gsap.set(content, { clipPath: "inset(0 0 0% 0)", opacity: 1 });
        return;
      }
      gsap.fromTo(
        content,
        { clipPath: "inset(0 0 100% 0)", opacity: 0 },
        {
          clipPath: "inset(0 0 0% 0)",
          opacity: 1,
          duration: 0.4,
          ease: E.quart,
          overwrite: "auto",
        }
      );
    } else {
      if (reduced) {
        gsap.set(content, { height: 0, clipPath: "inset(0 0 100% 0)", opacity: 0 });
        return;
      }
      gsap.to(content, {
        clipPath: "inset(0 0 100% 0)",
        opacity: 0,
        duration: 0.3,
        ease: E.quint,
        overwrite: "auto",
        onComplete: () => {
          // Collapse the card once the wipe has finished, so the next open
          // starts from a known state.
          gsap.set(content, { height: 0 });
        },
      });
    }
  }, [isOpen, reduced]);

  // Tone → utility class tables. The default `primary` keeps the previous
  // brand-emerald look; the other tones draw from the semantic ramp so each
  // settings card reads as its own domain without a raw palette hue.
  const TONE_OPEN_BORDER: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "ring-1 ring-primary/20 border-primary/30 shadow-lg shadow-primary/5 bg-card/95",
    accent: "ring-1 ring-accent/20 border-accent/30 shadow-lg shadow-accent/5 bg-card/95",
    amber: "ring-1 ring-signal-warning/20 border-signal-warning/30 shadow-lg shadow-signal-warning/5 bg-card/95",
    violet: "ring-1 ring-signal-info/20 border-signal-info/30 shadow-lg shadow-signal-info/5 bg-card/95",
    rose: "ring-1 ring-destructive/20 border-destructive/30 shadow-lg shadow-destructive/5 bg-card/95",
  };
  const TONE_OPEN_ICON: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "bg-primary/20 text-primary",
    accent: "bg-accent/20 text-accent",
    amber: "bg-signal-warning-muted text-signal-warning",
    violet: "bg-signal-info-muted text-signal-info",
    rose: "bg-destructive/10 text-destructive",
  };
  const TONE_HOVER_BORDER: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "hover:border-primary/30",
    accent: "hover:border-accent/30",
    amber: "hover:border-signal-warning/30",
    violet: "hover:border-signal-info/30",
    rose: "hover:border-destructive/30",
  };
  const TONE_CHEVRON: Record<NonNullable<CollapsibleSettingCardProps["tone"]>, string> = {
    primary: "text-primary",
    accent: "text-accent",
    amber: "text-signal-warning",
    violet: "text-signal-info",
    rose: "text-destructive",
  };

  const borderClass = isDestructive
    ? isOpen
      ? "ring-1 ring-destructive/20 border-destructive/30 shadow-lg shadow-destructive/5 bg-card/95"
      : "border-border shadow-sm hover:border-destructive/20 bg-card hover:bg-card/90"
    : isOpen
    ? TONE_OPEN_BORDER[tone]
    : `border-border shadow-sm ${TONE_HOVER_BORDER[tone]} bg-card hover:bg-card/90`;

  const iconContainerClass = isDestructive
    ? isOpen
      ? "bg-destructive/10 text-destructive"
      : "bg-muted text-muted-foreground"
    : isOpen
    ? TONE_OPEN_ICON[tone]
    : "bg-muted text-muted-foreground";

  const titleClass = isDestructive && isOpen ? "text-destructive" : "text-foreground";

  return (
    <Card className={`transition-[box-shadow] duration-300 border ${borderClass}`}>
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
