import { toast } from "sonner";
import { eventApi } from "@/components/events/api/event";
import type { EventDetailResponse } from "@/components/events/types/event";
import type { EventFormState } from "./event-modal-types";
import { toIso } from "./event-modal-helpers";

export type EventTranslator = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

/** Everything the event modal actions need from the owning component. */
export interface EventModalActionDeps {
  tenantId: string;
  mode: "create" | "view";
  event: EventDetailResponse | null;
  form: EventFormState;
  editing: boolean;
  currentMemberId?: string;
  t: EventTranslator;
  onChanged: () => void;
  onRefreshEvent: () => Promise<void>;
  onClose: () => void;
  setError: (error: string | null) => void;
  setSubmitting: (submitting: boolean) => void;
  setActing: (acting: boolean) => void;
}

/**
 * Validates the modal form and saves the event. Returns nothing; the caller
 * owns the submitting/acting flags and the error state.
 */
export async function submitEventModal(
  deps: EventModalActionDeps,
  e: React.FormEvent,
): Promise<void> {
  const { form, tenantId, mode, event, editing, t } = deps;
  e.preventDefault();
  if (!form.title.trim()) {
    deps.setError(t("events.form.title") + " required");
    return;
  }
  const startIso = toIso(form.start_time);
  const endIso = toIso(form.end_time);
  if (form.start_time && !startIso) {
    deps.setError(deps.t("events.form.invalidStartTime"));
    return;
  }
  if (form.end_time && !endIso) {
    deps.setError(deps.t("events.form.invalidEndTime"));
    return;
  }
  if (
    startIso &&
    endIso &&
    new Date(endIso).getTime() < new Date(startIso).getTime()
  ) {
    deps.setError(t("events.form.endBeforeStart"));
    return;
  }
  deps.setError(null);
  deps.setSubmitting(true);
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
    deps.onChanged();
    deps.onClose();
  } catch (err) {
    console.error(err);
    toast.error(t("events.modal.saveFailed"));
  } finally {
    deps.setSubmitting(false);
  }
}

export async function deleteEventModal(
  deps: EventModalActionDeps,
): Promise<void> {
  const { event, tenantId, t } = deps;
  if (!event) return;
  if (!window.confirm(t("events.detail.deleteConfirm"))) return;
  deps.setActing(true);
  try {
    await eventApi.delete(tenantId, event.id);
    toast.success(t("events.modal.deleted"));
    deps.onChanged();
    deps.onClose();
  } catch (err) {
    console.error(err);
    toast.error(t("events.modal.deleteFailed"));
  } finally {
    deps.setActing(false);
  }
}

export async function notifyEventModal(
  deps: EventModalActionDeps,
): Promise<void> {
  const { event, tenantId, t } = deps;
  if (!event) return;
  deps.setActing(true);
  try {
    const result = await eventApi.notify(tenantId, event.id);
    toast.success(
      t("events.modal.notified", {
        count: result.notified,
        email: result.email,
        telegram: result.telegram,
      }),
    );
  } catch (err) {
    console.error(err);
    toast.error(t("events.modal.actionFailed"));
  } finally {
    deps.setActing(false);
  }
}

export async function closeEventVoting(
  deps: EventModalActionDeps,
): Promise<void> {
  const { event, tenantId, t } = deps;
  if (!event) return;
  deps.setActing(true);
  try {
    await eventApi.closeVoting(tenantId, event.id);
    await deps.onRefreshEvent();
    deps.onChanged();
    toast.success(t("events.detail.closeSuccess"));
  } catch (err) {
    console.error(err);
    toast.error(t("events.modal.actionFailed"));
  } finally {
    deps.setActing(false);
  }
}

export async function castEventVote(
  deps: EventModalActionDeps,
  voteKind: "yes" | "no",
): Promise<void> {
  const { event, tenantId, currentMemberId, t } = deps;
  if (!event) return;
  deps.setActing(true);
  try {
    const mine = event.votes.find(
      (v) => v.voter_member_id === currentMemberId,
    );
    if (mine?.vote_kind === voteKind) {
      await eventApi.unvote(tenantId, event.id);
    } else {
      await eventApi.vote(tenantId, event.id, voteKind);
    }
    toast.success(
      voteKind === "yes" ? t("events.vote.joined") : t("events.vote.declined"),
    );
    await deps.onRefreshEvent();
    deps.onChanged();
  } catch (err) {
    console.error(err);
    toast.error(t("events.modal.actionFailed"));
  } finally {
    deps.setActing(false);
  }
}
