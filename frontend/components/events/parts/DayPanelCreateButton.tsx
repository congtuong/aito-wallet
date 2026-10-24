"use client";

import { CalendarPlus } from "lucide-react";
import { Button } from "@/components/members/ui/button";

interface DayPanelCreateButtonProps {
  label: string;
  onCreate: () => void;
}

export function DayPanelCreateButton({
  label,
  onCreate,
}: DayPanelCreateButtonProps) {
  return (
    <div className="p-4 border-b border-border">
      <Button type="button" className="w-full h-10" onClick={onCreate}>
        <CalendarPlus className="mr-2 h-4 w-4" />
        {label}
      </Button>
    </div>
  );
}
