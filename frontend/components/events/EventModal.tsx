"use client";

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import gsap from "gsap";
import {
  CalendarDays,
  CalendarPlus,
  ExternalLink,
  Loader2,
  MapPin,
  Trash2,
  UserCheck,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { eventApi } from "@/lib/api";
import { toIntlLocale } from "@/lib/i18n";
import { useLocale } from "@/lib/locale-context";
import type { AppLocale } from "@/lib/i18n";
import type { EventDetailResponse, MemberResponse } from "@/lib/types";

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

interface Props {
  open: boolean;
  mode: EventModalMode;
  tenantId: string;
  event: EventDetailResponse | null;
  prefillDate?: Date | null;
  currentMember: MemberResponse | null;
  locale: AppLocale;
  onChanged: () => void;
  onClose: () => void;
  onRequestConvert: (eventId: string) => void;
}

export function EventModal({
  open,
  mode,
  tenantId,
  event,
  prefillDate,
  currentMember,
  locale,
  onChanged,
  onClose,
  onRequestConvert,
}: Props) {
  const { t } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const panelRef = useRef<HTMLDivElement>(null);

  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [acting, setActing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Reset state when sheet opens / mode changes.
  useEffect(() => {
    if (!open) return;
    setError(null);
    if (mode === "view" && event) {
      setEditing(false);
      setForm(formFromEvent(event));
    } else {
      setEditing(true);
      const local = prefillDate ? toLocalInput(prefillDate.toISOString()) : "";
      setForm({ ...EMPTY_FORM, start_time: local });
    }
  }, [open, mode, event?.id, prefillDate?.toISOString()]);

  // Slide-in animation matching DayPanel.
  useEffect(() => {
    const el = panelRef.current;
    if (!el || !open) return;
    const ctx = gsap.context(() => {
      gsap.from(el, {
        x: 24,
        opacity: 0,
        duration: 0.25,
        ease: "power2.out",
      });
    }, el);
    return () => ctx.revert();
  }, [open, mode, event?.id]);

  // Permission gates
  const isHost = !!(event && currentMember && event.created_by_name === currentMember.name);
  const isAdmin = !!(
    currentMember &&
    (currentMember.role === "admin" ||
      currentMember.role === "owner" ||
      currentMember.role === "tenant_admin")
  );
  const canManage = isHost || isAdmin;
  const isOpen = event?.status === "open";
  const isVotingClosed = event?.status === "voting_closed";

  if (!open) return null;
  if (typeof document === "undefined") return null;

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

  const handleToggleVote = async () => {
    if (!event) return;
    setActing(true);
    try {
      if (event.is_joined) {
        await eventApi.unvote(tenantId, event.id);
      } else {
        await eventApi.vote(tenantId, event.id);
      }
      toast.success(
        event.is_joined
          ? t("events.modal.retracted")
          : t("events.modal.joined"),
      );
      onChanged();
      onClose();
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
    } finally {
      setActing(false);
    }
  };

  const readOnly = mode === "view" && !editing;
  const isMutating = submitting || acting;

  // Header label + main text (matches DayPanel: uppercase eyebrow + bold title).
  let eyebrow: string;
  let titleText: string;
  if (mode === "create") {
    eyebrow = t("events.dayPanel.heading");
    titleText = t("events.modal.createTitle");
  } else if (editing) {
    eyebrow = t("events.dayPanel.heading");
    titleText = t("events.modal.editTitle");
  } else {
    eyebrow = t("events.dayPanel.heading");
    titleText = event?.title ?? "";
  }

  const panel = (
    <>
      {/* Mobile backdrop (matches DayPanel behaviour). */}
      <button
        type="button"
        aria-label={t("common.cancel")}
        onClick={onClose}
        className="md:hidden fixed inset-0 z-40 bg-black/40 backdrop-blur-sm animate-in fade-in"
      />
      <aside
        ref={panelRef}
        className={cn(
          "fixed z-[60] bg-card border-border shadow-xl",
          // Mobile: bottom sheet
          "inset-x-0 bottom-0 max-h-[85vh] rounded-t-2xl border-t",
          "flex flex-col",
          // Desktop: right side panel — same width as DayPanel (360px)
          "md:inset-y-0 md:right-0 md:left-auto md:top-0 md:bottom-0 md:w-[360px] md:max-h-none md:rounded-none md:rounded-l-2xl md:border-l md:border-t-0",
        )}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-2 p-4 border-b border-border">
          <div className="min-w-0 flex-1">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">
              {eyebrow}
            </p>
            <h3 className="text-base font-semibold capitalize truncate flex items-center gap-2">
              <span className="truncate">{titleText}</span>
              {mode === "view" && !editing && event && (
                <EventStatusPill status={event.status} />
              )}
            </h3>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="h-8 w-8 shrink-0"
            onClick={onClose}
            aria-label={t("common.cancel")}
            disabled={isMutating}
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <form
          onSubmit={submit}
          className="flex flex-col flex-1 min-h-0"
        >
          {/* Scrollable body */}
          <div className="flex-1 overflow-y-auto p-3 space-y-2">
            {/* Meta card (view mode) — same card aesthetic as DayPanel events */}
            {mode === "view" && event && !editing && (
              <div className="rounded-lg border border-border bg-background p-3 space-y-2">
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Users className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">
                    {t("events.detail.host")} {event.created_by_name} ·{" "}
                    {event.vote_count} {t("events.detail.voters")}
                  </span>
                </div>
                {event.start_time && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <CalendarDays className="h-3.5 w-3.5 shrink-0" />
                    <span>
                      {new Date(event.start_time).toLocaleString(intlLocale, {
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}
                      {event.end_time
                        ? ` – ${new Date(event.end_time).toLocaleTimeString(
                            intlLocale,
                            { timeStyle: "short" },
                          )}`
                        : ""}
                    </span>
                  </div>
                )}
                {event.location && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <MapPin className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{event.location}</span>
                  </div>
                )}
                {event.status === "converted" && event.cash_out_id && (
                  <a
                    href={`/t/${tenantId}/finance?cashOut=${event.cash_out_id}`}
                    className="inline-flex items-center gap-1.5 text-xs text-primary hover:underline"
                  >
                    <ExternalLink className="h-3 w-3" />
                    {t("events.modal.viewExpense")}
                  </a>
                )}
                {event.description && (
                  <p className="text-sm text-foreground/90 whitespace-pre-wrap pt-1 border-t border-border/60">
                    {event.description}
                  </p>
                )}
              </div>
            )}

            {/* Form fields — rendered as compact card rows */}
            <div className="rounded-lg border border-border bg-background p-3 space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="ev-title" className="text-xs text-muted-foreground">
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
                  className="bg-background h-9"
                />
              </div>

              {!readOnly && (
                <div className="space-y-1.5">
                  <Label htmlFor="ev-desc" className="text-xs text-muted-foreground">
                    {t("events.form.description")}
                  </Label>
                  <Textarea
                    id="ev-desc"
                    value={form.description}
                    onChange={(e) =>
                      setForm({ ...form, description: e.target.value })
                    }
                    disabled={isMutating}
                    rows={2}
                    className="bg-background text-sm"
                  />
                </div>
              )}

              <div className="grid grid-cols-2 gap-2">
                <div className="space-y-1.5">
                  <Label htmlFor="ev-start" className="text-xs text-muted-foreground">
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
                    className="bg-background h-9 text-xs"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ev-end" className="text-xs text-muted-foreground">
                    {t("events.form.endTime")}
                  </Label>
                  <Input
                    id="ev-end"
                    type="datetime-local"
                    value={form.end_time}
                    onChange={(e) =>
                      setForm({ ...form, end_time: e.target.value })
                    }
                    disabled={readOnly || isMutating}
                    className="bg-background h-9 text-xs"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="ev-loc" className="text-xs text-muted-foreground">
                  {t("events.form.location")}
                </Label>
                <Input
                  id="ev-loc"
                  value={form.location}
                  onChange={(e) => setForm({ ...form, location: e.target.value })}
                  disabled={readOnly || isMutating}
                  maxLength={200}
                  className="bg-background h-9"
                />
              </div>

              {error && (
                <p className="text-sm text-destructive" role="alert">
                  {error}
                </p>
              )}
            </div>
          </div>

          {/* Footer actions */}
          <div className="border-t border-border p-3 space-y-2">
            {/* View-mode actions */}
            {mode === "view" && event && !editing && (
              <div className="flex flex-wrap items-center gap-2">
                {isOpen && (
                  <Button
                    type="button"
                    variant={event.is_joined ? "outline" : "default"}
                    onClick={handleToggleVote}
                    disabled={isMutating}
                    size="sm"
                    className="h-8"
                  >
                    {acting ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : event.is_joined ? (
                      <XCircle className="mr-1.5 h-3.5 w-3.5" />
                    ) : (
                      <UserCheck className="mr-1.5 h-3.5 w-3.5" />
                    )}
                    {event.is_joined
                      ? t("events.vote.retract")
                      : t("events.vote.join")}
                  </Button>
                )}
                {canManage && isOpen && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={handleCloseVoting}
                    disabled={isMutating}
                    size="sm"
                    className="h-8"
                  >
                    {t("events.detail.closeVoting")}
                  </Button>
                )}
                {canManage && isVotingClosed && (
                  <Button
                    type="button"
                    onClick={() => onRequestConvert(event.id)}
                    disabled={isMutating}
                    size="sm"
                    className="h-8"
                  >
                    {t("events.detail.convert")}
                  </Button>
                )}
                {canManage && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8"
                    onClick={() => setEditing(true)}
                  >
                    {t("events.modal.edit")}
                  </Button>
                )}
                {canManage && (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={handleDelete}
                    disabled={isMutating}
                    size="sm"
                    className="h-8 text-destructive hover:text-destructive ml-auto"
                  >
                    <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                    {t("events.detail.delete")}
                  </Button>
                )}
              </div>
            )}

            {/* Cancel / Save row */}
            <div className="flex items-center gap-2 justify-end pt-1">
              <Button
                type="button"
                variant="ghost"
                onClick={onClose}
                disabled={isMutating}
                size="sm"
                className="h-8"
              >
                {t("common.cancel")}
              </Button>
              {!readOnly && (
                <Button
                  type="submit"
                  disabled={isMutating}
                  size="sm"
                  className="h-8"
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
              )}
            </div>
          </div>
        </form>
      </aside>
    </>
  );

  return createPortal(panel, document.body);
}
