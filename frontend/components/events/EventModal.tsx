"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { SidePanel } from "@/components/members/ui/side-panel";
import { useDelayedUnmount } from "@/components/events/hooks/use-delayed-unmount";
import type { AppLocale } from "@/lib/i18n";
import { isStaffRole } from "@/lib/helpers/roles";
import { eventApi } from "@/components/events/api/event";
import { toIntlLocale } from "@/lib/i18n";
import { useLocale } from "@/components/members/context/locale-context";
import type {
  EventDetailResponse,
  EventListResponse,
  EventMemberRosterItem,
} from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import { EventModalHero } from "./parts/EventModalHero";
import { EventModalFormBody } from "./parts/EventModalFormBody";
import { EventModalFooter } from "./parts/EventModalFooter";
import {
  EMPTY_EVENT_FORM,
  type EventFormState,
} from "./parts/event-modal-types";
import { formFromEvent, toLocalInput } from "./parts/event-modal-helpers";
import {
  castEventVote,
  closeEventVoting,
  deleteEventModal,
  notifyEventModal,
  submitEventModal,
  type EventModalActionDeps,
} from "./parts/event-modal-actions";

// ============================================================================
// Types
// ============================================================================

export type EventModalMode = "create" | "view";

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
  currentMember: Pick<MemberResponse, "id" | "name" | "role"> | null;
  memberLookup?: Record<string, MemberResponse>;
  /** False for PIN-only ghosts who cannot call the authenticated RSVP route. */
  canRsvp?: boolean;
  onOpenExpense?: (cashOutId: string) => void;
  locale: AppLocale;
  onChanged: () => void;
  onRefreshEvent: () => Promise<void>;
  onClose: () => void;
  /** Optional back action — restores the day panel the user came from. */
  onBack?: () => void;
  onRequestConvert: (event: EventDetailResponse) => void;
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
  canRsvp = true,
  onOpenExpense,
  locale,
  onChanged,
  onRefreshEvent,
  onClose,
  onBack,
  onRequestConvert,
}: Props) {
  const { t } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<EventFormState>(EMPTY_EVENT_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [acting, setActing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [roster, setRoster] = useState<EventMemberRosterItem[]>([]);
  const [busyMemberId, setBusyMemberId] = useState<string | null>(null);
  const [rosterRefreshKey, setRosterRefreshKey] = useState(0);

  const prefillDateIso = prefillDate?.toISOString();
  const prefillEndIso = prefillEnd?.toISOString();
  const eventId = event?.id;
  const eventRef = useRef(event);
  useEffect(() => {
    eventRef.current = event;
  }, [event]);
  useEffect(() => {
    if (!open) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setError(null);
    if (mode === "view" && eventRef.current) {
      setEditing(false);
      setForm(formFromEvent(eventRef.current));
    } else {
      setEditing(true);
      const local = prefillDateIso ? toLocalInput(prefillDateIso) : "";
      const endLocal = prefillEndIso ? toLocalInput(prefillEndIso) : "";
      setForm({ ...EMPTY_EVENT_FORM, start_time: local, end_time: endLocal });
    }
    // eventRef carries latest event without triggering re-runs.
  }, [open, mode, eventId, prefillDateIso, prefillEndIso]);

  useEffect(() => {
    if (!open || mode !== "view" || !eventRef.current) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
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
  }, [open, mode, tenantId, eventId, rosterRefreshKey]);

  // Permission gates. The creator id is authoritative; the name fallback
  // keeps older cached detail payloads usable during a rolling deploy.
  const isHost = !!(
    event &&
    currentMember &&
    (event.created_by_member_id === currentMember.id ||
      (!event.created_by_member_id &&
        event.created_by_name === currentMember.name))
  );
  const isAdmin = !!(
    currentMember && isStaffRole(currentMember.role)
  );
  const canManage = isHost || isAdmin;
  const isOpen = event?.status === "open";
  const isConverted = event?.status === "converted";
  const canCreateExpense =
    event?.status === "open" || event?.status === "voting_closed";

  const keepMounted = useDelayedUnmount(open);
  if (!keepMounted) return null;

  const actionDeps: EventModalActionDeps = {
    tenantId,
    mode,
    event,
    form,
    editing,
    currentMemberId: currentMember?.id,
    t,
    onChanged,
    onRefreshEvent,
    onClose,
    setError,
    setSubmitting,
    setActing,
  };

  const submit = async (e: React.FormEvent) => {
    await submitEventModal(actionDeps, e);
  };

  const handleDelete = async () => {
    await deleteEventModal(actionDeps);
  };

  const handleCloseVoting = async () => {
    await closeEventVoting(actionDeps);
  };

  const handleNotify = async () => {
    await notifyEventModal(actionDeps);
  };

  const handleCreateExpense = async () => {
    if (!event) return;
    if (isOpen && !window.confirm(t("events.detail.convertConfirm"))) return;
    setActing(true);
    try {
      const latest = isOpen
        ? await eventApi.closeVoting(tenantId, event.id)
        : await eventApi.get(tenantId, event.id);
      await onRefreshEvent();
      onChanged();
      setActing(false);
      onRequestConvert(latest);
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
      setActing(false);
    }
  };

  const handleCastVote = async (voteKind: "yes" | "no") => {
    await castEventVote(actionDeps, voteKind);
  };

  const handleRecordMemberVote = async (
    target: { id: string; name: string },
    voteKind: "yes" | "no",
  ) => {
    if (!event) return;
    setBusyMemberId(target.id);
    try {
      await eventApi.setMemberVote(tenantId, event.id, target.id, voteKind);
      await onRefreshEvent();
      onChanged();
      setRosterRefreshKey((key) => key + 1);
      toast.success(t("events.roster.recorded", { name: target.name }));
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
    } finally {
      setBusyMemberId(null);
    }
  };

  const handleRemoveMemberVote = async (target: {
    id: string;
    name: string;
  }) => {
    if (!event) return;
    setBusyMemberId(target.id);
    try {
      await eventApi.removeMemberVote(tenantId, event.id, target.id);
      await onRefreshEvent();
      onChanged();
      setRosterRefreshKey((key) => key + 1);
      toast.success(t("events.roster.removed", { name: target.name }));
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
    } finally {
      setBusyMemberId(null);
    }
  };

  const myVote = event?.votes.find(
    (v) => v.voter_member_id === currentMember?.id,
  );
  const yesVoters = (event?.votes ?? []).filter((v) => v.vote_kind === "yes");
  const noVoters = (event?.votes ?? []).filter((v) => v.vote_kind === "no");

  let pendingMembers: Array<{ id: string; name: string }> = [];
  if (roster.length > 0) {
    const votedMemberIds = new Set(
      (event?.votes ?? []).map((v) => v.voter_member_id),
    );
    pendingMembers = roster
      .filter((r) => !votedMemberIds.has(r.member_id))
      .map((r) => ({ id: r.member_id, name: r.name }));
  } else if (memberLookup) {
    const votedMemberIds = new Set(
      (event?.votes ?? []).map((v) => v.voter_member_id),
    );
    pendingMembers = Object.values(memberLookup)
      .filter((m) => !votedMemberIds.has(m.id))
      .map((m) => ({ id: m.id, name: m.name }));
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
      <div className="flex min-h-0 flex-1 flex-col">
        <EventModalHero
          eyebrow={eyebrow}
          title={titleText}
          status={showStatusInHero}
          onBack={onBack}
          backLabel={t("common.goBack")}
        />

        <form
          onSubmit={submit}
          className="flex flex-col flex-1 min-h-0"
        >
          <EventModalFormBody
            mode={mode}
            event={event}
            editing={editing}
            tenantId={tenantId}
            intlLocale={intlLocale}
            form={form}
            setForm={setForm}
            readOnly={readOnly}
            isMutating={isMutating}
            error={error}
            yesVoters={yesVoters.map((v) => ({
              // The breakdown keys roster actions by member, not by vote row.
              id: v.voter_member_id,
              name: v.voter_name_snapshot,
            }))}
            noVoters={noVoters.map((v) => ({
              id: v.voter_member_id,
              name: v.voter_name_snapshot,
            }))}
            pendingMembers={pendingMembers}
            currentMember={currentMember}
            members={memberLookup ? Object.values(memberLookup) : []}
            canManageRoster={isAdmin && isOpen}
            busyMemberId={busyMemberId}
            onRecordVote={handleRecordMemberVote}
            onRemoveVote={handleRemoveMemberVote}
            onChanged={onChanged}
            onOpenExpense={onOpenExpense}
            t={t}
          />

          <EventModalFooter
            mode={mode}
            event={event}
            editing={editing}
            submitting={submitting}
            isMutating={isMutating}
            isOpen={isOpen}
            isConverted={isConverted}
            canManage={canManage}
            canCreateExpense={canCreateExpense}
            canRsvp={canRsvp}
            acting={acting}
            myVote={myVote}
            onVote={handleCastVote}
            onCloseVoting={handleCloseVoting}
            onConvert={handleCreateExpense}
            onEdit={() => setEditing(true)}
            onDelete={handleDelete}
            onNotify={handleNotify}
            onCancelEdit={() => setEditing(false)}
            onClose={onClose}
            t={t}
          />
        </form>
      </div>
    </SidePanel>
  );
}
