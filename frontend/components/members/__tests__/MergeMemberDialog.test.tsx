import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockMergePreview = jest.fn();
const mockMerge = jest.fn();
const mockUndoMerge = jest.fn();

jest.mock("@/lib/api", () => ({
  memberApi: {
    mergePreview: mockMergePreview,
    merge: mockMerge,
    undoMerge: mockUndoMerge,
  },
}));

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("@/lib/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "members.merge.title": "Merge members",
        "members.merge.pickSurvivor": "Pick the survivor",
        "members.merge.preview": "Preview",
        "members.merge.confirm": "Merge",
        "members.merge.cancel": "Cancel",
        "members.merge.keep": "Keep",
        "members.merge.absorbInto": "Absorb into",
        "members.merge.survivorHelp":
          "The survivor keeps its identity; the absorbed is archived and its transactions reassigned.",
        "members.merge.next": "Next",
        "members.merge.back": "Back",
        "members.merge.previewLoading": "Calculating impact…",
        "members.merge.previewFailed": "Failed to preview merge",
        "members.merge.merged": "Members merged",
        "members.merge.mergeFailed": "Merge failed",
        "members.merge.undo": "Undo",
        "members.merge.undoSuccess": "Merge undone",
        "members.merge.undoFailed": "Cannot undo: new activity since merge",
        "members.merge.absorbedInto": "absorbed into",
        "common.loading": "Loading…",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));

import { MergeMemberDialog } from "../MergeMemberDialog";
import type { MemberResponse } from "@/lib/types";

const survivor: MemberResponse = {
  id: "m-survivor",
  tenant_id: "t-1",
  user_id: "user-1",
  name: "Alice",
  phone: "0900000001",
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
  has_pin: false,
};

const absorbed: MemberResponse = {
  id: "m-absorbed",
  tenant_id: "t-1",
  user_id: null,
  name: "Alice Ghost",
  phone: "0900000002",
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
  has_pin: false,
};

const previewResponse = {
  absorbed_count: {
    transfers_in: 3,
    transfers_out: 1,
    transfers_created: 0,
    event_votes: 2,
    events_created: 0,
    events_host_paid: 1,
    cash_outs_paid: 0,
    cash_outs_participated: 4,
    settlements_in: 2,
    settlements_out: 0,
    notifications: 5,
    activity_log: 7,
  },
  balance_delta: 150000,
  ghost_link_will_absorb: true,
  warnings: [],
};

describe("MergeMemberDialog", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockMergePreview.mockResolvedValue(previewResponse);
    mockMerge.mockResolvedValue({
      survivor_id: survivor.id,
      absorbed_id: absorbed.id,
      reassigned: previewResponse.absorbed_count,
      audit_id: "audit-1",
    });
    mockUndoMerge.mockResolvedValue({});
  });

  it("renders the title and the two members on step 1", () => {
    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    expect(screen.getByText("Merge members")).toBeInTheDocument();
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("Alice Ghost")).toBeInTheDocument();
  });

  it("disables the Next button until a survivor radio is selected", () => {
    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    const nextBtn = screen.getByRole("button", { name: "Next" });
    expect(nextBtn).toBeDisabled();
  });

  it("enables the Next button once a survivor is picked", () => {
    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    const radios = screen.getAllByRole("radio");
    fireEvent.click(radios[0]);

    const nextBtn = screen.getByRole("button", { name: "Next" });
    expect(nextBtn).not.toBeDisabled();
  });

  it("shows a loading state while the preview is loading on step 2", async () => {
    let resolvePreview: (value: unknown) => void = () => {};
    mockMergePreview.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolvePreview = resolve;
        }),
    );

    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    const radios = screen.getAllByRole("radio");
    fireEvent.click(radios[0]);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    expect(screen.getByText("Calculating impact…")).toBeInTheDocument();

    resolvePreview(previewResponse);
    await waitFor(() => {
      expect(screen.queryByText("Calculating impact…")).not.toBeInTheDocument();
    });
  });

  it("calls memberApi.mergePreview with survivor_id and absorbed_id on step 2", async () => {
    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    const radios = screen.getAllByRole("radio");
    fireEvent.click(radios[0]);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => {
      expect(mockMergePreview).toHaveBeenCalledWith(
        "t-1",
        survivor.id,
        absorbed.id,
      );
    });
  });

  it("shows the preview counts once loaded on step 2", async () => {
    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    const radios = screen.getAllByRole("radio");
    fireEvent.click(radios[0]);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => {
      expect(screen.getByTestId("merge-balance-delta")).toBeInTheDocument();
    });
    expect(screen.getByTestId("merge-count-transfers_in")).toHaveTextContent(
      "3",
    );
  });

  it("shows an error toast when preview fails", async () => {
    const { toast } = await import("sonner");
    mockMergePreview.mockRejectedValueOnce(new Error("network down"));

    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={() => {}}
      />,
    );

    const radios = screen.getAllByRole("radio");
    fireEvent.click(radios[0]);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalled();
    });
  });

  it("calls memberApi.merge on confirm and fires onMerged", async () => {
    const onMerged = jest.fn();
    render(
      <MergeMemberDialog
        tenantId="t-1"
        survivor={survivor}
        absorbed={absorbed}
        open
        onOpenChange={() => {}}
        onMerged={onMerged}
      />,
    );

    const radios = screen.getAllByRole("radio");
    fireEvent.click(radios[0]);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => {
      expect(screen.getByTestId("merge-count-transfers_in")).toBeInTheDocument();
    });

    // Advance from preview (step 2) to confirm (step 3).
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    fireEvent.click(screen.getByRole("button", { name: "Merge" }));

    await waitFor(() => {
      expect(mockMerge).toHaveBeenCalledWith("t-1", survivor.id, absorbed.id);
    });
    await waitFor(() => {
      expect(onMerged).toHaveBeenCalled();
    });
  });
});