"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  CalendarDays,
  CalendarPlus,
  Check,
  Copy,
  ExternalLink,
  Loader2,
  MapPin,
  Pencil,
  Share2,
  Trash2,
  UserCheck,
  Users,
  Wallet,
  X,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";

import { SidePanel } from "@/components/ui/side-panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { eventApi, shareTokenApi } from "@/lib/api";
import { toIntlLocale } from "@/lib/i18n";
import { useLocale } from "@/lib/locale-context";
import { useDelayedUnmount } from "@/lib/hooks/use-delayed-unmount";
import { cn } from "@/lib/utils";
import type { AppLocale } from "@/lib/i18n";
import type {
  EventDetailResponse,
  EventListResponse,
  EventMemberRosterItem,
  MemberResponse,
} from "@/lib/types";

// ============================================================================
// Types
// ============================================================================

export type EventModalMode = "create" | "view";

interface FormState {
  title: string;
  description: string;
  start_time: string;
  end_time: string;
  location: string;
}

const EMPTY_FORM: FormState = {
  title: "",
  description: "",
  start_time: "",
  end_time: "",
  location: "",
};

// ============================================================================
// Pure helpers (date / form conversion)
// ============================================================================

function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function toIso(local: string): string | null {
  if (!local) return null;
  const d = new Date(local);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

function formFromEvent(ev: EventDetailResponse): FormState {
  return {
    title: ev.title ?? "",
    description: ev.description ?? "",
    start_time: toLocalInput(ev.start_time),
    end_time: toLocalInput(ev.end_time),
    location: ev.location ?? "",
  };
}

// Subtle tinted backgrounds per status, applied to the hero header so the
// status reads at a glance without screaming. Tokens match DayPanel's event
// blocks, raised to alpha-30/40 to sit well on bg-card.
const STATUS_HEADER: Record<EventListResponse["status"], { tint: string }> = {
  open: { tint: "from-primary/15 to-primary/5" },
  voting_closed: { tint: "from-secondary/25 to-secondary/5" },
  converted: { tint: "from-muted/40 to-muted/10" },
  cancelled: { tint: "from-destructive/15 to-destructive/5" },
};

// ============================================================================
// Subcomponents
// ============================================================================

/** Big hero header — eyebrow + title + status pill. Tint matches status. */
function EventModalHero({
  eyebrow,
  title,
  status,
  rightSlot,
  onBack,
  backLabel,
}: {
  eyebrow: string;
  title: string;
  status?: EventListResponse["status"];
  rightSlot?: React.ReactNode;
  onBack?: () => void;
  backLabel?: string;
}) {
  const cfg = status ? STATUS_HEADER[status] : null;
  return (
    <div
      className={cn(
        "relative shrink-0 border-b border-border bg-gradient-to-br",
        cfg?.tint ?? "from-muted/30 to-transparent",
      )}
    >
      <div className="flex items-start gap-2 p-5 pb-4">
        {onBack && (
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            className="h-8 w-8 -ml-2 shrink-0"
            onClick={onBack}
            aria-label={backLabel ?? "Back"}
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
        )}
        <div className="min-w-0 flex-1">
          <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-medium">
            {eyebrow}
          </p>
          <h3 className="font-heading text-xl font-semibold text-foreground mt-1 break-words">
            {title || "—"}
          </h3>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {status && <EventStatusPill status={status} />}
          {rightSlot}
        </div>
      </div>
    </div>
  );
}

/** Compact meta card for view mode — host / time / location / share / cash-out. */
function EventMetaCard({
  ev,
  tenantId,
  intlLocale,
  t,
}: {
  ev: EventDetailResponse;
  tenantId: string;
  intlLocale: string;
  t: (k: string) => string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopyShareLink = async () => {
    try {
      const { share_token } = await shareTokenApi.get(tenantId);
      if (!share_token) {
        toast.error(t("events.subscribe.invalidLink"));
        return;
      }
      const url = `${window.location.origin}/t/${tenantId}/share/events/${ev.id}?share_token=${encodeURIComponent(share_token)}`;
      await navigator.clipboard.writeText(url);
      setCopied(true);
      toast.success(t("events.subscribe.copied"));
      window.setTimeout(() => setCopied(false), 1500);
    } catch (err) {
      console.error(err);
      toast.error(t("events.subscribe.copyFailed"));
    }
  };

  return (
    <div className="rounded-xl border border-border bg-background/60 p-4 space-y-3">
      <MetaRow icon={<Users className="h-3.5 w-3.5" />}>
        <span>
          {t("events.detail.host")}{" "}
          <span className="font-medium text-foreground">
            {ev.created_by_name}
          </span>
        </span>
        <span className="text-muted-foreground">·</span>
        <span>
          {ev.vote_count} {t("events.detail.voters")}
        </span>
      </MetaRow>
      {ev.start_time && (
        <MetaRow icon={<CalendarDays className="h-3.5 w-3.5" />}>
          <span>
            {new Date(ev.start_time).toLocaleString(intlLocale, {
              dateStyle: "medium",
              timeStyle: "short",
            })}
            {ev.end_time
              ? ` – ${new Date(ev.end_time).toLocaleTimeString(intlLocale, {
                  timeStyle: "short",
                })}`
              : ""}
          </span>
        </MetaRow>
      )}
      {ev.location && (
        <MetaRow icon={<MapPin className="h-3.5 w-3.5" />}>
          <span className="truncate">{ev.location}</span>
        </MetaRow>
      )}
      {/* Voting share link — only meaningful while voting is open. Once
          closed/converted/cancelled the URL still works but is no longer
          actionable, so hide it to reduce clutter. */}
      {ev.status === "open" && (
        <MetaRow icon={<Share2 className="h-3.5 w-3.5" />}>
          <button
            type="button"
            onClick={handleCopyShareLink}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline"
          >
            {copied ? (
              <Check className="h-3 w-3" />
            ) : (
              <Copy className="h-3 w-3" />
            )}
            {t("events.subscribe.shareLink")}
          </button>
        </MetaRow>
      )}
      {ev.status === "converted" && ev.cash_out_id && (
        <a
          href={`/t/${tenantId}/finance?cashOut=${ev.cash_out_id}`}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline pt-1"
        >
          <Wallet className="h-3 w-3" />
          {t("events.modal.viewExpense")}
          <ExternalLink className="h-3 w-3" />
        </a>
      )}
      {ev.description && (
        <p className="text-sm text-foreground/90 whitespace-pre-wrap pt-3 mt-1 border-t border-border/60 leading-relaxed">
          {ev.description}
        </p>
      )}
    </div>
  );
}

function MetaRow({
  icon,
  children,
}: {
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start gap-2.5 text-xs text-muted-foreground">
      <span className="mt-0.5 text-muted-foreground shrink-0">{icon}</span>
      <span className="flex items-center gap-2 flex-wrap min-w-0">
        {children}
      </span>
    </div>
  );
}

/** Form fields — title / description / start / end / location. */
function EventFormFields({
  form,
  setForm,
  readOnly,
  isMutating,
  error,
  t,
}: {
  form: FormState;
  setForm: (next: FormState) => void;
  readOnly: boolean;
  isMutating: boolean;
  error: string | null;
  t: (k: string) => string;
}) {
  return (
    <div className="rounded-xl border border-border bg-background/60 p-4 space-y-4">
      <div className="space-y-1.5">
        <Label
          htmlFor="ev-title"
          className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
        >
          {t("events.form.title")}
          {!readOnly && " *"}
        </Label>
        <Input
          id="ev-title"
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          disabled={readOnly || isMutating}
          required
          maxLength={200}
          className="bg-background h-10"
        />
      </div>

      {!readOnly && (
        <div className="space-y-1.5">
          <Label
            htmlFor="ev-desc"
            className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
          >
            {t("events.form.description")}
          </Label>
          <Textarea
            id="ev-desc"
            value={form.description}
            onChange={(e) =>
              setForm({ ...form, description: e.target.value })
            }
            disabled={isMutating}
            rows={3}
            className="bg-background text-sm resize-none"
            placeholder="—"
          />
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label
            htmlFor="ev-start"
            className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
          >
            {t("events.form.startTime")}
          </Label>
          <Input
            id="ev-start"
            type="datetime-local"
            value={form.start_time}
            onChange={(e) =>
              setForm({ ...form, start_time: e.target.value })
            }
            disabled={readOnly || isMutating}
            className="bg-background h-10 text-sm tabular-nums"
          />
        </div>
        <div className="space-y-1.5">
          <Label
            htmlFor="ev-end"
            className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
          >
            {t("events.form.endTime")}
          </Label>
          <Input
            id="ev-end"
            type="datetime-local"
            value={form.end_time}
            onChange={(e) => setForm({ ...form, end_time: e.target.value })}
            disabled={readOnly || isMutating}
            className="bg-background h-10 text-sm tabular-nums"
          />
        </div>
      </div>

      <div className="space-y-1.5">
        <Label
          htmlFor="ev-loc"
          className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
        >
          {t("events.form.location")}
        </Label>
        <Input
          id="ev-loc"
          value={form.location}
          onChange={(e) => setForm({ ...form, location: e.target.value })}
          disabled={readOnly || isMutating}
          maxLength={200}
          className="bg-background h-10"
        />
      </div>

      {error && (
        <p
          className="text-sm text-destructive bg-destructive/10 border border-destructive/20 rounded-md px-3 py-2"
          role="alert"
        >
          {error}
        </p>
      )}
    </div>
  );
}

/** 3-column voter breakdown: yes / no / pending. */
function EventVoterBreakdown({
  yesVoters,
  noVoters,
  pendingMembers,
  t,
}: {
  yesVoters: { id: string; name: string; kind?: string }[];
  noVoters: { id: string; name: string; kind?: string }[];
  pendingMembers: { id: string; name: string; isGhost: boolean }[];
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
            <VoterRow key={v.id} name={v.name} ghost={v.kind === "ghost"} />
          ))}
        </RosterColumn>
        <RosterColumn
          tone="destructive"
          label={t("events.vote.noLabel")}
          count={noVoters.length}
          empty="—"
        >
          {noVoters.map((v) => (
            <VoterRow key={v.id} name={v.name} ghost={v.kind === "ghost"} />
          ))}
        </RosterColumn>
        <RosterColumn
          tone="muted"
          label={t("events.vote.pendingLabel")}
          count={pendingMembers.length}
          empty="—"
        >
          {pendingMembers.map((m) => (
            <VoterRow
              key={m.id}
              name={m.name}
              ghost={m.isGhost}
            />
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

function VoterRow({ name, ghost }: { name: string; ghost?: boolean }) {
  return (
    <li className="flex items-center gap-1.5 truncate text-foreground/85">
      <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-muted text-[9px] font-semibold text-muted-foreground uppercase">
        {(name[0] || "?").trim()}
      </span>
      <span className="truncate">{name}</span>
      {ghost && (
        <span className="text-[9px] text-muted-foreground">(guest)</span>
      )}
    </li>
  );
}

/** Action button bar — voting / management actions in view mode. */
function EventActionBar({
  event,
  myVote,
  isMutating,
  isOpen,
  isVotingClosed,
  canManage,
  acting,
  onVote,
  onCloseVoting,
  onConvert,
  onEdit,
  onDelete,
  t,
}: {
  event: EventDetailResponse;
  myVote?: { vote_kind: "yes" | "no" };
  isMutating: boolean;
  isOpen: boolean;
  isVotingClosed: boolean;
  canManage: boolean;
  acting: boolean;
  onVote: (kind: "yes" | "no") => void;
  onCloseVoting: () => void;
  onConvert: () => void;
  onEdit: () => void;
  onDelete: () => void;
  t: (k: string) => string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {isOpen && (
        <>
          <Button
            type="button"
            variant={myVote?.vote_kind === "yes" ? "default" : "outline"}
            onClick={() => onVote("yes")}
            disabled={isMutating}
            size="sm"
            className="h-9"
          >
            {acting && myVote?.vote_kind === "yes" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : myVote?.vote_kind === "yes" ? (
              <Check className="mr-1.5 h-3.5 w-3.5" />
            ) : (
              <UserCheck className="mr-1.5 h-3.5 w-3.5" />
            )}
            {t("events.vote.join")}
          </Button>
          <Button
            type="button"
            variant={myVote?.vote_kind === "no" ? "default" : "outline"}
            onClick={() => onVote("no")}
            disabled={isMutating}
            size="sm"
            className="h-9"
          >
            {acting && myVote?.vote_kind === "no" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : myVote?.vote_kind === "no" ? (
              <X className="mr-1.5 h-3.5 w-3.5" />
            ) : (
              <XCircle className="mr-1.5 h-3.5 w-3.5" />
            )}
            {t("events.vote.decline")}
          </Button>
        </>
      )}
      {canManage && isOpen && (
        <Button
          type="button"
          variant="outline"
          onClick={onCloseVoting}
          disabled={isMutating}
          size="sm"
          className="h-9"
        >
          {t("events.detail.closeVoting")}
        </Button>
      )}
      {canManage && isVotingClosed && (
        <Button
          type="button"
          onClick={onConvert}
          disabled={isMutating}
          size="sm"
          className="h-9"
        >
          <Wallet className="mr-1.5 h-3.5 w-3.5" />
          {t("events.detail.convert")}
        </Button>
      )}
      {canManage && (
        <>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-9"
            onClick={onEdit}
          >
            <Pencil className="mr-1.5 h-3.5 w-3.5" />
            {t("events.modal.edit")}
          </Button>
          <Button
            type="button"
            variant="ghost"
            onClick={onDelete}
            disabled={isMutating}
            size="sm"
            className="h-9 text-destructive hover:text-destructive hover:bg-destructive/10 ml-auto"
          >
            <Trash2 className="mr-1.5 h-3.5 w-3.5" />
            {t("events.detail.delete")}
          </Button>
        </>
      )}
    </div>
  );
}

// ============================================================================
// Main component
// ============================================================================

interface Props {
  open: boolean;
  mode: EventModalMode;
  tenantId: string;
  event: EventDetailResponse | null;
  prefillDate?: Date | null;
  prefillEnd?: Date | null;
  currentMember: MemberResponse | null;
  memberLookup?: Record<string, MemberResponse>;
  locale: AppLocale;
  onChanged: () => void;
  onClose: () => void;
  /** Optional back action — restores the day panel the user came from. */
  onBack?: () => void;
  onRequestConvert: (eventId: string) => void;
}

export function EventModal({
  open,
  mode,
  tenantId,
  event,
  prefillDate,
  prefillEnd,
  currentMember,
  memberLookup,
  locale,
  onChanged,
  onClose,
  onBack,
  onRequestConvert,
}: Props) {
  const { t } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [acting, setActing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [roster, setRoster] = useState<EventMemberRosterItem[]>([]);

  const prefillDateIso = prefillDate?.toISOString();
  const prefillEndIso = prefillEnd?.toISOString();
  const eventId = event?.id;
  const eventRef = useRef(event);
  useEffect(() => {
    eventRef.current = event;
  }, [event]);
  useEffect(() => {
    if (!open) return;
    setError(null);
    if (mode === "view" && eventRef.current) {
      setEditing(false);
      setForm(formFromEvent(eventRef.current));
    } else {
      setEditing(true);
      const local = prefillDateIso ? toLocalInput(prefillDateIso) : "";
      const endLocal = prefillEndIso ? toLocalInput(prefillEndIso) : "";
      setForm({ ...EMPTY_FORM, start_time: local, end_time: endLocal });
    }
    // eventRef carries latest event without triggering re-runs.
  }, [open, mode, eventId, prefillDateIso, prefillEndIso]);

  useEffect(() => {
    if (!open || mode !== "view" || !eventRef.current) {
      setRoster([]);
      return;
    }
    const current = eventRef.current;
    let cancelled = false;
    eventApi
      .listMembers(tenantId, current.id)
      .then((resp) => {
        if (cancelled) return;
        setRoster(resp.members ?? []);
      })
      .catch(() => {
        if (cancelled) return;
        setRoster([]);
      });
    return () => {
      cancelled = true;
    };
  }, [open, mode, tenantId, eventId]);

  // Permission gates
  const isHost = !!(
    event &&
    currentMember &&
    event.created_by_name === currentMember.name
  );
  const isAdmin = !!(
    currentMember &&
    (currentMember.role === "admin" ||
      currentMember.role === "owner" ||
      currentMember.role === "tenant_admin")
  );
  const canManage = isHost || isAdmin;
  const isOpen = event?.status === "open";
  const isVotingClosed = event?.status === "voting_closed";

  const keepMounted = useDelayedUnmount(open);
  if (!keepMounted) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.title.trim()) {
      setError(t("events.form.title") + " required");
      return;
    }
    const startIso = toIso(form.start_time);
    const endIso = toIso(form.end_time);
    if (form.start_time && !startIso) {
      setError("Invalid start time");
      return;
    }
    if (form.end_time && !endIso) {
      setError("Invalid end time");
      return;
    }
    if (
      startIso &&
      endIso &&
      new Date(endIso).getTime() < new Date(startIso).getTime()
    ) {
      setError(t("events.form.endBeforeStart"));
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "create" || (mode === "view" && editing)) {
        const payload = {
          title: form.title.trim(),
          description: form.description.trim() || null,
          start_time: startIso,
          end_time: endIso,
          location: form.location.trim() || null,
        };
        if (mode === "create") {
          await eventApi.create(tenantId, payload);
          toast.success(t("events.modal.created"));
        } else if (event) {
          await eventApi.update(tenantId, event.id, payload);
          toast.success(t("events.modal.updated"));
        }
      }
      onChanged();
      onClose();
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.saveFailed"));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!event) return;
    if (!window.confirm(t("events.detail.deleteConfirm"))) return;
    setActing(true);
    try {
      await eventApi.delete(tenantId, event.id);
      toast.success(t("events.modal.deleted"));
      onChanged();
      onClose();
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.deleteFailed"));
    } finally {
      setActing(false);
    }
  };

  const handleCloseVoting = async () => {
    if (!event) return;
    setActing(true);
    try {
      await eventApi.closeVoting(tenantId, event.id);
      toast.success(t("events.detail.closeSuccess"));
      onChanged();
      onClose();
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
    } finally {
      setActing(false);
    }
  };

  const handleCastVote = async (voteKind: "yes" | "no") => {
    if (!event) return;
    setActing(true);
    try {
      const mine = event.votes.find(
        (v) => v.voter_member_id === currentMember?.id,
      );
      if (mine?.vote_kind === voteKind) {
        await eventApi.unvote(tenantId, event.id);
      } else {
        await eventApi.vote(tenantId, event.id, voteKind);
      }
      toast.success(
        voteKind === "yes"
          ? t("events.vote.joined")
          : t("events.vote.declined"),
      );
      onChanged();
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
    } finally {
      setActing(false);
    }
  };

  const myVote = event?.votes.find(
    (v) => v.voter_member_id === currentMember?.id,
  );
  const yesVoters = (event?.votes ?? []).filter((v) => v.vote_kind === "yes");
  const noVoters = (event?.votes ?? []).filter((v) => v.vote_kind === "no");

  let pendingMembers: Array<{ id: string; name: string; isGhost: boolean }> = [];
  if (roster.length > 0) {
    pendingMembers = roster
      .filter((r) => r.vote_kind === null)
      .map((r) => ({ id: r.member_id, name: r.name, isGhost: r.is_ghost }));
  } else if (memberLookup) {
    const votedMemberIds = new Set(
      (event?.votes ?? []).map((v) => v.voter_member_id),
    );
    pendingMembers = Object.values(memberLookup)
      .filter((m) => !votedMemberIds.has(m.id))
      .map((m) => ({ id: m.id, name: m.name, isGhost: m.user_id === null }));
  }

  const readOnly = mode === "view" && !editing;
  const isMutating = submitting || acting;

  // Hero label / title
  let eyebrow: string;
  let titleText: string;
  let showStatusInHero: EventListResponse["status"] | undefined;
  if (mode === "create") {
    eyebrow = t("events.dayPanel.heading");
    titleText = t("events.modal.createTitle");
  } else if (editing) {
    eyebrow = t("events.dayPanel.heading");
    titleText = t("events.modal.editTitle");
  } else {
    eyebrow = t("events.dayPanel.heading");
    titleText = event?.title ?? "";
    showStatusInHero = event?.status;
  }

  return (
    <SidePanel
      open={open}
      onClose={onClose}
      showBackdrop
      ariaLabel={titleText}
      className="overflow-hidden"
    >
      <div className="flex flex-col h-full max-h-screen">
        <EventModalHero
          eyebrow={eyebrow}
          title={titleText}
          status={showStatusInHero}
          onBack={onBack}
          backLabel={t("common.goBack")}
          rightSlot={
            mode === "view" && !editing && event && canManage ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-8"
                onClick={() => setEditing(true)}
              >
                <Pencil className="mr-1.5 h-3.5 w-3.5" />
                {t("events.modal.edit")}
              </Button>
            ) : undefined
          }
        />

        <form
          onSubmit={submit}
          className="flex flex-col flex-1 min-h-0"
        >
          <div className="flex-1 overflow-y-auto p-5 lg:p-6">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
              {/* Left column — meta (view) or form (create/edit) */}
              <div className="lg:col-span-2 space-y-5">
                {mode === "view" && event && !editing ? (
                  <EventMetaCard
                    ev={event}
                    tenantId={tenantId}
                    intlLocale={intlLocale}
                    t={t}
                  />
                ) : (
                  <EventFormFields
                    form={form}
                    setForm={setForm}
                    readOnly={readOnly}
                    isMutating={isMutating}
                    error={error}
                    t={t}
                  />
                )}
              </div>

              {/* Right column — voter breakdown (view) or guidance (create/edit) */}
              <div className="lg:col-span-1 space-y-5">
                {mode === "view" && event && !editing && isOpen ? (
                  <EventVoterBreakdown
                    yesVoters={yesVoters.map((v) => ({
                      id: v.id,
                      name: v.voter_name_snapshot,
                      kind: v.voter_kind,
                    }))}
                    noVoters={noVoters.map((v) => ({
                      id: v.id,
                      name: v.voter_name_snapshot,
                      kind: v.voter_kind,
                    }))}
                    pendingMembers={pendingMembers}
                    t={t}
                  />
                ) : (
                  <div className="rounded-xl border border-dashed border-border bg-background/40 p-4 text-xs text-muted-foreground space-y-2">
                    <p className="font-semibold uppercase tracking-wider text-foreground/70 text-[10px]">
                      {t("events.form.tipsTitle") ?? "Events"}
                    </p>
                    <p>
                      {t("events.form.tipsBody") ??
                        "Ngày, giờ và địa điểm đều không bắt buộc — bạn có thể bổ sung sau."}
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Sticky footer */}
          <div className="shrink-0 border-t border-border bg-card/95 supports-[backdrop-filter]:bg-card/70 supports-[backdrop-filter]:backdrop-blur-md">
            {mode === "view" && event && !editing ? (
              <div className="px-5 lg:px-6 py-3">
                <EventActionBar
                  event={event}
                  myVote={myVote}
                  isMutating={isMutating}
                  isOpen={isOpen}
                  isVotingClosed={isVotingClosed}
                  canManage={canManage}
                  acting={acting}
                  onVote={handleCastVote}
                  onCloseVoting={handleCloseVoting}
                  onConvert={() => onRequestConvert(event.id)}
                  onEdit={() => setEditing(true)}
                  onDelete={handleDelete}
                  t={t}
                />
              </div>
            ) : (
              <div className="flex items-center justify-end gap-2 px-5 lg:px-6 py-3">
                {mode === "view" && (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => setEditing(false)}
                    disabled={isMutating}
                    size="sm"
                    className="h-9 mr-auto"
                  >
                    {t("common.cancel")}
                  </Button>
                )}
                <Button
                  type="button"
                  variant="ghost"
                  onClick={onClose}
                  disabled={isMutating}
                  size="sm"
                  className="h-9"
                >
                  {t("common.cancel")}
                </Button>
                <Button
                  type="submit"
                  disabled={isMutating}
                  size="sm"
                  className="h-9 px-4"
                >
                  {submitting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : mode === "create" ? (
                    <>
                      <CalendarPlus className="mr-1.5 h-3.5 w-3.5" />
                      {t("events.form.submitCreate")}
                    </>
                  ) : (
                    t("events.form.submitUpdate")
                  )}
                </Button>
              </div>
            )}
          </div>
        </form>
      </div>
    </SidePanel>
  );
}
