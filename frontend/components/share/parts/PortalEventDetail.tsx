"use client";

import { useCallback, useEffect, useState } from "react";

import { EventConvertSheet } from "@/components/events/EventConvertSheet";
import { EventModal } from "@/components/events/EventModal";
import { useLocale } from "@/components/members/context/locale-context";
import { eventApi } from "@/lib/api";
import type { EventDetailResponse } from "@/components/events/types/event";
import type {
  MemberMeResponse,
  MemberResponse,
} from "@/components/members/types/member";

/**
 * Member-portal event surface.
 *
 * The portal intentionally renders the same `EventModal` and conversion sheet
 * as the staff calendar. A member who created the event gets the host actions
 * (edit, close voting, create expense); everyone else gets the RSVP surface.
 */
export function PortalEventDetail({
  tenantId,
  eventId,
  canRsvp,
  currentMember,
  members,
  startInConvert = false,
  onOpenExpense,
  onClose,
  onChanged,
}: {
  tenantId: string;
  eventId: string | null;
  canRsvp: boolean;
  currentMember: MemberMeResponse;
  members: MemberResponse[];
  startInConvert?: boolean;
  onOpenExpense: (cashOutId: string) => void;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { locale } = useLocale();
  const [event, setEvent] = useState<EventDetailResponse | null>(null);
  const [convertOpen, setConvertOpen] = useState(false);

  const load = useCallback(async () => {
    if (!eventId) return;
    try {
      const detail = await eventApi.get(tenantId, eventId);
      setEvent(detail);
      if (startInConvert && detail.status === "voting_closed") {
        setConvertOpen(true);
      }
    } catch {
      setEvent(null);
    }
  }, [eventId, tenantId, startInConvert]);

  useEffect(() => {
    if (!eventId) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setEvent(null);
      setConvertOpen(false);
      return;
    }
    void load();
  }, [eventId, load]);

  const memberLookup = Object.fromEntries(
    members.map((member) => [member.id, member]),
  );

  return (
    <>
      <EventModal
        open={eventId != null && event != null && !convertOpen}
        mode="view"
        tenantId={tenantId}
        event={event}
        currentMember={currentMember}
        memberLookup={memberLookup}
        canRsvp={canRsvp}
        onOpenExpense={onOpenExpense}
        locale={locale}
        onChanged={onChanged}
        onRefreshEvent={load}
        onClose={onClose}
        onRequestConvert={(detail) => {
          setEvent(detail);
          setConvertOpen(true);
        }}
      />

      {event && (
        <EventConvertSheet
          open={convertOpen}
          onOpenChange={(open) => {
            setConvertOpen(open);
          }}
          tenantId={tenantId}
          event={event}
          members={members}
          onSuccess={() => {
            setConvertOpen(false);
            setEvent(null);
            onChanged();
            onClose();
          }}
        />
      )}
    </>
  );
}
