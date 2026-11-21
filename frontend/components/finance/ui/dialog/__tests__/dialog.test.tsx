import { describe, expect, it } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import { Dialog, DialogContent } from "../dialog";

function renderDialog(showCloseButton?: boolean) {
  let open = true;
  const { rerender } = render(
    <Dialog open onOpenChange={(next) => { open = next; }}>
      <DialogContent showCloseButton={showCloseButton}>
        <span data-testid="dialog-body">body</span>
      </DialogContent>
    </Dialog>,
  );
  return {
    rerender,
    isOpen: () => open,
  };
}

describe("DialogContent", () => {
  it("closes from its own button when the backdrop is out of reach", async () => {
    const dialog = renderDialog();
    fireEvent.click(await screen.findByRole("button", { name: "Close" }));
    expect(dialog.isOpen()).toBe(false);
  });

  it("hides the close button when showCloseButton=false", async () => {
    renderDialog(false);
    await screen.findByTestId("dialog-body");
    expect(screen.queryByRole("button", { name: "Close" })).toBeNull();
  });
});
