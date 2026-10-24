"use client";

import { Loader2, CheckCheck } from "lucide-react";
import {
  DropdownMenuLabel,
} from "@/components/parts/ui/dropdown-menu";
import { Button } from "@/components/members/ui/button";

interface NotificationDropdownHeaderProps {
  unreadCount: number;
  isMarkingAll: boolean;
  onMarkAllRead: () => void;
}

export function NotificationDropdownHeader({
  unreadCount,
  isMarkingAll,
  onMarkAllRead,
}: NotificationDropdownHeaderProps) {
  return (
    <div className="flex items-center justify-between px-4 py-3">
      <DropdownMenuLabel className="p-0 text-sm font-black uppercase tracking-widest text-muted-foreground">
        Notifications
      </DropdownMenuLabel>
      {unreadCount > 0 && (
        <Button
          variant="ghost"
          size="sm"
          onClick={onMarkAllRead}
          disabled={isMarkingAll}
          className="h-8 rounded-xl text-[10px] font-bold uppercase tracking-tight hover:bg-primary/10 hover:text-primary"
        >
          {isMarkingAll ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <CheckCheck className="mr-1 h-3 w-3" />
          )}
          Mark All
        </Button>
      )}
    </div>
  );
}
