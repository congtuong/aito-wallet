"use client";

import { Check, CircleHelp, UserMinus, UserX, X } from "lucide-react";

import { cn } from "@/components/parts/helpers/utils";

type RosterTone = "primary" | "destructive" | "muted";

const TONE: Record<
  RosterTone,
  { border: string; bg: string; text: string; dot: string; icon: React.ReactNode }
> = {
  primary: {
    border: "border-primary/25",
    bg: "bg-primary/[0.06]",
    text: "text-primary",
    dot: "bg-primary",
    icon: <Check className="h-3.5 w-3.5" />,
  },
  destructive: {
    border: "border-destructive/25",
    bg: "bg-destructive/[0.06]",
    text: "text-destructive",
    dot: "bg-destructive",
    icon: <UserX className="h-3.5 w-3.5" />,
  },
  muted: {
    border: "border-border",
    bg: "bg-muted/25",
    text: "text-muted-foreground",
    dot: "bg-muted-foreground/50",
    icon: <CircleHelp className="h-3.5 w-3.5" />,
  },
};

export function EventVoterBreakdown({
  yesVoters,
  noVoters,
  pendingMembers,
  canManage = false,
  busyMemberId = null,
  onRecordVote,
  onRemoveVote,
  t,
}: {
  yesVoters: { id: string; name: string }[];
  noVoters: { id: string; name: string }[];
  pendingMembers: { id: string; name: string }[];
  /** Host/admin may answer for, or clear, another member's response. */
  canManage?: boolean;
  busyMemberId?: string | null;
  onRecordVote?: (
    member: { id: string; name: string },
    voteKind: "yes" | "no",
  ) => void;
  onRemoveVote?: (member: { id: string; name: string }) => void;
  t: (k: string, vars?: Record<string, string | number>) => string;
}) {
  const total = yesVoters.length + noVoters.length + pendingMembers.length;

  return (
    <section
      className="rounded-xl border border-border bg-card/70 p-4 shadow-sm"
      aria-label={t("events.detail.rsvp")}
    >
      <div className="mb-3 flex items-center justify-between gap-3">
        <div>
          <h4 className="text-sm font-semibold text-foreground">
            {t("events.detail.rsvp")}
          </h4>
          <p className="text-[11px] text-muted-foreground">
            {t("events.detail.rosterSummary", { count: total })}
          </p>
        </div>
        <span className="rounded-full bg-primary/10 px-2.5 py-1 text-[11px] font-semibold tabular-nums text-primary">
          {yesVoters.length}/{total || 0}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        <RosterColumn
          tone="primary"
          label={t("events.vote.yesLabel")}
          count={yesVoters.length}
          empty={t("events.vote.noYes")}
        >
          {yesVoters.map((v) => (
            <VoterRow key={v.id} name={v.name} tone="primary">
              {canManage && onRemoveVote ? (
                <span className="ml-auto flex shrink-0 items-center gap-1">
                  <RosterAction
                    label={t("events.roster.remove")}
                    tone="muted"
                    disabled={busyMemberId !== null}
                    onClick={() => onRemoveVote(v)}
                  >
                    <UserMinus className="h-3 w-3" />
                  </RosterAction>
                </span>
              ) : null}
            </VoterRow>
          ))}
        </RosterColumn>
        <RosterColumn
          tone="destructive"
          label={t("events.vote.noLabel")}
          count={noVoters.length}
          empty={t("events.vote.noNo")}
        >
          {noVoters.map((v) => (
            <VoterRow key={v.id} name={v.name} tone="destructive">
              {canManage && onRemoveVote ? (
                <span className="ml-auto flex shrink-0 items-center gap-1">
                  <RosterAction
                    label={t("events.roster.remove")}
                    tone="muted"
                    disabled={busyMemberId !== null}
                    onClick={() => onRemoveVote(v)}
                  >
                    <UserMinus className="h-3 w-3" />
                  </RosterAction>
                </span>
              ) : null}
            </VoterRow>
          ))}
        </RosterColumn>
        <RosterColumn
          tone="muted"
          label={t("events.vote.pendingLabel")}
          count={pendingMembers.length}
          empty={t("events.vote.noPending")}
        >
          {pendingMembers.map((m) => (
            <VoterRow key={m.id} name={m.name} tone="muted">
              {canManage && onRecordVote ? (
                <span className="ml-auto flex shrink-0 items-center gap-1">
                  <RosterAction
                    label={t("events.roster.markYes")}
                    tone="primary"
                    disabled={busyMemberId !== null}
                    onClick={() => onRecordVote(m, "yes")}
                  >
                    <Check className="h-3 w-3" />
                  </RosterAction>
                  <RosterAction
                    label={t("events.roster.markNo")}
                    tone="destructive"
                    disabled={busyMemberId !== null}
                    onClick={() => onRecordVote(m, "no")}
                  >
                    <X className="h-3 w-3" />
                  </RosterAction>
                </span>
              ) : null}
            </VoterRow>
          ))}
        </RosterColumn>
      </div>
    </section>
  );
}

function RosterColumn({
  tone,
  label,
  count,
  empty,
  children,
}: {
  tone: RosterTone;
  label: string;
  count: number;
  empty: string;
  children: React.ReactNode;
}) {
  const cfg = TONE[tone];
  const items = Array.isArray(children) ? children : [children];

  return (
    <div className={cn("rounded-lg border p-3", cfg.border, cfg.bg)}>
      <p className={cn("flex items-center justify-between gap-2 text-xs font-semibold", cfg.text)}>
        <span className="flex min-w-0 items-center gap-1.5">
          {cfg.icon}
          <span className="truncate">{label}</span>
        </span>
        <span className="tabular-nums text-foreground">{count}</span>
      </p>
      <ul className="mt-2 max-h-44 space-y-1 overflow-y-auto pr-0.5 text-xs">
        {items.length === 0 || (items.length === 1 && !items[0]) ? (
          <li className="rounded-md bg-background/60 px-2 py-1.5 italic text-muted-foreground">
            {empty}
          </li>
        ) : (
          items
        )}
      </ul>
    </div>
  );
}

function VoterRow({
  name,
  tone,
  children,
}: {
  name: string;
  tone: RosterTone;
  children?: React.ReactNode;
}) {
  return (
    <li className="flex min-w-0 items-center gap-2 rounded-md bg-background/70 px-2 py-1.5">
      <span
        className={cn(
          "inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold text-background",
          TONE[tone].dot,
        )}
      >
        {(name[0] || "?").trim()}
      </span>
      <span className="truncate text-foreground/90">{name}</span>
      {children}
    </li>
  );
}

function RosterAction({
  label,
  tone,
  disabled,
  onClick,
  children,
}: {
  label: string;
  tone: "primary" | "destructive" | "muted";
  disabled: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      className={cn(
        "inline-flex h-5 w-5 items-center justify-center rounded-full border transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-40",
        tone === "primary" && "border-primary/30 text-primary hover:bg-primary/10",
        tone === "destructive" &&
          "border-destructive/30 text-destructive hover:bg-destructive/10",
        tone === "muted" &&
          "border-border text-muted-foreground hover:bg-muted/50",
      )}
    >
      {children}
    </button>
  );
}
