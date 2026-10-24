import type { EventDetailResponse, EventListResponse } from "@/components/events/types/event";
import type { EventFormState } from "./event-modal-types";

export function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function toIso(local: string): string | null {
  if (!local) return null;
  const d = new Date(local);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

export function formFromEvent(ev: EventDetailResponse): EventFormState {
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
export const STATUS_HEADER: Record<EventListResponse["status"], { tint: string }> = {
  open: { tint: "from-primary/15 to-primary/5" },
  voting_closed: { tint: "from-secondary/25 to-secondary/5" },
  converted: { tint: "from-muted/40 to-muted/10" },
  cancelled: { tint: "from-destructive/15 to-destructive/5" },
};
