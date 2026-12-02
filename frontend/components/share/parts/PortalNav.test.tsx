import { describe, expect, it, mock } from "bun:test";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PortalMobileHeader, PortalMobileNav, PortalRail } from "./PortalNav";

const bell = (
  <button type="button" data-testid="bell">
    Bell
  </button>
);

const headerProps = {
  tenantName: "Group",
  memberName: "Me",
  active: "overview" as const,
  onSelect: () => {},
  onLogout: () => {},
};

describe("portal mobile header", () => {
  it("hosts the bell and the account menu only", () => {
    render(<PortalMobileHeader {...headerProps} notifications={bell} />);

    expect(screen.getByTestId("bell").closest("header")).not.toBeNull();
    expect(
      screen.getByLabelText("share.portal.account").closest("header"),
    ).not.toBeNull();
    // Language, theme and PIN all live inside Settings now.
    expect(screen.queryByLabelText("app.nav.appearance")).toBeNull();
  });

  it("opens settings from the account menu", async () => {
    const onSelect = mock(() => {});
    render(<PortalMobileHeader {...headerProps} onSelect={onSelect} />);

    const user = userEvent.setup();
    await user.click(screen.getByLabelText("share.portal.account"));
    const menu = await screen.findByRole("menu");

    await user.click(
      within(menu).getByText("share.portal.nav.settings"),
    );
    expect(onSelect).toHaveBeenCalledWith("settings");
  });

  it("keeps only settings and logout in the account menu", async () => {
    render(<PortalMobileHeader {...headerProps} />);

    const user = userEvent.setup();
    await user.click(screen.getByLabelText("share.portal.account"));
    const menu = await screen.findByRole("menu");

    expect(within(menu).getByText("share.portal.nav.settings")).toBeTruthy();
    expect(within(menu).getByText("common.logout")).toBeTruthy();
    expect(within(menu).queryByText("share.portal.changePin")).toBeNull();
  });
});

describe("portal mobile bottom bar", () => {
  it("keeps the five quick destinations and selects one", () => {
    const onSelect = mock(() => {});
    render(<PortalMobileNav active="overview" onSelect={onSelect} />);

    expect(
      screen.getByText("share.portal.nav.short.overview"),
    ).toBeTruthy();
    expect(screen.getByText("share.portal.nav.short.settle")).toBeTruthy();
    expect(screen.getByText("share.portal.nav.short.members")).toBeTruthy();

    fireEvent.click(screen.getByText("share.portal.nav.short.settle"));
    expect(onSelect).toHaveBeenCalledWith("settle");
  });
});

describe("portal rail notification slot", () => {
  it("places the bell inside the rail, collapsed or expanded", () => {
    const base = {
      tenantName: "Group",
      memberName: "Me",
      active: "overview" as const,
      onToggleCollapse: () => {},
      onSelect: () => {},
      onCreateExpense: () => {},
      onLogout: () => {},
    };

    const { unmount } = render(
      <PortalRail {...base} isCollapsed={false} notifications={bell} />,
    );
    expect(screen.getByTestId("bell").closest("aside")).not.toBeNull();
    unmount();

    render(<PortalRail {...base} isCollapsed notifications={bell} />);
    expect(screen.getByTestId("bell").closest("aside")).not.toBeNull();
  });
});
