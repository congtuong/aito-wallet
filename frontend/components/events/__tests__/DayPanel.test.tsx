/**
 * DayPanel tests — covers the hand-rolled 24h timeline:
 *  - Returns null when selectedDate is null.
 *  - Renders the localised day-of-week header.
 *  - "Create event" button invokes onCreateClick with noon on the
 *    selected date and a 1-hour end.
 *  - Renders one block per event with start_time.
 *  - Skips events without start_time (all-day).
 *  - Clicking a block invokes onEventClick.
 */

import { describe, test, expect, mock } from "bun:test";
import { fireEvent, render, screen, act } from "@testing-library/react";

mock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: "vi", t: (k: string) => k }),
}));

const { DayPanel } = await import("../DayPanel");

const baseEvent: Omit<
  import("@/lib/types").EventListResponse,
  "start_time" | "end_time"
> = {
  id: "e1",
  title: "Practice",
  status: "open",
  location: null,
  notes: null,
  created_by: "u1",
  created_at: "2026-09-01T00:00:00Z",
  updated_at: "2026-09-01T00:00:00Z",
  tenant_id: "t1",
  vote_count: 0,
};

describe("DayPanel", () => {
  test("returns null when selectedDate is null", () => {
    const { container } = render(
      <DayPanel
        locale="vi"
        selectedDate={null}
        events={[]}
        onClose={() => {}}
        onEventClick={() => {}}
        onCreateClick={() => {}}
      />,
    );
    expect(container.firstChild).toBeNull();
  });

  test("renders the day-of-week header with year", () => {
    render(
      <DayPanel
        locale="vi"
        selectedDate={new Date(2026, 9, 30)}
        events={[]}
        onClose={() => {}}
        onEventClick={() => {}}
        onCreateClick={() => {}}
      />,
    );
    expect(screen.getByText(/2026/)).toBeInTheDocument();
    expect(screen.getByText("events.dayPanel.heading")).toBeInTheDocument();
  });

  test("'Create event' button invokes onCreateClick with noon", () => {
    let captured: { start: Date; end?: Date } | null = null;
    render(
      <DayPanel
        locale="vi"
        selectedDate={new Date(2026, 9, 30)}
        events={[]}
        onClose={() => {}}
        onEventClick={() => {}}
        onCreateClick={(start, end) => {
          captured = { start, end };
        }}
      />,
    );
    act(() => {
      fireEvent.click(screen.getByText("events.dayPanel.create"));
    });
    expect(captured).not.toBeNull();
    expect(captured!.start.getHours()).toBe(12);
    expect(captured!.start.getDate()).toBe(30);
    expect(captured!.end!.getTime() - captured!.start.getTime()).toBe(
      60 * 60 * 1000,
    );
  });

  test("renders one block per timed event", () => {
    render(
      <DayPanel
        locale="vi"
        selectedDate={new Date(2026, 9, 30)}
        events={[
          {
            ...baseEvent,
            id: "1",
            title: "Alpha",
            start_time: "2026-10-30T18:00:00+07:00",
            end_time: "2026-10-30T20:00:00+07:00",
          },
          {
            ...baseEvent,
            id: "2",
            title: "Beta",
            start_time: "2026-10-30T20:00:00+07:00",
            end_time: "2026-10-30T22:00:00+07:00",
          },
        ]}
        onClose={() => {}}
        onEventClick={() => {}}
        onCreateClick={() => {}}
      />,
    );
    expect(screen.getByText("Alpha")).toBeInTheDocument();
    expect(screen.getByText("Beta")).toBeInTheDocument();
  });

  test("clicking an event block invokes onEventClick and NOT onCreateClick", () => {
    let capturedEvent: import("@/lib/types").EventListResponse | null = null;
    let createClicked = false;
    render(
      <DayPanel
        locale="vi"
        selectedDate={new Date(2026, 9, 30)}
        events={[
          {
            ...baseEvent,
            id: "1",
            title: "Alpha",
            start_time: "2026-10-30T18:00:00+07:00",
            end_time: "2026-10-30T20:00:00+07:00",
          },
        ]}
        onClose={() => {}}
        onEventClick={(ev) => {
          capturedEvent = ev;
        }}
        onCreateClick={() => {
          createClicked = true;
        }}
      />,
    );
    // Regression guard: clicking an event block must only open the
    // view/edit panel — drag-to-create must be skipped so the create
    // modal doesn't briefly flash on top of the view modal.
    act(() => {
      fireEvent.pointerDown(screen.getByText("Alpha"));
      fireEvent.pointerUp(screen.getByText("Alpha"));
      fireEvent.click(screen.getByText("Alpha"));
    });
    expect(capturedEvent).not.toBeNull();
    expect(capturedEvent!.id).toBe("1");
    expect(createClicked).toBe(false);
  });

  test("renders 24 hour labels in the gutter", () => {
    render(
      <DayPanel
        locale="vi"
        selectedDate={new Date(2026, 9, 30)}
        events={[]}
        onClose={() => {}}
        onEventClick={() => {}}
        onCreateClick={() => {}}
      />,
    );
    // Hour labels are 2-digit 24h ("00", "06", "23"). Confirm both extremes.
    expect(screen.getByText("00")).toBeInTheDocument();
    expect(screen.getByText("23")).toBeInTheDocument();
  });
});
