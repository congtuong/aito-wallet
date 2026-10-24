"use client";

import { CalendarClock, Plus } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import type { Translate } from "./translate";

interface RecurringTabHeaderProps {
  t: Translate;
  onAdd: () => void;
}

export function RecurringTabHeader({ t, onAdd }: RecurringTabHeaderProps) {
  return (
    <div className="flex items-center justify-between gap-3">
      <div>
        <h3 className="text-base font-semibold tracking-tight flex items-center gap-2">
          <CalendarClock className="h-4 w-4 text-primary" />
          {t("recurring.title")}
        </h3>
        <p className="text-xs text-muted-foreground mt-0.5">
          {t("recurring.subtitle")}
        </p>
      </div>
      <Button onClick={onAdd} className="h-9 rounded-lg">
        <Plus className="mr-2 h-4 w-4" />
        {t("recurring.add")}
      </Button>
    </div>
  );
}
