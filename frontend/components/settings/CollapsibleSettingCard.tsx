"use client";

import { useEffect, useRef } from "react";
import { ChevronDown, LucideIcon } from "lucide-react";
import { Card, CardContent, CardDescription, CardTitle } from "@/components/ui/card";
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

  const borderClass = isDestructive
    ? isOpen
      ? "ring-1 ring-rose-500/20 border-rose-500/30 shadow-lg shadow-rose-500/5 bg-card/95"
      : "border-border shadow-sm hover:border-rose-500/20 bg-card hover:bg-card/90"
    : isOpen
    ? "ring-1 ring-primary/20 border-primary/30 shadow-lg shadow-primary/5 bg-card/95"
    : "border-border shadow-sm hover:border-muted-foreground/20 bg-card hover:bg-card/90";

  const iconContainerClass = isDestructive
    ? isOpen
      ? "bg-rose-500/20 text-rose-600 dark:text-rose-400"
      : "bg-muted text-muted-foreground"
    : isOpen
    ? "bg-primary/20 text-primary"
    : "bg-muted text-muted-foreground";

  const titleClass = isDestructive && isOpen ? "text-rose-600 dark:text-rose-400" : "text-foreground";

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
              isOpen ? "rotate-180 text-primary" : ""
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
