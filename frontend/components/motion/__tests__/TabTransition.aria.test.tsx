import { render, screen } from "@testing-library/react";

import { TabTransition } from "../TabTransition";

describe("TabTransition a11y", () => {
  it("renders role=tabpanel when panelId is provided", () => {
    render(
      <TabTransition tabKey="expenses" panelId="panel-expenses" tabId="tab-expenses">
        <span>expenses view</span>
      </TabTransition>,
    );
    const panel = screen.getByRole("tabpanel");
    expect(panel).toHaveAttribute("id", "panel-expenses");
    expect(panel).toHaveAttribute("aria-labelledby", "tab-expenses");
  });

  it("falls back to a plain div when panelId is omitted (no regression for unstyled consumers)", () => {
    const { container } = render(
      <TabTransition tabKey="expenses">
        <span>expenses view</span>
      </TabTransition>,
    );
    // No tabpanel role, but content still rendered.
    expect(screen.queryByRole("tabpanel")).toBeNull();
    expect(screen.getByText("expenses view")).toBeInTheDocument();
    expect(container.firstChild).not.toBeNull();
  });
});
