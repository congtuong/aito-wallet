import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

const mockListArchived = jest.fn();
const mockRestore = jest.fn();

jest.mock("@/lib/api", () => ({
  memberApi: {
    listArchived: mockListArchived,
    restore: mockRestore,
  },
}));

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("gsap", () => {
  const tweenLike = { kill: jest.fn(), pause: jest.fn(), resume: jest.fn(), progress: jest.fn(() => 0) };
  const gsapMock = {
    to: jest.fn(() => tweenLike),
    from: jest.fn(() => tweenLike),
    fromTo: jest.fn(() => tweenLike),
    set: jest.fn(() => tweenLike),
    timeline: jest.fn(() => ({ ...tweenLike, to: jest.fn(() => tweenLike), from: jest.fn(() => tweenLike), fromTo: jest.fn(() => tweenLike) })),
    context: jest.fn((fn: unknown) => {
      if (typeof fn === "function") (fn as (s: unknown) => void)({});
      return { revert: jest.fn() };
    }),
    registerPlugin: jest.fn(),
  };
  return { __esModule: true, default: gsapMock, gsap: gsapMock };
});

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "members.archive.title": "Archived members",
        "members.archive.search": "Search by name",
        "members.archive.empty": "No archived members.",
        "members.archive.restore": "Restore",
        "members.archive.archivedAt": "Archived at",
        "members.archive.reason": "Reason",
        "members.archive.name": "Name",
        "members.archive.restoreTitle": "Restore member",
        "members.archive.restoreConfirm":
          "Restore this member? All history will be available again.",
        "members.archive.cancel": "Cancel",
        "members.archive.confirm": "Restore",
        "members.archive.restored": "Member restored",
        "members.archive.restoreFailed": "Failed to restore",
        "common.loading": "Loading...",
      };
      return dict[key] ?? key;
    },
    locale: "en",
  }),
}));

import { ArchiveSidePanel } from "../ArchiveSidePanel";

const baseArchived = {
  id: "m1",
  tenant_id: "t1",
  name: "Alice Archived",
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
  archived_at: "2026-09-01T00:00:00Z",
  archived_reason: "left group",
};

describe("ArchiveSidePanel", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListArchived.mockResolvedValue({
      items: [baseArchived],
      total: 1,
      page: 1,
      page_size: 50,
      pages: 1,
    });
  });

  it("renders the archived list returned by the API", async () => {
    render(
      <ArchiveSidePanel
        tenantId="t1"
        open
        onOpenChange={() => {}}
        onRestored={() => {}}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Alice Archived")).toBeInTheDocument();
    });
    expect(mockListArchived).toHaveBeenCalledWith("t1", expect.objectContaining({ page: 1 }));
  });

  it("shows empty state when zero archived members", async () => {
    mockListArchived.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
      pages: 0,
    });

    render(
      <ArchiveSidePanel
        tenantId="t1"
        open
        onOpenChange={() => {}}
        onRestored={() => {}}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("No archived members.")).toBeInTheDocument();
    });
  });

  it("filters by name when the search input changes", async () => {
    mockListArchived.mockResolvedValue({
      items: [
        baseArchived,
        { ...baseArchived, id: "m2", name: "Bob Archived" },
      ],
      total: 2,
      page: 1,
      page_size: 50,
      pages: 1,
    });

    render(
      <ArchiveSidePanel
        tenantId="t1"
        open
        onOpenChange={() => {}}
        onRestored={() => {}}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Alice Archived")).toBeInTheDocument();
      expect(screen.getByText("Bob Archived")).toBeInTheDocument();
    });

    const searchInput = screen.getByPlaceholderText("Search by name");
    fireEvent.change(searchInput, { target: { value: "alice" } });

    await waitFor(() => {
      expect(screen.getByText("Alice Archived")).toBeInTheDocument();
      expect(screen.queryByText("Bob Archived")).not.toBeInTheDocument();
    });
  });

  it("opens the restore dialog when the Restore button is clicked", async () => {
    render(
      <ArchiveSidePanel
        tenantId="t1"
        open
        onOpenChange={() => {}}
        onRestored={() => {}}
      />,
    );

    const user = userEvent.setup();
    const restoreBtn = await screen.findByRole("button", { name: "Restore" });
    await user.click(restoreBtn);

    // The Dialog mounts via createPortal; React batches the state update so
    // wait for the next microtask before asserting.
    expect(await screen.findByText("Restore member")).toBeInTheDocument();
    expect(await screen.findByText(/this member\?/i)).toBeInTheDocument();
  });
});
