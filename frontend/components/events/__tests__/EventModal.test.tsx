import { afterEach, describe, expect, test, jest } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { EventModal } from "../EventModal";
import { eventApi } from "@/components/events/api/event";
import type { EventDetailResponse } from "@/components/events/types/event";

const event: EventDetailResponse = {
  id: "event-1",
  title: "Sunday session",
  start_time: null,
  end_time: null,
  location: null,
  status: "open",
  vote_count: 1,
  is_joined: false,
  created_by_member_id: "host-member",
  created_by_name: "Host",
  created_at: "2026-11-20T10:00:00",
  description: null,
  voting_closed_at: null,
  converted_at: null,
  cash_out_id: null,
  host_paid_by_member_id: null,
  votes: [
    {
      id: "vote-1",
      event_id: "event-1",
      voter_member_id: "member-1",
      voter_name_snapshot: "Lan",
      vote_kind: "yes",
      voted_at: "2026-11-20T10:05:00",
    },
  ],
};

const noop = () => {};
const refresh = async () => {};

function renderModal() {
  return render(
    <EventModal
      open
      mode="view"
      tenantId="tenant-1"
      event={event}
      currentMember={{ id: "host-member", name: "Host", role: "owner" }}
      locale="vi"
      onChanged={noop}
      onRefreshEvent={refresh}
      onClose={noop}
      onRequestConvert={noop}
    />,
  );
}

describe("EventModal roster actions", () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  test("removing an answered member targets the member, not the vote row", async () => {
    const list = jest
      .spyOn(eventApi, "listMembers")
      .mockResolvedValue({ event_id: "event-1", members: [] });
    const remove = jest
      .spyOn(eventApi, "removeMemberVote")
      .mockResolvedValue(undefined);

    renderModal();
    fireEvent.click(await screen.findByLabelText("events.roster.remove"));

    await waitFor(() =>
      expect(remove).toHaveBeenCalledWith("tenant-1", "event-1", "member-1"),
    );
    expect(remove).not.toHaveBeenCalledWith(
      "tenant-1",
      "event-1",
      "vote-1",
    );
    expect(list).toHaveBeenCalledWith("tenant-1", "event-1");
    // The handler refreshes the roster after the removal; let that run while
    // the spy is still installed instead of leaking a real request.
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
  });
});
