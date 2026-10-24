"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/members/ui/button";

interface SidebarCollapseToggleProps {
  isCollapsed: boolean;
  onToggleCollapse: () => void;
}

export function SidebarCollapseToggle({
  isCollapsed,
  onToggleCollapse
}: SidebarCollapseToggleProps) {
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={onToggleCollapse}
      className="absolute -right-3 top-24 z-50 h-6 w-6 rounded-full border border-border bg-card shadow-md transition-all hover:scale-110 hover:bg-muted dark:border-border dark:bg-card dark:hover:bg-muted"
    >
      {isCollapsed ? <ChevronRight className="h-3 w-3 text-muted-foreground" /> : <ChevronLeft className="h-3 w-3 text-muted-foreground" />}
    </Button>
  );
}
