import { afterAll, beforeEach, describe, expect, jest, mock, test } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockListAll = jest.fn();
const mockList = jest.fn();
const mockMe = jest.fn();

jest.mock("@/components/members/api/member", () => ({
  memberApi: {
    listAll: mockListAll,
    list: mockList,
    me: mockMe,
  },
}));

jest.mock("@/components/motion/hooks/use-prefers-reduced-motion", () => ({
  usePrefersReducedMotion: () => true,
}));

jest.mock("sonner", () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}));

jest.mock("gsap", () => {
  const gsap = {
    set: jest.fn(),
    from: jest.fn(),
    fromTo: jest.fn(),
    to: jest.fn(),
  };
  return { __esModule: true, default: gsap, gsap };
});

jest.mock("@/components/parts/QuickActionOverlayDialog", () => ({
  QuickActionOverlayDialog: (props: {
    activeAction: string;
    isAdmin: boolean;
    members: unknown[];
    currentMember: { role?: string } | null;
    onSelect: (type: string) => void;
  }) => (
    <div>
      <span data-testid="is-admin">{String(props.isAdmin)}</span>
      <span data-testid="member-count">{props.members.length}</span>
      <span data-testid="caller-role">{props.currentMember?.role ?? "none"}</span>
      <span data-testid="active-action">{props.activeAction}</span>
      <button type="button" onClick={() => props.onSelect("expense")}>
        select-expense
      </button>
    </div>
  ),
}));

import gsap from "gsap";
import { QuickActionOverlay } from "@/components/QuickActionOverlay";
import {
  QuickActionProvider,
  useQuickAction,
} from "@/components/parts/context/quick-action-context";

function Harness() {
  const { open } = useQuickAction();
  return (
    <button type="button" onClick={() => open("none")}>
      open
    </button>
  );
}

function renderOverlay() {
  return render(
    <QuickActionProvider>
      <Harness />
      <QuickActionOverlay tenantId="tenant-1" />
    </QuickActionProvider>,
  );
}

const tenantMembers = [
  { id: "member-1", role: "member" },
  { id: "member-500", role: "member" },
];

describe("QuickActionOverlay", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListAll.mockResolvedValue(tenantMembers);
    mockMe.mockResolvedValue({
      id: "member-500",
      tenant_id: "tenant-1",
      user_id: "user-1",
      name: "Elsewhere Member",
      role: "admin",
    });
  });

  test("resolves the caller from members/me, not the first member page", async () => {
    renderOverlay();
    fireEvent.click(screen.getByText("open"));

    await waitFor(() => expect(mockMe).toHaveBeenCalledWith("tenant-1"));
    await waitFor(() =>
      expect(screen.getByTestId("is-admin").textContent).toBe("true"),
    );
    expect(screen.getByTestId("caller-role").textContent).toBe("admin");
    expect(mockListAll).toHaveBeenCalledWith("tenant-1");
    // The caller lives beyond the default first page; a paged `list` call
    // would hide both the caller and the later participants.
    expect(mockList).not.toHaveBeenCalled();
    expect(screen.getByTestId("member-count").textContent).toBe("2");
  });

  test("switches actions without motion when the reader asks for reduced motion", async () => {
    renderOverlay();
    fireEvent.click(screen.getByText("open"));

    fireEvent.click(screen.getByText("select-expense"));

    expect(screen.getByTestId("active-action").textContent).toBe("expense");
    expect(gsap.to).not.toHaveBeenCalled();
    expect(gsap.fromTo).not.toHaveBeenCalled();
  });
});

// Module mocks live for the whole test process; without this the next
// file that needs the real MemberForm/memberApi gets the stub.
afterAll(() => {
  mock.restore();
});
