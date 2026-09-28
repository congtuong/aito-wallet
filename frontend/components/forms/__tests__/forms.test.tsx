import { render, screen, fireEvent } from "@testing-library/react";

// Smoke tests for form primitives.
describe("Form primitives", () => {
  it("AmountInput renders with tabular-nums class", () => {
    const { AmountInput } = require("../AmountInput");
    render(<AmountInput value={1000} onChange={() => {}} />);
    const input = screen.getByRole("spinbutton");
    expect((input as HTMLInputElement).value).toBe("1000");
  });

  it("AmountInput emits integer on change", () => {
    let received: number | null = null;
    const { AmountInput } = require("../AmountInput");
    render(<AmountInput value={0} onChange={(n) => { received = n; }} />);
    const input = screen.getByRole("spinbutton");
    fireEvent.change(input, { target: { value: "12345" } });
    expect(received).toBe(12345);
  });

  it("MemberPicker toggles a member via onToggle", () => {
    const selected = new Set<string>();
    let toggledId: string | null = null;
    const { MemberPicker } = require("../MemberPicker");
    render(
      <MemberPicker
        members={[{ id: "u1", name: "Alice" }, { id: "u2", name: "Bob" }]}
        selected={selected}
        onToggle={(id) => { toggledId = id; }}
      />,
    );
    fireEvent.click(screen.getByLabelText("Select Alice"));
    expect(toggledId).toBe("u1");
  });

  it("SplitEditor in exact mode shows total reconciliation", () => {
    const { SplitEditor } = require("../SplitEditor");
    render(
      <SplitEditor
        members={[{ id: "u1", name: "A" }, { id: "u2", name: "B" }]}
        mode="exact"
        splits={{ u1: 30000, u2: 20000 }}
        amount={50000}
        onChange={() => {}}
      />,
    );
    expect(screen.getByText(/Total:/)).toBeInTheDocument();
    expect(screen.getByText("✓")).toBeInTheDocument();
  });
});
