import {
  describe,
  it,
  expect,
  beforeEach,
} from "bun:test";
import { render, screen, fireEvent } from "@testing-library/react";

import { MemberDetailTabs } from "../MemberDetailTabs";
import type {
  ActivityLogResponse,
  MemberResponse,
  TransferResponse,
  EventListResponse,
  DebtPair,
} from "@/lib/types";

const member: MemberResponse = {
  id: "m-1",
  tenant_id: "t-1",
  user_id: "user-1",
  name: "Alice",
  phone: "0900000000",
  email: "alice@example.com",
  balance: 0,
  remaining_debt: 50_000,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
};

describe("MemberDetailTabs", () => {
  beforeEach(() => {
    // noop
  });

  it("renders all five tabs", () => {
    render(
      <MemberDetailTabs
        member={member}
        activity={[]}
        transfers={[]}
        events={[]}
        debtPairs={[]}
      />,
    );
    expect(screen.getByRole("tab", { name: /profile/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /activity/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /transfers/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /events/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /settle/i })).toBeInTheDocument();
  });

  it("profile tab shows name, phone, email and role by default", () => {
    render(
      <MemberDetailTabs
        member={member}
        activity={[]}
        transfers={[]}
        events={[]}
        debtPairs={[]}
      />,
    );
    expect(screen.getByTestId("detail-profile")).toBeInTheDocument();
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("0900000000")).toBeInTheDocument();
    expect(screen.getByText("alice@example.com")).toBeInTheDocument();
    expect(screen.getAllByText("Member").length).toBeGreaterThanOrEqual(1);
  });

  it("activity tab shows timeline entries", () => {
    const activity: ActivityLogResponse[] = [
      {
        id: "a-1",
        tenant_id: "t-1",
        member_id: "m-1",
        action: "archived",
        entity_type: "member",
        entity_id: "m-1",
        created_at: "2026-09-01T10:00:00Z",
      },
    ];
    render(
      <MemberDetailTabs
        member={member}
        activity={activity}
        transfers={[]}
        events={[]}
        debtPairs={[]}
        defaultTab="activity"
      />,
    );
    expect(screen.getByTestId("detail-activity")).toBeInTheDocument();
    expect(screen.getByText(/archived/i)).toBeInTheDocument();
  });

  it("activity tab shows empty state when no entries", () => {
    render(
      <MemberDetailTabs
        member={member}
        activity={[]}
        transfers={[]}
        events={[]}
        debtPairs={[]}
        defaultTab="activity"
      />,
    );
    // Locale-agnostic: the empty state replaces the timeline, so no list is
    // rendered and the panel keeps its heading/icon block.
    const panel = screen.getByTestId("detail-activity");
    expect(panel.querySelector("ol")).toBeNull();
    expect(panel.querySelector("svg")).toBeInTheDocument();
  });

  it("transfers tab lists items", () => {
    const transfers: TransferResponse[] = [
      {
        id: "tr-1",
        tenant_id: "t-1",
        from_member_id: "m-1",
        to_member_id: "m-2",
        amount: 100_000,
        paid_amount: 0,
        status: "completed",
        created_at: "2026-09-01T00:00:00Z",
      } as TransferResponse,
      {
        id: "tr-2",
        tenant_id: "t-1",
        from_member_id: "m-1",
        to_member_id: "m-3",
        amount: 30_000,
        paid_amount: 10_000,
        remaining_amount: 20_000,
        status: "partially_paid",
        created_at: "2026-09-02T00:00:00Z",
      } as TransferResponse,
    ];
    render(
      <MemberDetailTabs
        member={member}
        activity={[]}
        transfers={transfers}
        events={[]}
        debtPairs={[]}
        defaultTab="transfers"
      />,
    );
    expect(screen.getByTestId("detail-transfers")).toBeInTheDocument();
    expect(screen.getByText("20.000 ₫")).toBeInTheDocument();
    expect(screen.getByText(/paid 10\.000/)).toBeInTheDocument();
  });

  it("events tab lists items", () => {
    const events: EventListResponse[] = [
      {
        id: "ev-1",
        title: "Saturday Badminton",
        start_time: null,
        end_time: null,
        location: null,
        status: "open",
        vote_count: 0,
        is_joined: false,
        created_by_name: "Alice",
        created_at: "2026-09-01T00:00:00Z",
      },
    ];
    render(
      <MemberDetailTabs
        member={member}
        activity={[]}
        transfers={[]}
        events={events}
        debtPairs={[]}
        defaultTab="events"
      />,
    );
    expect(screen.getByTestId("detail-events")).toBeInTheDocument();
  });

  it("settle tab shows debt pairs", () => {
    const debtPairs: DebtPair[] = [
      {
        to_member_id: "m-3",
        to_member_name: "Bob",
        total_amount: 50_000,
        paid_amount: 0,
        remaining_amount: 50_000,
        transfer_count: 1,
      },
    ];
    render(
      <MemberDetailTabs
        member={member}
        activity={[]}
        transfers={[]}
        events={[]}
        debtPairs={debtPairs}
        defaultTab="settle"
      />,
    );
    expect(screen.getByTestId("detail-settle")).toBeInTheDocument();
    expect(screen.getByText("Bob")).toBeInTheDocument();
  });
});
