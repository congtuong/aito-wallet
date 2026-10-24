"use client";

interface DayPanelHeaderProps {
  heading: string;
  headerLabel: string;
}

export function DayPanelHeader({
  heading,
  headerLabel,
}: DayPanelHeaderProps) {
  return (
    <div className="flex items-start justify-between gap-3 p-5 border-b border-border">
      <div className="min-w-0 pr-10">
        <p className="text-[11px] uppercase tracking-wide text-muted-foreground">
          {heading}
        </p>
        <h3 className="text-base font-semibold truncate">{headerLabel}</h3>
      </div>
    </div>
  );
}
