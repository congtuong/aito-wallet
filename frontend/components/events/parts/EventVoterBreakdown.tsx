"use client";

import { cn } from "@/components/parts/helpers/utils";

export function EventVoterBreakdown({
  yesVoters,
  noVoters,
  pendingMembers,
  t,
}: {
  yesVoters: { id: string; name: string }[];
  noVoters: { id: string; name: string }[];
  pendingMembers: { id: string; name: string }[];
  t: (k: string) => string;
}) {
  return (
    <div className="rounded-xl border border-border bg-background/60 p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h4 className="text-xs uppercase tracking-wider font-medium text-muted-foreground">
          {t("events.detail.rsvp")}
        </h4>
      </div>
      <div className="grid grid-cols-3 gap-2">
        <RosterColumn
          tone="primary"
          label={t("events.vote.yesLabel")}
          count={yesVoters.length}
          empty="—"
        >
          {yesVoters.map((v) => (
            <VoterRow key={v.id} name={v.name} />
          ))}
        </RosterColumn>
        <RosterColumn
          tone="destructive"
          label={t("events.vote.noLabel")}
          count={noVoters.length}
          empty="—"
        >
          {noVoters.map((v) => (
            <VoterRow key={v.id} name={v.name} />
          ))}
        </RosterColumn>
        <RosterColumn
          tone="muted"
          label={t("events.vote.pendingLabel")}
          count={pendingMembers.length}
          empty="—"
        >
          {pendingMembers.map((m) => (
            <VoterRow key={m.id} name={m.name} />
          ))}
        </RosterColumn>
      </div>
    </div>
  );
}

function RosterColumn({
  tone,
  label,
  count,
  empty,
  children,
}: {
  tone: "primary" | "destructive" | "muted";
  label: string;
  count: number;
  empty: string;
  children: React.ReactNode;
}) {
  const TONE = {
    primary: {
      border: "border-primary/30",
      bg: "bg-primary/5",
      text: "text-primary",
    },
    destructive: {
      border: "border-destructive/30",
      bg: "bg-destructive/5",
      text: "text-destructive",
    },
    muted: {
      border: "border-border",
      bg: "bg-muted/30",
      text: "text-muted-foreground",
    },
  }[tone];

  const items = Array.isArray(children) ? children : [children];
  return (
    <div
      className={cn(
        "rounded-lg border p-2.5 space-y-1.5 min-h-[88px]",
        TONE.border,
        TONE.bg,
      )}
    >
      <p
        className={cn(
          "font-semibold uppercase tracking-wide text-[10px] flex items-center justify-between",
          TONE.text,
        )}
      >
        <span>{label}</span>
        <span className="tabular-nums text-foreground text-xs">{count}</span>
      </p>
      <ul className="space-y-0.5 max-h-32 overflow-y-auto text-xs">
        {items.length === 0 || (items.length === 1 && !items[0]) ? (
          <li className="text-muted-foreground italic">{empty}</li>
        ) : (
          items
        )}
      </ul>
    </div>
  );
}

function VoterRow({ name }: { name: string }) {
  return (
    <li className="flex items-center gap-1.5 truncate text-foreground/85">
      <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-muted text-[9px] font-semibold text-muted-foreground uppercase">
        {(name[0] || "?").trim()}
      </span>
      <span className="truncate">{name}</span>
    </li>
  );
}
