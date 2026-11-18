import { describe, expect, test } from "bun:test";
import { render, screen } from "@testing-library/react";

import { EventActionBar } from "../parts/EventActionBar";

const t = (key: string) => key;
const noop = () => {};

function renderBar(canCreateExpense: boolean, canManage = true) {
  return render(
    <EventActionBar
      isMutating={false}
      isOpen={false}
      canManage={canManage}
      canCreateExpense={canCreateExpense}
      acting={false}
      onVote={noop}
      onCloseVoting={noop}
      onConvert={noop}
      onEdit={noop}
      onDelete={noop}
      onNotify={noop}
      t={t}
    />,
  );
}

describe("EventActionBar", () => {
  test("shows Create expense for an open or voting-closed event", () => {
    renderBar(true);
    expect(screen.getByText("events.detail.convert")).toBeInTheDocument();
  });

  test("does not offer Create expense for a cancelled event", () => {
    renderBar(false);
    expect(screen.queryByText("events.detail.convert")).not.toBeInTheDocument();
    expect(screen.getByText("events.modal.edit")).toBeInTheDocument();
    expect(screen.getByText("events.detail.delete")).toBeInTheDocument();
  });

  test("offers a notify button to managers only", () => {
    const manager = renderBar(false);
    expect(screen.getByText("events.detail.notify")).toBeInTheDocument();
    manager.unmount();

    renderBar(false, false);
    expect(
      screen.queryByText("events.detail.notify"),
    ).not.toBeInTheDocument();
  });
});
