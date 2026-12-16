import {
  describe,
  it,
  expect,
  jest,
  beforeEach,
} from "bun:test";
import { render, screen, fireEvent } from "@testing-library/react";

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

import { MemberListToolbar } from "../MemberListToolbar";

describe("MemberListToolbar", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/t/t-1/members");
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
    expect(window.location.pathname).toBe("/t/t-1/members");
    expect(window.location.search).toContain("filter=archived");
  });

  it("does not push a filter param when 'all' is chosen", () => {
    window.history.replaceState(
      null,
      "",
      "/t/t-1/members?filter=archived",
    );
    render(<MemberListToolbar value="archived" onChange={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(window.location.search).not.toContain("filter=");
  });

  it("preserves other existing query params when changing filter", () => {
    window.history.replaceState(
      null,
      "",
      "/t/t-1/members?edit=m-1&page=2",
    );
    render(<MemberListToolbar value="all" onChange={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Archived" }));
    expect(window.location.search).toContain("edit=m-1");
    expect(window.location.search).toContain("page=2");
    expect(window.location.search).toContain("filter=archived");
  });
});
