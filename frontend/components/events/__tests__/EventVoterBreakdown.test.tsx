import { describe, expect, test, jest } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import { EventVoterBreakdown } from "../parts/EventVoterBreakdown";

const t = (key: string) => key;
const pending = [{ id: "m1", name: "Lan" }];

describe("EventVoterBreakdown", () => {
  test("a manager can record a response for a pending member", () => {
    const record = jest.fn();
    render(
      <EventVoterBreakdown
        yesVoters={[]}
        noVoters={[]}
        pendingMembers={pending}
        canManage
        onRecordVote={record}
        t={t}
      />,
    );

    fireEvent.click(screen.getByLabelText("events.roster.markYes"));
    expect(record).toHaveBeenCalledWith({ id: "m1", name: "Lan" }, "yes");

    fireEvent.click(screen.getByLabelText("events.roster.markNo"));
    expect(record).toHaveBeenCalledWith({ id: "m1", name: "Lan" }, "no");
  });

  test("a plain member sees no record buttons", () => {
    render(
      <EventVoterBreakdown
        yesVoters={[]}
        noVoters={[]}
        pendingMembers={pending}
        t={t}
      />,
    );

    expect(screen.queryByLabelText("events.roster.markYes")).toBeNull();
    expect(screen.queryByLabelText("events.roster.markNo")).toBeNull();
  });

  test("buttons are disabled while a response is being saved", () => {
    render(
      <EventVoterBreakdown
        yesVoters={[]}
        noVoters={[]}
        pendingMembers={pending}
        canManage
        recordingFor="m1"
        onRecordVote={() => {}}
        t={t}
      />,
    );

    expect(
      (screen.getByLabelText("events.roster.markYes") as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });
});
