"use client";

import { Bell } from "lucide-react";
import { DropdownMenuTrigger } from "@/components/parts/ui/dropdown-menu";
import { Button } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";

interface NotificationBellButtonProps {
  unreadCount: number;
  isCollapsed?: boolean;
}

export function NotificationBellButton({
  unreadCount,
  isCollapsed,
}: NotificationBellButtonProps) {
  return (
    <DropdownMenuTrigger asChild>
      <Button
        variant="ghost"
        size="icon"
        className={cn(
          "relative rounded-xl bg-card/50 border border-primary/5 hover:bg-primary/5 transition-colors group",
          isCollapsed ? "h-9 w-9" : "h-12 w-12 rounded-2xl"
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
            "absolute flex items-center justify-center rounded-full bg-primary text-[10px] font-bold text-primary-foreground shadow-lg shadow-primary/20 animate-in zoom-in",
            isCollapsed ? "top-0.5 right-0.5 h-3.5 w-3.5 text-[8px]" : "top-3 right-3 h-4 w-4"
          )}>
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </Button>
    </DropdownMenuTrigger>
  );
}
