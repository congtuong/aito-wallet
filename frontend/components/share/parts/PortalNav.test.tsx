import { describe, expect, it } from "bun:test";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PortalMobileHeader, PortalRail } from "./PortalNav";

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
  onChangePin: () => {},
  onLogout: () => {},
};

describe("portal mobile navigation", () => {
  it("places the bell and the one menu inside the mobile top bar", () => {
    render(<PortalMobileHeader {...headerProps} notifications={bell} />);

    expect(screen.getByTestId("bell").closest("header")).not.toBeNull();
    expect(
      screen.getByLabelText("app.mobile.navigation").closest("header"),
    ).not.toBeNull();
  });

  it("opens a menu with every portal destination", async () => {
    render(<PortalMobileHeader {...headerProps} />);

    const user = userEvent.setup();
    await user.click(screen.getByLabelText("app.mobile.navigation"));

    expect(
      await screen.findAllByText("share.portal.nav.overview"),
    ).toBeTruthy();
    expect(screen.getByText("share.portal.nav.settle")).toBeTruthy();
    expect(screen.getByText("share.portal.changePin")).toBeTruthy();
    expect(screen.getByText("common.logout")).toBeTruthy();
  });

  it("opens by keyboard and activates language and theme with Enter", async () => {
    render(<PortalMobileHeader {...headerProps} />);

    const user = userEvent.setup();
    const trigger = screen.getByLabelText("app.mobile.navigation");

    trigger.focus();
    await user.keyboard("{Enter}");
    await screen.findByRole("menu");

    const vietnamese = screen.getByRole("menuitemradio", {
      name: "Tiếng Việt",
    });
    vietnamese.focus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());

    trigger.focus();
    await user.keyboard("{Enter}");
    await screen.findByRole("menu");

    const light = screen.getByRole("menuitemradio", {
      name: "common.themeLight",
    });
    light.focus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());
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
      onChangePin: () => {},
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
