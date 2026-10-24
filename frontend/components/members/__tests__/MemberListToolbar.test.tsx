import {
  describe,
  it,
  expect,
  jest,
  beforeEach,
} from "bun:test";
import { render, screen, fireEvent } from "@testing-library/react";

const mockReplace = jest.fn();
let mockSearchParamsValue = new URLSearchParams();

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "members.filter.all": "All",
        "members.filter.members": "Members",
        "members.filter.archived": "Archived",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));

jest.mock("next/navigation", () => ({
  useSearchParams: () => mockSearchParamsValue,
  usePathname: () => "/t/t-1/members",
  useRouter: () => ({
    replace: mockReplace,
    push: jest.fn(),
  }),
}));

import { MemberListToolbar } from "../MemberListToolbar";

describe("MemberListToolbar", () => {
  beforeEach(() => {
    mockReplace.mockClear();
    mockSearchParamsValue = new URLSearchParams();
  });

  it("renders all three filter chips", () => {
    render(<MemberListToolbar value="all" onChange={() => {}} />);
    expect(screen.getByRole("button", { name: "All" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Members" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Archived" }),
    ).toBeInTheDocument();
  });

  it("marks the active chip based on value prop", () => {
    render(<MemberListToolbar value="members" onChange={() => {}} />);
    const membersChip = screen.getByRole("button", { name: "Members" });
    expect(membersChip.getAttribute("data-active")).toBe("true");
    const allChip = screen.getByRole("button", { name: "All" });
    expect(allChip.getAttribute("data-active")).toBe("false");
  });

  it("calls onChange with the chip key when clicked", () => {
    const onChange = jest.fn();
    render(<MemberListToolbar value="all" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Archived" }));
    expect(onChange).toHaveBeenCalledWith("archived");
  });

  it("updates the URL query param when a chip is clicked", () => {
    render(<MemberListToolbar value="all" onChange={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Archived" }));
    expect(mockReplace).toHaveBeenCalledTimes(1);
    const calledWith = mockReplace.mock.calls[0][0] as string;
    expect(calledWith).toContain("filter=archived");
  });

  it("does not push a filter param when 'all' is chosen", () => {
    render(<MemberListToolbar value="archived" onChange={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    const calledWith = mockReplace.mock.calls[0][0] as string;
    expect(calledWith).not.toContain("filter=");
  });

  it("preserves other existing query params when changing filter", () => {
    mockSearchParamsValue = new URLSearchParams("edit=m-1&page=2");
    render(<MemberListToolbar value="all" onChange={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Archived" }));
    const calledWith = mockReplace.mock.calls[0][0] as string;
    expect(calledWith).toContain("edit=m-1");
    expect(calledWith).toContain("page=2");
    expect(calledWith).toContain("filter=archived");
  });
});
