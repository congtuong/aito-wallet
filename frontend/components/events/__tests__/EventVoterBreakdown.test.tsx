import { describe, expect, test, jest } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import { EventVoterBreakdown } from "../parts/EventVoterBreakdown";

const t = (key: string) => key;
const pending = [{ id: "m1", name: "Lan" }];
const going = [{ id: "m2", name: "Minh" }];
const declined = [{ id: "m3", name: "Hoa" }];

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

  test("a manager can remove a member who already answered", () => {
    const remove = jest.fn();
    render(
      <EventVoterBreakdown
        yesVoters={going}
        noVoters={declined}
        pendingMembers={[]}
        canManage
        onRemoveVote={remove}
        t={t}
      />,
    );

    const buttons = screen.getAllByLabelText("events.roster.remove");
    expect(buttons).toHaveLength(2);

    fireEvent.click(buttons[0]);
    expect(remove).toHaveBeenCalledWith({ id: "m2", name: "Minh" });

    fireEvent.click(buttons[1]);
    expect(remove).toHaveBeenCalledWith({ id: "m3", name: "Hoa" });
  });

  test("a plain member sees no record or remove buttons", () => {
    render(
      <EventVoterBreakdown
        yesVoters={going}
        noVoters={declined}
        pendingMembers={pending}
        t={t}
      />,
    );

    expect(screen.queryByLabelText("events.roster.markYes")).toBeNull();
    expect(screen.queryByLabelText("events.roster.markNo")).toBeNull();
    expect(screen.queryByLabelText("events.roster.remove")).toBeNull();
  });

  test("roster buttons are disabled while a change is being saved", () => {
    render(
      <EventVoterBreakdown
        yesVoters={going}
        noVoters={[]}
        pendingMembers={pending}
        canManage
        busyMemberId="m1"
        onRecordVote={() => {}}
        onRemoveVote={() => {}}
        t={t}
      />,
    );

    expect(
      (screen.getByLabelText("events.roster.markYes") as HTMLButtonElement)
        .disabled,
    ).toBe(true);
    expect(
      (screen.getByLabelText("events.roster.remove") as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });
});
