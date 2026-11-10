"use client";

import { Bell } from "lucide-react";
import { DropdownMenuTrigger } from "@/components/parts/ui/dropdown-menu";
import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";

interface NotificationBellButtonProps {
  unreadCount: number;
  isCollapsed?: boolean;
  /** Borderless icon that sits inside a shared control capsule. */
  compact?: boolean;
}

export function NotificationBellButton({
  unreadCount,
  isCollapsed,
  compact,
}: NotificationBellButtonProps) {
  return (
    <DropdownMenuTrigger asChild>
      <Button
        variant="ghost"
        size="icon"
        className={cn(
          "relative rounded-xl transition-colors group",
          compact
            ? "h-9 w-9 rounded-full border-0 bg-transparent hover:bg-foreground/5"
            : "border border-primary/5 bg-card/50 hover:bg-primary/5",
          !compact && (isCollapsed ? "h-9 w-9" : "h-10 w-10"),
        )}
        aria-label={
          unreadCount > 0
            ? `Notifications, ${unreadCount} unread`
            : "Notifications"
        }
      >
        <Bell
          aria-hidden="true"
          className={cn("text-muted-foreground group-hover:text-primary transition-colors", isCollapsed ? "h-4 w-4" : "h-5 w-5")}
        />
        {unreadCount > 0 && (
          <span className={cn(
            "absolute flex items-center justify-center rounded-full bg-destructive text-[10px] font-bold text-white ring-2 ring-background animate-in zoom-in",
            compact
              ? "top-1.5 right-1.5 h-3.5 w-3.5 text-[8px]"
              : isCollapsed
                ? "top-0.5 right-0.5 h-3.5 w-3.5 text-[8px]"
                : "top-1 right-1 h-4 w-4",
          )}>
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </Button>
    </DropdownMenuTrigger>
  );
}
