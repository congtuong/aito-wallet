import { render, screen } from "@testing-library/react";

import { TabTransition } from "../TabTransition";

// Each tab owns a persistent panel; hiding it must keep its DOM mounted.
describe("TabTransition (Activity-wrapped)", () => {
  it("renders the active tab content", () => {
    render(
      <TabTransition tabKey="expenses" active>
        <span>expenses view</span>
      </TabTransition>,
    );
    expect(screen.getByText("expenses view")).toBeInTheDocument();
  });

  it("keeps a hidden panel mounted and reveals it again", () => {
    const { rerender } = render(
      <TabTransition tabKey="expenses" active>
        <span>expenses view</span>
      </TabTransition>,
    );
    rerender(
      <TabTransition tabKey="expenses" active={false}>
        <span>expenses view</span>
      </TabTransition>,
    );
    expect(screen.getByText("expenses view")).toBeInTheDocument();
    rerender(
      <TabTransition tabKey="expenses" active>
        <span>expenses view</span>
      </TabTransition>,
    );
    expect(screen.getByText("expenses view")).toBeInTheDocument();
  });

  it("swaps content when tabKey changes", () => {
    const { rerender } = render(
      <TabTransition tabKey="expenses" active>
        <span>expenses view</span>
      </TabTransition>,
    );
    rerender(
      <TabTransition tabKey="transfers" active>
        <span>transfers view</span>
      </TabTransition>,
    );
    expect(screen.getByText("transfers view")).toBeInTheDocument();
  });
});
